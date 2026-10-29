"""Retrieval on PostgreSQL: a document ended by date still answers the past, hidden documents never answer, and a
withdrawn amending document cannot make questions about the law it amended fail closed."""

from datetime import date

import pytest
from sqlalchemy import select, update

import app.infrastructure.persistence.chunk_repository as chunk_repository
from app.config import Settings
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository, as_passage
from app.models.ai_tables import LegalChunk, LegalDocument, LegalDocumentRelation
from app.services.retrieval import RetrievalService
from app.shared.errors import IncompleteLegalContext
from tests.conftest import FakeEmbeddingService
from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration


async def search(session_factory, on_date):
    service = RetrievalService(session_factory, FakeEmbeddingService(), settings=Settings(_env_file=None))
    return await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"], on_date=on_date)


async def set_document(session_factory, document_id: str, **fields) -> None:
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        for name, value in fields.items():
            setattr(document, name, value)
        await session.commit()


async def amended_pair(session_factory, tmp_path) -> tuple[str, str]:
    base_id = await add_document(session_factory)
    amending_id = await add_document(
        session_factory, document_number="88/2026/TT-TEST", effective_from=date(2026, 3, 1)
    )
    runner = pipeline(session_factory, tmp_path)
    await runner.run(base_id)
    await runner.run(amending_id)
    async with session_factory() as session:
        session.add(
            LegalDocumentRelation(
                document_id=amending_id,
                related_document_id=base_id,
                relation_type="amends",
                effective_from=date(2026, 3, 1),
                affected_paths=["Điều 3"],
            )
        )
        await session.commit()
    return base_id, amending_id


async def companions(session_factory, base_id: str):
    """Sorted chunk ids, or the IncompleteLegalContext message: both outcomes are comparable."""
    async with session_factory() as session:
        chunk = await session.scalar(
            select(LegalChunk)
            .where(
                LegalChunk.document_id == base_id,
                LegalChunk.level == "khoan",
                LegalChunk.structure_path.startswith("Điều 3"),
            )
            .limit(1)
        )
        document = await session.get(LegalDocument, base_id)
    try:
        found = await PgVectorChunkRepository(session_factory).legal_companions(
            [as_passage(chunk, document)], date(2026, 10, 1)
        )
    except IncompleteLegalContext as exc:
        return f"IncompleteLegalContext: {exc}"
    return sorted((p.document_id, p.chunk_id) for p in found)


async def test_a_document_ended_by_date_still_answers_dates_before_its_end(session_factory, tmp_path):
    """The convention the admin uses for replaces/repeals (plan deviation 4): active, with an effective_to."""
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    await set_document(session_factory, document_id, effective_to=date(2026, 7, 1))
    before = await search(session_factory, date(2026, 3, 1))
    assert before and {c.document_id for c in before} == {document_id}
    assert await search(session_factory, date(2026, 8, 1)) == []


@pytest.mark.parametrize("status", ["superseded", "expired", "withdrawn", "in_review", "rejected", "pending", "failed"])
async def test_documents_that_are_not_active_never_answer(session_factory, tmp_path, status):
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    await set_document(session_factory, document_id, status=status)
    assert await search(session_factory, date(2026, 3, 1)) == []


async def test_staged_chunks_of_an_active_document_never_answer(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    async with session_factory() as session:
        await session.execute(update(LegalChunk).where(LegalChunk.document_id == document_id).values(status="staged"))
        await session.commit()
    assert await search(session_factory, date(2026, 3, 1)) == []


async def test_a_withdrawn_amending_document_is_ignored_by_the_amendment_traversal(session_factory, tmp_path):
    base_id, amending_id = await amended_pair(session_factory, tmp_path)
    await set_document(session_factory, amending_id, status="withdrawn")
    result = await companions(session_factory, base_id)
    assert not isinstance(result, str), result  # before the fix: IncompleteLegalContext, chat fails closed
    assert all(document_id != amending_id for document_id, _ in result)


async def test_the_hidden_status_filter_is_a_no_op_when_every_document_is_active(
    session_factory, tmp_path, monkeypatch
):
    base_id, _ = await amended_pair(session_factory, tmp_path)
    with_filter = await companions(session_factory, base_id)
    monkeypatch.setattr(chunk_repository, "HIDDEN_DOCUMENT_STATUSES", ())
    without_filter = await companions(session_factory, base_id)
    assert with_filter == without_filter
