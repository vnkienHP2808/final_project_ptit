"""Failure and repeat-run checks for the platform deployment entry point."""

import hashlib
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
import yaml

from app.modules.ingestion.corpus import CorpusError
from scripts import bootstrap_platform_ai as bootstrap
from scripts.package_platform_corpus import package

ROOT = Path(__file__).resolve().parents[2]


def write_bundle(folder, contents):
    folder.mkdir()
    archive = folder / "seed.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        for name, content in contents.items():
            zipped.writestr(name, content)
    manifest = {
        "format": 1,
        "documents": 1,
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "files": {name: hashlib.sha256(content).hexdigest() for name, content in contents.items()},
    }
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return folder


def test_seed_checks_archive_before_writing_and_repairs_changed_work_file(tmp_path):
    bundle = write_bundle(tmp_path / "bundle", {"source/law.txt": b"legal source"})
    destination = tmp_path / "corpus"
    bootstrap.unpack_seed(bundle, destination)
    source = destination / "source/law.txt"
    source.write_bytes(b"incomplete previous extraction")
    bootstrap.unpack_seed(bundle, destination)
    assert source.read_bytes() == b"legal source"
    (bundle / "seed.zip").write_bytes(b"truncated archive")
    with pytest.raises(ValueError, match="checksum"):
        bootstrap.unpack_seed(bundle, tmp_path / "other")
    assert not (tmp_path / "other").exists()


@pytest.mark.parametrize("name", ["../escape", "/absolute", "dir\\escape", "C:/escape"])
def test_seed_rejects_unsafe_archive_paths(tmp_path, name):
    bundle = write_bundle(tmp_path / "bundle", {name: b"invalid"})
    with pytest.raises(ValueError, match="Unsafe|file list"):
        bootstrap.unpack_seed(bundle, tmp_path / "destination")


def test_package_only_includes_audited_sources_and_is_reproducible(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "law.txt").write_text("public law", encoding="utf-8")
    (corpus / ".env").write_text("PRIVATE=secret", encoding="utf-8")
    (corpus / "catalog.json").write_text(
        json.dumps(
            {"as_of": "2026-11-04", "entries": [{"key": "LAW/1", "file": "law.txt", "ingest": True}], "relations": []}
        ),
        encoding="utf-8",
    )
    audit_file = corpus / "audit.json"
    audit_file.write_text(json.dumps([{"key": "LAW/1", "issues": []}]), encoding="utf-8")
    first = package(corpus, tmp_path / "first")
    second = package(corpus, tmp_path / "second")
    assert first["archive_sha256"] == second["archive_sha256"]
    assert set(first["files"]) == {"catalog.json", "audit.json", "law.txt"}
    audit_file.write_text("[]", encoding="utf-8")
    with pytest.raises(CorpusError):
        package(corpus, tmp_path / "rejected")


@pytest.mark.asyncio
async def test_existing_reader_password_failure_does_not_rotate_credentials(monkeypatch):
    settings = SimpleNamespace(erp_read_database_url="postgresql+asyncpg://ai_reader:wrong@postgres:5432/erp")
    for key in ("ERP_ADMIN_DATABASE", "ERP_ADMIN_USER", "ERP_ADMIN_PASSWORD"):
        monkeypatch.setenv(key, "test")
    admin = AsyncMock()
    admin.fetchrow.return_value = {
        "rolsuper": False,
        "rolcreatedb": False,
        "rolcreaterole": False,
        "rolreplication": False,
        "rolbypassrls": False,
    }
    connect = AsyncMock(side_effect=[admin, RuntimeError("bad password")])
    monkeypatch.setattr(bootstrap.asyncpg, "connect", connect)
    with pytest.raises(RuntimeError, match="bad password"):
        await bootstrap.provision_erp(settings)
    sql = [call.args[0] for call in admin.execute.call_args_list]
    assert len(sql) == 1 and "pg_advisory_lock" in sql[0]
    admin.close.assert_awaited_once()


