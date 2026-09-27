"""Luồng 0 + truy xuất trên PostgreSQL/pgvector thật (LLM và embedding giả lập)."""

import shutil
from datetime import date
from pathlib import Path

import pytest
from fakeredis import aioredis as fakeredis_aio
from sqlalchemy import func, select

from app.config import Settings
from app.models.ai_tables import LegalChunk, LegalDocument, LegalDocumentRelation
from app.services.ingestion.extract import IngestionError
from app.services.ingestion.pipeline import IngestionPipeline, TagResult
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService, FakeLLMGateway

pytestmark = pytest.mark.integration

FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample_thong_tu.txt"


def make_docx(path: Path) -> Path:
    from docx import Document

    document = Document()
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        document.add_paragraph(line)
    document.save(path)
    return path


def downloader_for(tmp_path: Path):
    source = make_docx(tmp_path / "source.docx")

    async def download(key: str, dest: Path) -> Path:
        target = dest / Path(key).name
        shutil.copy(source, target)
        return target

    return download


async def add_document(session_factory, **overrides) -> str:
    fields = {
        "document_number": "99/2099/TT-TEST",
        "title": "Thông tư mẫu hướng dẫn thuế giá trị gia tăng",
        "document_type": "thong_tu",
        "minio_key": "legal/99-2099-tt-test.docx",
        "effective_from": date(2026, 1, 1),
    }
    fields.update(overrides)
    async with session_factory() as session:
        document = LegalDocument(**fields)
        session.add(document)
        await session.commit()
        return document.id


def pipeline(session_factory, tmp_path, redis=None, gateway=None) -> IngestionPipeline:
    settings = Settings(_env_file=None, chunk_min_tokens=500, chunk_max_tokens=1000)
    return IngestionPipeline(
        session_factory=session_factory,
        embedder=FakeEmbeddingService(),
        gateway=gateway or FakeLLMGateway({"tag_document": TagResult(tax_types=["VAT"])}),
        downloader=downloader_for(tmp_path),
        redis=redis,
        settings=settings,
    )


async def test_ingestion_stores_parents_children_vectors_and_publishes_event(session_factory, tmp_path) -> None:
    document_id = await add_document(session_factory)
    redis = fakeredis_aio.FakeRedis(decode_responses=True)

    summary = await pipeline(session_factory, tmp_path, redis=redis).run(document_id)

    assert summary["articles"] == 5
    assert summary["tax_types"] == ["VAT"]
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        assert document.status == "active" and document.chunk_count == summary["chunks"]
        children = (await session.scalars(select(LegalChunk).where(LegalChunk.level == "khoan"))).all()
        parents = (await session.scalars(select(LegalChunk).where(LegalChunk.level == "dieu"))).all()
        assert len(parents) == 5
        assert all(c.embedding is not None and len(c.embedding) == 1024 for c in children)
        assert all(p.embedding is None for p in parents)
        assert {c.parent_chunk_id for c in children} <= {p.id for p in parents}
        tsv_hits = await session.scalar(
            select(func.count())
            .select_from(LegalChunk)
            .where(LegalChunk.content_tsv.op("@@")(func.to_tsquery("simple", "(xuất <-> khẩu)")))
        )
        assert tsv_hits >= 1
    events = await redis.xrange("ai:events")
    assert events and events[0][1]["type"] == "legal_document.updated"


async def test_reingestion_is_idempotent(session_factory, tmp_path) -> None:
    document_id = await add_document(session_factory)
    runner = pipeline(session_factory, tmp_path)
    first = await runner.run(document_id)
    second = await runner.run(document_id)
    async with session_factory() as session:
        total = await session.scalar(select(func.count()).select_from(LegalChunk))
    assert total == first["chunks"] + first["articles"] == second["chunks"] + second["articles"]


async def test_replacing_document_supersedes_old_chunks(session_factory, tmp_path) -> None:
    old_id = await add_document(session_factory, document_number="OLD/2020")
    new_id = await add_document(session_factory, document_number="NEW/2026", effective_from=date(2026, 7, 1))
    runner = pipeline(session_factory, tmp_path)
    await runner.run(old_id)
    summary = await runner.run(new_id, replaces=[old_id])

    assert summary["superseded"] == [old_id]
    async with session_factory() as session:
        old = await session.get(LegalDocument, old_id)
        assert old.status == "superseded" and old.effective_to == date(2026, 7, 1)
        statuses = set(await session.scalars(select(LegalChunk.status).where(LegalChunk.document_id == old_id)))
        assert statuses == {"superseded"}
        relation = await session.scalar(select(LegalDocumentRelation))
        assert (relation.document_id, relation.related_document_id) == (new_id, old_id)


async def test_ingestion_failure_marks_document_failed(session_factory, tmp_path) -> None:
    document_id = await add_document(session_factory, minio_key="legal/scan.xlsx")
    with pytest.raises(IngestionError):
        await pipeline(session_factory, tmp_path).run(document_id)
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        assert document.status == "failed" and document.error == "unsupported_format"


async def test_hybrid_search_finds_clause_and_respects_filters(session_factory, tmp_path) -> None:
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    embedder = FakeEmbeddingService()
    service = RetrievalService(session_factory, embedder, reranker=None, settings=Settings(_env_file=None))

    async with session_factory() as session:
        target = await session.scalar(
            select(LegalChunk).where(LegalChunk.level == "khoan", LegalChunk.structure_path.like("Điều 3%"))
        )
    # Querying with the exact chunk text puts it first on the vector side; keywords hit the tsvector side.
    results = await service.hybrid_search(
        target.content, ["xuất khẩu", "thuế suất"], tax_types=["VAT"], on_date=date(2026, 9, 23)
    )
    assert results[0].chunk_id == target.id
    assert results[0].similarity == pytest.approx(1.0, abs=1e-4)
    assert results[0].document_number == "99/2099/TT-TEST"

    # Not yet effective on an earlier date -> nothing is returned.
    assert await service.hybrid_search(target.content, ["xuất khẩu"], on_date=date(2025, 1, 1)) == []
    # A tax type the document is not tagged with (and not OTHER) filters it out.
    assert (
        await service.hybrid_search(target.content, ["xuất khẩu"], tax_types=["PIT"], on_date=date(2026, 9, 23)) == []
    )


async def test_expand_context_swaps_children_for_parent_articles(session_factory, tmp_path) -> None:
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    service = RetrievalService(session_factory, FakeEmbeddingService(), settings=Settings(_env_file=None))
    results = await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"], on_date=date(2026, 9, 23))
    expanded = await service.expand_context(results[:3], max_tokens=6000)
    assert expanded and all(c.structure_path.count(">") == 0 for c in expanded)
    assert len({c.chunk_id for c in expanded}) == len(expanded)
