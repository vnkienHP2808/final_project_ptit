from datetime import date

import pytest

from app.infrastructure.persistence.models import LegalChunk, LegalDocumentRelation
from tests.eval.corpus_snapshot import corpus_snapshot
from tests.integration.test_ingestion_retrieval import add_document

pytestmark = pytest.mark.integration


async def test_snapshot_detects_content_vectors_and_amendment_metadata(session_factory):
    original = await add_document(session_factory, status="active")
    amendment = await add_document(session_factory, status="active", document_number="AMEND-SNAPSHOT")
    async with session_factory() as session:
        chunk = LegalChunk(
            document_id=original,
            structure_path="Điều 1",
            content="Synthetic source",
            token_count=20,
            status="active",
            level="khoan",
            embedding=[0.0] * 1024,
        )
        session.add(chunk)
        await session.commit()
        chunk_id = chunk.id
    first = await corpus_snapshot(session_factory, [chunk_id])
    async with session_factory() as session:
        chunk = await session.get(LegalChunk, chunk_id)
        chunk.content = "Changed source"
        await session.commit()
    second = await corpus_snapshot(session_factory)
    assert first["sha256"] != second["sha256"]
    async with session_factory() as session:
        chunk = await session.get(LegalChunk, chunk_id)
        chunk.embedding = [1.0] * 1024
        await session.commit()
    third = await corpus_snapshot(session_factory)
    assert second["sha256"] != third["sha256"]
    async with session_factory() as session:
        session.add(
            LegalDocumentRelation(
                document_id=amendment,
                related_document_id=original,
                relation_type="amends",
                effective_from=date(2031, 1, 1),
                affected_paths=["Điều 1"],
            )
        )
        await session.commit()
    fourth = await corpus_snapshot(session_factory)
    assert third["sha256"] != fourth["sha256"] and fourth["counts"]["relations"] == 1
    with pytest.raises(ValueError, match="missing"):
        await corpus_snapshot(session_factory, ["00000000-0000-0000-0000-000000000000"])
