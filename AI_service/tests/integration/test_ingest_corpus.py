"""Corpus loading on real PostgreSQL: add, re-run, metadata change, file change, retire (embedding faked)."""

import json
import shutil
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import DBAPIError

from app.config import Settings
from app.infrastructure.persistence import legal_repository as legal_repo
from app.infrastructure.persistence.legal_admin_uow import ADMIN_LOCK_KEY
from app.models.ai_tables import LegalAdminAudit, LegalChunk, LegalDocument, LegalDocumentRelation
from app.services.ingestion.catalog import build_catalog
from app.services.ingestion.corpus import CorpusError, apply_plan, build_plan, check_audit, document_id_for
from app.services.ingestion.pipeline import IngestionPipeline
from tests.conftest import FakeEmbeddingService

pytestmark = pytest.mark.integration

FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample_thong_tu.txt"
AS_OF = date(2026, 10, 15)
OLD, NEW = "10/2020/NĐ-CP", "20/2026/NĐ-CP"


def _docx(path: Path, extra: str = "") -> None:
    from docx import Document

    document = Document()
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        document.add_paragraph(line)
    if extra:
        document.add_paragraph(extra)
    path.parent.mkdir(parents=True, exist_ok=True)
    document.save(path)


def _entry(number: str, file: str, **extra) -> dict:
    entry = {
        "document_number": number,
        "title": f"Nghị định {number} về thuế giá trị gia tăng",
        "document_type": "nghi_dinh",
        "issuer": "Chính phủ",
        "issued_date": "2020-01-10",
        "effective_from": "2020-03-01",
        "effective_to": None,
        "status_today": "con_hieu_luc",
        "source_type": "chinh_thuc",
        "file": file,
    }
    entry.update(extra)
    return entry


def _write_corpus(root: Path, entries: list[dict]) -> dict:
    (root / "manifest.json").write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    catalog = build_catalog(root, as_of=AS_OF).to_dict()
    assert catalog["summary"]["issues"]["error"] == 0, catalog["issues"]
    return catalog


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    _docx(tmp_path / "van_ban" / "old.docx")
    _docx(tmp_path / "van_ban" / "new.docx", "Điều 6. Hiệu lực\n1. Nghị định này thay thế Nghị định cũ.")
    return tmp_path


def _entries(**old_extra) -> list[dict]:
    return [
        _entry(OLD, "van_ban/old.docx", **{"status_today": "het_hieu_luc", **old_extra}),
        _entry(NEW, "van_ban/new.docx", issued_date="2026-06-01", effective_from="2026-07-01", replaces=[OLD]),
    ]


async def _run(session_factory, catalog: dict, corpus: Path, **kwargs):
    embedder = FakeEmbeddingService()
    async with session_factory() as session:
        plan = await build_plan(session, catalog, corpus, embedder.model_name, **kwargs)
    sources = {i.object_key: i.source for i in plan.items if i.object_key}

    async def download(key: str, dest: Path) -> Path:
        target = dest / Path(key).name
        shutil.copy(sources[key], target)
        return target

    async def upload(source: Path, key: str) -> None:
        return None

    settings = Settings(_env_file=None, chunk_min_tokens=500, chunk_max_tokens=1000)
    pipeline = IngestionPipeline(session_factory, embedder, None, download, None, settings)
    results = await apply_plan(plan, session_factory, pipeline, upload)
    return plan, results, embedder


