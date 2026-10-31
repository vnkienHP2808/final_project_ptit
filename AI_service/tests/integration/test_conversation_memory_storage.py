from datetime import date
from uuid import uuid4

import pytest

from app.infrastructure.persistence.chat_repository import get_or_create_session, recent_history, save_exchange
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.models import ChatMessage, LegalChunk, LegalDocument

pytestmark = pytest.mark.integration


async def seed(session_factory):
    async with session_factory() as db:
        doc = LegalDocument(document_number="MEMORY-TEST", title="Test source", document_type="luat",
                            minio_key="test", status="active", effective_from=date(2025, 1, 1))
        db.add(doc)
        await db.flush()
        parent = LegalChunk(document_id=doc.id, structure_path="Article", level="dieu", content="Source", token_count=1)
        db.add(parent)
        await db.flush()
        ids = []
        for name, changes in [
            ("active", {}), ("expired", {"effective_to": date(2026, 10, 27)}),
            ("future", {"effective_from": date(2026, 10, 28)}), ("superseded", {"status": "superseded"}),
            ("wrong-model", {"embedding_model": "different"}),
        ]:
            fields = dict(document_id=doc.id, parent_chunk_id=parent.id, structure_path=name, content=name,
                          token_count=1, tax_types=["CIT"], embedding=[1.0] + [0.0] * 1023,
                          embedding_model="test", status="active")
            child = LegalChunk(**{**fields, **changes})
            db.add(child)
            await db.flush()
            ids.append(child.id)
        await db.commit()
        return doc.id, parent.id, ids


async def test_memory_lookup_reloads_only_current_matching_model_sources(session_factory):
    doc_id, parent_id, ids = await seed(session_factory)
    repo = PgVectorChunkRepository(session_factory)
    found = await repo.memory_search([parent_id, *ids], [1.0] + [0.0] * 1023,
                                     date(2026, 10, 27), "test", ["CIT"])
    assert [c.chunk_id for c in found] == [ids[0]]
    assert found[0].score == pytest.approx(1.0)
    async with session_factory() as db:
        doc = await db.get(LegalDocument, doc_id)
        doc.status = "expired"
        await db.commit()
    assert not await repo.memory_search([parent_id], [1.0] + [0.0] * 1023,
                                        date(2026, 10, 27), "test", ["CIT"])


async def test_snapshot_turn_identity_and_citations_survive_new_database_session(session_factory):
    _, _, ids = await seed(session_factory)
    user_id = str(uuid4())
    snapshot = {"version": 1, "facts": [{"fact_id": "f1", "source_turn_id": user_id,
                                         "quote": "Revenue 30", "period": "prior year"}], "requests": []}
    async with session_factory() as db:
        await get_or_create_session(db, "memory-chat", None, {}, "Revenue 30")
        reply = await save_exchange(db, "memory-chat", "Revenue 30", {
            "answer": "Answer", "status": "answered", "_user_message_id": user_id,
            "_conversation_state": snapshot, "citations": [{"chunk_id": ids[0], "quote": "active"}],
        })
        reply_id = reply.id
        await db.commit()
    async with session_factory() as db:
        history = await recent_history(db, "memory-chat", 10)
        assert history[0]["message_id"] == user_id
        assert history[1]["conversation_state"] == snapshot
        assert history[1]["citations"] == [{"chunk_id": ids[0]}]
        message = await db.get(ChatMessage, reply_id)
        message.is_correct = False
        await db.commit()
    async with session_factory() as db:
        history = await recent_history(db, "memory-chat", 10)
        assert history[1]["citations"] == []
