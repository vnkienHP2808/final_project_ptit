"""Draft (stage) ingestion on PostgreSQL: staged chunks stay out of chat until publish (spec 6.1)."""

from datetime import date

import pytest
from sqlalchemy import func, select

from app.config import Settings
from app.infrastructure.persistence import legal_repository as legal_repo
from app.models.ai_tables import LegalChunk, LegalDocument, LegalDocumentVersion
from app.services.ingestion.extract import IngestionError
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService
from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration

SNAPSHOT = {
    "document_number": "99/2099/TT-TEST",
    "title": "Thông tư mẫu hướng dẫn thuế giá trị gia tăng",
    "document_type": "thong_tu",
    "effective_from": "2026-01-01",
}


async def add_version(session_factory, document_id: str, minio_key: str = "legal/v.docx",
                      review_status: str = "ingesting") -> str:
    async with session_factory() as session:
        last = await session.scalar(
            select(func.max(LegalDocumentVersion.version_no)).where(LegalDocumentVersion.document_id == document_id)
        )
        version = LegalDocumentVersion(document_id=document_id, version_no=(last or 0) + 1, minio_key=minio_key,
                                       metadata_snapshot=SNAPSHOT, review_status=review_status)
        session.add(version)
        await session.commit()
        return version.id


async def search(session_factory):
    service = RetrievalService(session_factory, FakeEmbeddingService(), settings=Settings(_env_file=None))
    return await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"])


async def chunk_ids(session_factory, document_id: str, status: str) -> set[str]:
    async with session_factory() as session:
        return set(await session.scalars(
            select(LegalChunk.id).where(LegalChunk.document_id == document_id, LegalChunk.status == status)
        ))


async def test_stage_mode_writes_staged_chunks_that_chat_cannot_find(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    version_id = await add_version(session_factory, document_id)
    summary = await pipeline(session_factory, tmp_path).run(document_id, mode="stage", version_id=version_id)
    assert summary["mode"] == "stage" and summary["articles"] == 5 and summary["tax_types"] == ["VAT"]
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, version_id)
        document = await session.get(LegalDocument, document_id)
        chunks = list(await session.scalars(select(LegalChunk).where(LegalChunk.document_id == document_id)))
    assert version.review_status == "in_review" and version.ingest_report["chunks"] == summary["chunks"]
    assert document.status == "in_review" and document.active_version_id is None
    assert chunks and {c.status for c in chunks} == {"staged"}
    assert {c.document_version_id for c in chunks} == {version_id}
    assert all(c.effective_from == date(2026, 1, 1) for c in chunks)
    assert await search(session_factory) == []