async def test_corpus_load_is_incremental_and_keeps_validity_in_sync(session_factory, corpus: Path) -> None:
    catalog = _write_corpus(corpus, _entries())
    old_id, new_id = document_id_for("10/2020/ND-CP"), document_id_for("20/2026/ND-CP")

    # 1. First load: both documents added, the replacement recorded, the old law ends when the new one starts.
    plan, results, embedder = await _run(session_factory, catalog, corpus)
    assert plan.count()["add"] == 2 and all(r.ok for r in results), results
    async with session_factory() as session:
        old = await session.get(LegalDocument, old_id)
        assert old.status == "active" and old.effective_to == date(2026, 7, 1)
        assert old.tax_types == ["VAT"]
        chunks = list(await session.scalars(select(LegalChunk).where(LegalChunk.document_id == old_id)))
        children = [c for c in chunks if c.level == "khoan"]
        assert children and all(c.embedding is not None and c.effective_to == date(2026, 7, 1) for c in children)
        relation = await session.scalar(select(LegalDocumentRelation))
        assert (relation.document_id, relation.related_document_id, relation.relation_type) == (
            new_id,
            old_id,
            "replaces",
        )

    # 2. Re-run without changes: nothing is extracted or embedded again.
    plan, results, embedder = await _run(session_factory, catalog, corpus)
    assert {i.action for i in plan.items} == {"unchanged"}
    assert plan.relations_add == [] and plan.relations_remove == []
    assert embedder.calls == []

    # 3. Metadata change only (here: the title): document and chunks updated, no re-embedding.
    entries = _entries(title="Nghị định 10/2020/NĐ-CP về thuế giá trị gia tăng (sửa tiêu đề)")
    catalog = _write_corpus(corpus, entries)
    plan, results, embedder = await _run(session_factory, catalog, corpus)
    assert [i.action for i in plan.items if i.action != "unchanged"] == ["metadata"]
    assert embedder.calls == []
    async with session_factory() as session:
        assert (await session.get(LegalDocument, old_id)).title.endswith("(sửa tiêu đề)")

    # 4. File change: that document is re-indexed under a new content-addressed key, a new version is kept.
    _docx(corpus / "van_ban" / "new.docx", "Điều 6. Hiệu lực\n1. Nội dung đã được đính chính.")
    catalog = _write_corpus(corpus, entries)
    plan, results, embedder = await _run(session_factory, catalog, corpus)
    assert [(i.action, i.key) for i in plan.items if i.action != "unchanged"] == [("reindex", "20/2026/ND-CP")]
    assert "file changed" in plan.items[1].reasons and embedder.calls
    async with session_factory() as session:
        archived = await session.scalar(
            select(func.count())
            .select_from(LegalChunk)
            .where(LegalChunk.document_id == new_id, LegalChunk.status == "archived")
        )
        assert archived > 0

    # 5. Document leaves the catalog (now preferred: false): retired, its relation removed.
    catalog = _write_corpus(corpus, _entries(preferred=False))
    plan, results, embedder = await _run(session_factory, catalog, corpus)
    assert ("retire", old_id) in [(i.action, i.document_id) for i in plan.items]
    assert len(plan.relations_remove) == 1
    async with session_factory() as session:
        assert (await session.get(LegalDocument, old_id)).status == "superseded"
        assert await session.scalar(select(func.count()).select_from(LegalDocumentRelation)) == 0
        statuses = set(await session.scalars(select(LegalChunk.status).where(LegalChunk.document_id == old_id)))
        assert statuses == {"superseded"}


async def test_end_date_from_a_newly_added_law_reaches_the_old_document(session_factory, corpus: Path) -> None:
    """Adding a replacing law later changes an already loaded document: a metadata sync, not a re-index."""
    catalog = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    await _run(session_factory, catalog, corpus)

    catalog = _write_corpus(corpus, _entries(status_today="con_hieu_luc"))
    plan, results, _ = await _run(session_factory, catalog, corpus)
    actions = {i.key: i.action for i in plan.items}
    assert actions == {"10/2020/ND-CP": "metadata", "20/2026/ND-CP": "add"}
    async with session_factory() as session:
        dates = set(
            await session.scalars(
                select(LegalChunk.effective_to).where(
                    LegalChunk.document_id == document_id_for("10/2020/ND-CP"), LegalChunk.status == "active"
                )
            )
        )
        assert dates == {date(2026, 7, 1)}