def test_api_and_worker_wait_for_success_and_do_not_receive_admin_credentials():
    config = yaml.safe_load((ROOT.parent / "docker-compose.yml").read_text(encoding="utf-8"))
    services = config["services"]
    for name in ("ai-service", "ai-worker"):
        assert services[name]["depends_on"]["ai-init"]["condition"] == "service_completed_successfully"
        assert not any(key.startswith("ERP_ADMIN_") for key in services[name]["environment"])
    assert "ERP_ADMIN_PASSWORD" in services["ai-init"]["environment"]
    assert services["ai-service"]["healthcheck"]["test"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "revision,count,model,accepted",
    [
        ("0009", 9291, "BAAI/bge-m3", True),
        # A volume already upgraded by an earlier ai-init run is a later revision of the same chain.
        ("0012", 9291, "BAAI/bge-m3", True),
        ("0015", 9291, "BAAI/bge-m3", True),
        ("0008", 9291, "BAAI/bge-m3", False),
        ("9999", 9291, "BAAI/bge-m3", False),
        ("0009", 0, "BAAI/bge-m3", False),
        ("0009", 9291, "another-model", False),
    ],
)
async def test_prepared_database_is_checked_without_recreating_data(monkeypatch, revision, count, model, accepted):
    connection = AsyncMock()
    connection.transaction = Mock(return_value=AsyncMock())
    connection.fetchval.side_effect = [revision, count]
    connection.fetch.return_value = [{"embedding_model": model}]
    monkeypatch.setattr(bootstrap.asyncpg, "connect", AsyncMock(return_value=connection))
    settings = SimpleNamespace(
        database_url="postgresql+asyncpg://ai_service:test@ai-postgres:5432/ai", local_embedding_model="BAAI/bge-m3"
    )
    if accepted:
        assert await bootstrap.validate_database(settings, {"revision": "0009"}) == count
    else:
        with pytest.raises(ValueError):
            await bootstrap.validate_database(settings, {"revision": "0009"})
    connection.transaction.assert_called_once_with(readonly=True)
    connection.execute.assert_not_awaited()
    connection.close.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("current,upgrades", [("0009", True), (None, False)])
async def test_packaged_dump_is_upgraded_to_the_code_head_once(monkeypatch, capsys, current, upgrades):
    from alembic import command

    head = bootstrap.head_revision()
    states = iter([current or head, head])
    monkeypatch.setattr(bootstrap, "database_revision", AsyncMock(side_effect=lambda _: next(states)))
    upgrade = Mock()
    monkeypatch.setattr(command, "upgrade", upgrade)
    await bootstrap.upgrade_database(SimpleNamespace())
    assert upgrade.called is upgrades
    if upgrades:
        assert upgrade.call_args.args[1] == "head"
        assert f"0009 -> {head}" in capsys.readouterr().out


@pytest.mark.asyncio
async def test_a_migration_that_stops_short_of_head_blocks_startup(monkeypatch):
    from alembic import command

    monkeypatch.setattr(bootstrap, "database_revision", AsyncMock(side_effect=["0009", "0011"]))
    monkeypatch.setattr(command, "upgrade", Mock())
    with pytest.raises(ValueError):
        await bootstrap.upgrade_database(SimpleNamespace())


def _fake_rule_seed(monkeypatch, outcome):
    from app.infrastructure.persistence import database
    from scripts import seed_calculator_rules

    engine = SimpleNamespace(dispose=AsyncMock())
    monkeypatch.setattr(database, "get_engine", lambda: engine)
    monkeypatch.setattr(database, "get_session_factory", lambda: "factory")
    run = AsyncMock(side_effect=outcome) if isinstance(outcome, Exception) else AsyncMock(return_value=outcome)
    monkeypatch.setattr(seed_calculator_rules, "seed", run)
    return run, engine


