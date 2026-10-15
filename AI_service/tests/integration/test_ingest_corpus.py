"""Corpus loading on real PostgreSQL: add, re-run, metadata change, file change, retire (embedding faked)."""

import json
import shutil
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.config import Settings
from app.models.ai_tables import LegalChunk, LegalDocument, LegalDocumentRelation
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