def test_audit_gate_refuses_unaudited_or_failing_documents(corpus: Path) -> None:
    catalog = _write_corpus(corpus, _entries())
    with pytest.raises(CorpusError, match="không tồn tại"):
        check_audit(catalog, None, {"number_not_found"})
    with pytest.raises(CorpusError, match="chưa được kiểm định"):
        check_audit(catalog, [{"key": "10/2020/ND-CP", "issues": []}], {"number_not_found"})
    failing = [
        {"key": "10/2020/ND-CP", "issues": []},
        {"key": "20/2026/ND-CP", "issues": [{"code": "number_not_found", "message": ""}]},
    ]
    with pytest.raises(CorpusError, match="lỗi chặn"):
        check_audit(catalog, failing, {"number_not_found"})
    check_audit(catalog, [{"key": k, "issues": []} for k in ("10/2020/ND-CP", "20/2026/ND-CP")], {"x"})


async def test_a_reviewer_replacement_of_a_catalog_document_survives_a_corpus_rerun(session_factory, corpus) -> None:
    catalog = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    await _run(session_factory, catalog, corpus)
    old_id = document_id_for("10/2020/ND-CP")
    async with session_factory() as session:  # what publishing an admin document that replaces OLD leaves behind
        replacing = LegalDocument(
            document_number="99/2026/TT-BTC", title="Thông tư thay thế", document_type="thong_tu", status="active",
            minio_key="legal/00000000-0000-0000-0000-000000000001/c.docx", effective_from=date(2026, 7, 1),
        )
        session.add(replacing)
        await session.flush()
        session.add(LegalDocumentRelation(document_id=replacing.id, related_document_id=old_id,
                                          relation_type="replaces", effective_from=date(2026, 7, 1)))
        old = await session.get(LegalDocument, old_id)
        old.effective_to = date(2026, 7, 1)  # status stays active (plan deviation 4)
        await session.commit()

    plan, results, embedder = await _run(session_factory, catalog, corpus)
    item = next(i for i in plan.items if i.document_id == old_id)
    assert item.action == "unchanged" and any("reviewer-managed" in r for r in item.reasons)
    assert plan.relations_remove == [] and embedder.calls == []
    async with session_factory() as session:
        old = await session.get(LegalDocument, old_id)
        assert old.status == "active" and old.effective_to == date(2026, 7, 1)
        assert await session.scalar(select(func.count()).select_from(LegalDocumentRelation)) == 1


async def test_a_pending_reviewer_draft_of_a_catalog_document_keeps_the_cli_away(session_factory, corpus) -> None:
    catalog = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    await _run(session_factory, catalog, corpus)
    old_id = document_id_for("10/2020/ND-CP")
    async with session_factory() as session:
        session.add(LegalAdminAudit(actor_id=7, actor_roles=["TAX_REVIEWER"], action="upload_version",
                                    document_id=old_id, before={"status": "active"}, after={"version_no": 2},
                                    reason=None))
        await session.commit()
    plan, _, embedder = await _run(session_factory, catalog, corpus, force=True)
    assert next(i for i in plan.items if i.document_id == old_id).action == "unchanged" and embedder.calls == []


async def test_a_reviewer_edit_of_a_catalog_document_is_not_reverted(session_factory, corpus) -> None:
    catalog = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    await _run(session_factory, catalog, corpus)
    old_id = document_id_for("10/2020/ND-CP")
    async with session_factory() as session:
        session.add(LegalAdminAudit(actor_id=7, actor_roles=["TAX_REVIEWER"], action="update_metadata",
                                    document_id=old_id, before={"title": "cũ"}, after={"title": "Tiêu đề đã duyệt"},
                                    reason="đính chính"))
        (await session.get(LegalDocument, old_id)).title = "Tiêu đề đã duyệt"
        await session.commit()

    plan, _, embedder = await _run(session_factory, catalog, corpus, force=True)
    assert next(i for i in plan.items if i.document_id == old_id).action == "unchanged" and embedder.calls == []
    async with session_factory() as session:
        assert (await session.get(LegalDocument, old_id)).title == "Tiêu đề đã duyệt"