@pytest.mark.asyncio
async def test_rules_missing_from_the_dump_are_seeded_from_app_data(monkeypatch, capsys):
    from scripts.seed_calculator_rules import DEFAULT_PATH, SeedReport

    report = SeedReport(created=["cit.payment.quarterly_provisional"], skipped=["cit.rate.standard"] * 6)
    run, engine = _fake_rule_seed(monkeypatch, report)
    await bootstrap.seed_calculator_rules()
    run.assert_awaited_once_with("factory", DEFAULT_PATH)
    engine.dispose.assert_awaited_once()
    assert "1 created, 6 already present" in capsys.readouterr().out


@pytest.mark.asyncio
async def test_a_rule_seed_stop_or_database_error_warns_without_blocking_startup(monkeypatch, capsys):
    from sqlalchemy.exc import OperationalError

    from scripts.seed_calculator_rules import SeedReport

    _fake_rule_seed(monkeypatch, SeedReport(message="cit.rate.standard (from 2025) was changed through the API"))
    await bootstrap.seed_calculator_rules()
    assert "WARNING: calculator rule seed stopped" in capsys.readouterr().out

    secret = "postgresql://ai_service:hunter2@ai-postgres/ai"
    _, engine = _fake_rule_seed(monkeypatch, OperationalError(secret, None, Exception(secret)))
    await bootstrap.seed_calculator_rules()
    out = capsys.readouterr().out
    assert "OperationalError" in out and "hunter2" not in out
    engine.dispose.assert_awaited_once()


def test_model_setup_selects_one_weight_format_without_onnx(monkeypatch):
    import huggingface_hub

    downloads = []
    monkeypatch.setattr(
        huggingface_hub,
        "HfApi",
        lambda: SimpleNamespace(
            list_repo_files=lambda _: [
                "model.safetensors",
                "pytorch_model.bin",
                "config.json",
                "tokenizer.json",
                "1_Pooling/config.json",
                "onnx/model.onnx",
                "onnx/config.json",
                "openvino/model.xml",
            ]
        ),
    )
    monkeypatch.setattr(huggingface_hub, "snapshot_download", lambda name, **kwargs: downloads.append((name, kwargs)))
    bootstrap.prepare_models(
        SimpleNamespace(embedding_provider="local", local_embedding_model="test-model", reranker_enabled=False)
    )
    assert downloads == [
        (
            "test-model",
            {
                "allow_patterns": [
                    "1_Pooling/config.json",
                    "config.json",
                    "model.safetensors",
                    "tokenizer.json",
                ]
            },
        )
    ]


def test_official_docx_missing_optional_metadata_preserves_text_tables_and_source(tmp_path):
    from docx import Document

    from app.modules.ingestion.extract import extract_text

    original = tmp_path / "original.docx"
    document = Document()
    document.add_paragraph("Article 1. Legal source")
    document.add_table(rows=1, cols=2).rows[0].cells[0].text = "Tax"
    document.save(original)
    incomplete = tmp_path / "download.docx"
    with zipfile.ZipFile(original) as source, zipfile.ZipFile(incomplete, "w") as target:
        for name in source.namelist():
            if name not in {"docProps/app.xml", "docProps/core.xml"}:
                target.writestr(name, source.read(name))
    before = incomplete.read_bytes()
    assert extract_text(incomplete) == extract_text(original)
    assert incomplete.read_bytes() == before


def test_windows_docx_zip_paths_are_readable_with_linux_zip_behavior(tmp_path, monkeypatch):
    from docx import Document

    from app.modules.ingestion.extract import extract_text

    original = tmp_path / "original.docx"
    document = Document()
    document.add_paragraph("Article 1. Cross-platform legal source")
    document.save(original)
    windows_package = tmp_path / "windows-paths.docx"
    raw = original.read_bytes()
    # ZIP local/central header names have no content CRC; same-length path
    # replacements leave the compressed XML and relationship targets intact.
    with zipfile.ZipFile(original) as source:
        for name in source.namelist():
            raw = raw.replace(name.encode(), name.replace("/", "\\").encode())
    windows_package.write_bytes(raw)
    monkeypatch.setattr(zipfile.os, "sep", "/")
    assert extract_text(windows_package) == extract_text(original)
    assert windows_package.read_bytes() == raw