async def test_publish_mode_records_its_version_as_published_and_active(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        version = await session.get(LegalDocumentVersion, document.active_version_id)
    assert version.review_status == "published" and version.published_at is not None
    assert version.published_by is None


async def test_staging_a_new_version_leaves_the_active_document_untouched(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    runner = pipeline(session_factory, tmp_path)
    await runner.run(document_id)
    async with session_factory() as session:
        v1 = (await session.get(LegalDocument, document_id)).active_version_id
    active_before = await chunk_ids(session_factory, document_id, "active")
    v2 = await add_version(session_factory, document_id, "legal/v2.docx")
    await runner.run(document_id, mode="stage", version_id=v2)
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
    assert document.status == "active" and document.active_version_id == v1
    assert document.minio_key == "legal/99-2099-tt-test.docx"
    assert await chunk_ids(session_factory, document_id, "active") == active_before
    assert await chunk_ids(session_factory, document_id, "staged")
    found = await search(session_factory)
    assert found and {c.chunk_id for c in found} <= active_before


async def test_stage_failure_marks_the_version_failed_and_keeps_the_active_document(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    runner = pipeline(session_factory, tmp_path)
    await runner.run(document_id)
    version_id = await add_version(session_factory, document_id, "legal/broken.xlsx")
    with pytest.raises(IngestionError):
        await runner.run(document_id, mode="stage", version_id=version_id)
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, version_id)
        document = await session.get(LegalDocument, document_id)
    assert version.review_status == "failed" and version.ingest_report["error_code"] == "unsupported_format"
    assert document.status == "active" and await search(session_factory)
    assert document.error is None  # the live document did not fail: only its draft did


async def test_stage_failure_of_a_new_document_marks_it_failed(session_factory, tmp_path):
    document_id = await add_document(session_factory, minio_key="legal/broken.xlsx")
    version_id = await add_version(session_factory, document_id, "legal/broken.xlsx")
    with pytest.raises(IngestionError):
        await pipeline(session_factory, tmp_path).run(document_id, mode="stage", version_id=version_id)
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
    assert document.status == "failed" and document.error == "unsupported_format"


async def test_a_redelivered_stage_job_does_not_redo_or_revive_the_version(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    version_id = await add_version(session_factory, document_id)
    runner = pipeline(session_factory, tmp_path)
    await runner.run(document_id, mode="stage", version_id=version_id)
    staged = await chunk_ids(session_factory, document_id, "staged")
    again = await runner.run(document_id, mode="stage", version_id=version_id)
    assert again["skipped"] == "in_review" and await chunk_ids(session_factory, document_id, "staged") == staged
    async with session_factory() as session:
        (await session.get(LegalDocumentVersion, version_id)).review_status = "rejected"
        await session.commit()
    assert (await runner.run(document_id, mode="stage", version_id=version_id))["skipped"] == "rejected"
    async with session_factory() as session:
        assert (await session.get(LegalDocumentVersion, version_id)).review_status == "rejected"


async def test_a_metadata_edit_committed_during_staging_reaches_the_staged_chunks(session_factory, tmp_path,
                                                                                 monkeypatch):
    """PATCH on an `ingesting` draft edits only its snapshot; one committed after the job copied the snapshot into
    the chunks must still win (finish_staging re-applies it under the document lock)."""
    document_id = await add_document(session_factory)
    version_id = await add_version(session_factory, document_id)
    real = legal_repo.stage_chunks
    edited = {"effective_from": "2026-02-01", "effective_to": "2027-01-01", "tax_types": ["CIT"]}

    async def stage_then_patch(session, version_id_, rows):
        staged = await real(session, version_id_, rows)
        async with session_factory() as other:  # the reviewer's PATCH commits while the job is still open
            version = await other.get(LegalDocumentVersion, version_id_)
            version.metadata_snapshot = {**version.metadata_snapshot, **edited}
            await other.commit()
        return staged

    monkeypatch.setattr(legal_repo, "stage_chunks", stage_then_patch)
    await pipeline(session_factory, tmp_path).run(document_id, mode="stage", version_id=version_id)
    async with session_factory() as session:
        rows = (await session.execute(select(LegalChunk.effective_from, LegalChunk.effective_to, LegalChunk.tax_types)
                                      .where(LegalChunk.document_version_id == version_id))).all()
    assert rows and {(a, b, tuple(t)) for a, b, t in rows} == {(date(2026, 2, 1), date(2027, 1, 1), ("CIT",))}


async def test_stage_mode_requires_a_version_of_that_document(session_factory, tmp_path):
    a = await add_document(session_factory)
    b = await add_document(session_factory, document_number="B/2026")
    version_id = await add_version(session_factory, b)
    runner = pipeline(session_factory, tmp_path)
    with pytest.raises(IngestionError, match="version"):
        await runner.run(a, mode="stage", version_id=version_id)
    with pytest.raises(IngestionError, match="version_id"):
        await runner.run(a, mode="stage")


async def test_a_version_closed_while_the_job_runs_is_not_revived(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    version_id = await add_version(session_factory, document_id)
    runner = pipeline(session_factory, tmp_path)
    real = runner.embedder

    class ClosingEmbedder:
        model_name = real.model_name

        async def embed_batch(self, texts):
            async with session_factory() as session:  # the stale rule fires while the worker is embedding
                (await session.get(LegalDocumentVersion, version_id)).review_status = "failed"
                await session.commit()
            return await real.embed_batch(texts)

    runner.embedder = ClosingEmbedder()
    result = await runner.run(document_id, mode="stage", version_id=version_id)
    assert result["skipped"] == "failed"
    assert await chunk_ids(session_factory, document_id, "staged") == set()
    async with session_factory() as session:
        assert (await session.get(LegalDocumentVersion, version_id)).review_status == "failed"