async def test_publish_mode_ingestion_waits_for_the_global_admin_lock(session_factory, corpus) -> None:
    """Lock order global -> document -> rows, as a reviewer write: a reviewer holding the global lock blocks it."""
    catalog = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    await _run(session_factory, catalog, corpus)
    old_id = document_id_for("10/2020/ND-CP")
    async with session_factory() as reviewer:
        await reviewer.execute(text(f"SELECT pg_advisory_xact_lock({ADMIN_LOCK_KEY})"))
        async with session_factory() as cli:
            await cli.execute(text("SET LOCAL lock_timeout = '300ms'"))
            with pytest.raises(DBAPIError, match="lock timeout"):
                await legal_repo.replace_chunks(cli, old_id, [])
            await cli.rollback()
        await reviewer.rollback()
    async with session_factory() as cli:  # lock released: the same call goes through
        await legal_repo.replace_chunks(cli, old_id, [])
        await cli.commit()


async def _reviewer_touches(session_factory, document_id: str) -> None:
    async with session_factory() as session:
        session.add(LegalAdminAudit(actor_id=7, actor_roles=["TAX_REVIEWER"], action="update_relations",
                                    document_id=document_id, before={}, after={}, reason="x"))
        await session.commit()


@pytest.mark.parametrize("only", [None, {"10/2020/ND-CP"}])
@pytest.mark.parametrize("removed", [False, True])
async def test_relations_of_a_reviewer_managed_source_are_left_alone(session_factory, corpus, only, removed) -> None:
    catalog = _write_corpus(corpus, _entries())
    await _run(session_factory, catalog, corpus)
    new_id = document_id_for("20/2026/ND-CP")
    await _reviewer_touches(session_factory, new_id)
    async with session_factory() as session:
        if removed:  # the reviewer dropped the relation through PUT relations
            await session.execute(delete(LegalDocumentRelation))
            await session.commit()
        before = await session.scalar(select(func.count()).select_from(LegalDocumentRelation))
    kwargs = {"only": only} if only else {}
    plan, _, _ = await _run(session_factory, catalog, corpus, **kwargs)  # must not raise IntegrityError
    assert plan.relations_add == [] and plan.relations_remove == []
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(LegalDocumentRelation)) == before


async def _windows(session_factory, document_id: str) -> list[tuple[str, date | None]]:
    async with session_factory() as session:
        return sorted((await session.execute(select(LegalChunk.structure_path, LegalChunk.effective_to).where(
            LegalChunk.document_id == document_id, LegalChunk.status == "active"))).all(),
            key=lambda row: (row[0], str(row[1])))


async def _relations(session_factory) -> list[tuple]:
    async with session_factory() as session:
        return sorted((r.document_id, r.related_document_id, r.relation_type, r.effective_from)
                      for r in await session.scalars(select(LegalDocumentRelation)))


async def test_an_amends_from_an_admin_document_keeps_the_cli_away(session_factory, corpus) -> None:
    """I4 (a): per-path ends declared by a non-catalog amends survive a forced re-run."""
    catalog = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    await _run(session_factory, catalog, corpus)
    old_id = document_id_for("10/2020/ND-CP")
    async with session_factory() as session:  # what publishing an admin document amending Điều 3 of OLD leaves
        amending = LegalDocument(
            document_number="98/2026/TT-BTC", title="Thông tư sửa đổi", document_type="thong_tu", status="active",
            minio_key="legal/00000000-0000-0000-0000-000000000002/a.docx", effective_from=date(2026, 7, 1),
        )
        session.add(amending)
        await session.flush()
        session.add(LegalDocumentRelation(document_id=amending.id, related_document_id=old_id,
                                          relation_type="amends", effective_from=date(2026, 7, 1),
                                          affected_paths=["Điều 3"]))
        await session.execute(update(LegalChunk).where(
            LegalChunk.document_id == old_id, LegalChunk.status == "active",
            LegalChunk.structure_path.startswith("Điều 3")).values(effective_to=date(2026, 7, 1)))
        await session.commit()
    windows, relations = await _windows(session_factory, old_id), await _relations(session_factory)
    assert any(ends == date(2026, 7, 1) for _, ends in windows)

    plan, _, embedder = await _run(session_factory, catalog, corpus, force=True)
    item = next(i for i in plan.items if i.document_id == old_id)
    assert item.action == "unchanged" and any("reviewer-managed" in r for r in item.reasons)
    assert embedder.calls == [] and plan.relations_add == [] and plan.relations_remove == []
    assert await _windows(session_factory, old_id) == windows
    assert await _relations(session_factory) == relations


async def test_the_target_of_a_reviewer_managed_catalog_source_is_protected(session_factory, corpus) -> None:
    """I4 (b): NEW is reviewer-managed and its relation moved OLD's end; the catalog must not reset OLD's dates."""
    catalog = _write_corpus(corpus, _entries())
    await _run(session_factory, catalog, corpus)
    old_id, new_id = document_id_for("10/2020/ND-CP"), document_id_for("20/2026/ND-CP")
    moved = date(2026, 8, 1)
    await _reviewer_touches(session_factory, new_id)
    async with session_factory() as session:  # the reviewer re-saved NEW replaces OLD with a later date
        relation = await session.scalar(select(LegalDocumentRelation))
        relation.effective_from = moved
        (await session.get(LegalDocument, old_id)).effective_to = moved
        await session.execute(update(LegalChunk).where(LegalChunk.document_id == old_id,
                                                       LegalChunk.status == "active").values(effective_to=moved))
        await session.commit()
    windows, relations = await _windows(session_factory, old_id), await _relations(session_factory)

    plan, _, embedder = await _run(session_factory, catalog, corpus)
    item = next(i for i in plan.items if i.document_id == old_id)
    assert item.action == "unchanged" and any("reviewer-managed" in r for r in item.reasons), item
    assert embedder.calls == [] and plan.relations_add == [] and plan.relations_remove == []
    async with session_factory() as session:
        assert (await session.get(LegalDocument, old_id)).effective_to == moved
    assert await _windows(session_factory, old_id) == windows
    assert await _relations(session_factory) == relations


@pytest.mark.parametrize("only", [None, {"10/2020/ND-CP"}])
async def test_a_reviewer_managed_document_that_left_the_catalog_keeps_its_relations(session_factory, corpus,
                                                                                      only) -> None:
    """I4 (c): NEW left the catalog but a reviewer manages it: its catalog relation to OLD stays."""
    catalog = _write_corpus(corpus, _entries())
    await _run(session_factory, catalog, corpus)
    old_id, new_id = document_id_for("10/2020/ND-CP"), document_id_for("20/2026/ND-CP")
    await _reviewer_touches(session_factory, new_id)
    windows, relations = await _windows(session_factory, old_id), await _relations(session_factory)
    shrunk = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    kwargs = {"only": only} if only else {}
    plan, _, embedder = await _run(session_factory, shrunk, corpus, **kwargs)
    assert plan.relations_add == [] and plan.relations_remove == [] and embedder.calls == []
    assert await _relations(session_factory) == relations
    assert await _windows(session_factory, old_id) == windows
    async with session_factory() as session:
        assert (await session.get(LegalDocument, old_id)).effective_to == date(2026, 7, 1)


async def test_a_reviewer_managed_document_that_left_the_catalog_is_not_retired(session_factory, corpus) -> None:
    catalog = _write_corpus(corpus, _entries())
    await _run(session_factory, catalog, corpus)
    new_id = document_id_for("20/2026/ND-CP")
    await _reviewer_touches(session_factory, new_id)
    shrunk = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    plan, _, _ = await _run(session_factory, shrunk, corpus)
    item = next(i for i in plan.items if i.document_id == new_id)
    assert item.action == "unchanged" and any("reviewer-managed" in r for r in item.reasons)
    async with session_factory() as session:
        assert (await session.get(LegalDocument, new_id)).status == "active"
