"""Business invariants exercised against real PostgreSQL, not just ORM declarations."""

from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.models.ai_tables import (
    ChatCitation,
    ChatMessage,
    ChatReview,
    ChatSession,
    Forecast,
    ForecastPoint,
    LegalChunk,
    LegalDocument,
    LegalDocumentVersion,
    TaxAlert,
)
from app.repositories.legal import invalidate_citations, replace_chunks
from app.services.chat import ChatService
from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration


async def test_changed_document_keeps_cited_chunks_and_reopens_approved_answers(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    async with session_factory() as session:
        old = await session.scalar(select(LegalChunk).where(LegalChunk.level == "khoan"))
        old_id = old.id
        session.add(ChatSession(id="evidence", user_id=7))
        await session.flush()
        message = ChatMessage(session_id="evidence", role="assistant", content="Answer", review_status="approved")
        session.add(message)
        await session.flush()
        session.add(ChatCitation(message_id=message.id, chunk_id=old_id, quote=old.content[:50]))
        await session.commit()
        await replace_chunks(
            session,
            document_id,
            [
                LegalChunk(
                    document_id=document_id,
                    structure_path="Điều 1",
                    content="New regulation",
                    token_count=4,
                )
            ],
        )
        await session.commit()
        await session.refresh(old)
        await session.refresh(message)
        assert old.status == "archived"
        assert message.review_status == "pending" and message.needs_expert
        assert (await session.get(ChatSession, "evidence")).status == "pending_expert"
        citation = await session.scalar(select(ChatCitation))
        assert citation.chunk_id == old_id
        assert await session.scalar(select(func.count()).select_from(LegalDocumentVersion)) == 2
        with pytest.raises(IntegrityError):
            await session.execute(delete(LegalChunk).where(LegalChunk.id == old_id))
        await session.rollback()


async def test_identical_ingestion_reuses_version_and_citation_ids(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    runner = pipeline(session_factory, tmp_path)
    await runner.run(document_id)
    async with session_factory() as session:
        before = set(await session.scalars(select(LegalChunk.id)))
    await runner.run(document_id)
    async with session_factory() as session:
        assert set(await session.scalars(select(LegalChunk.id))) == before
        assert await session.scalar(select(func.count()).select_from(LegalDocumentVersion)) == 1


def alert(**overrides):
    fields = dict(product_id=1, severity="high", confidence=0.9, source="rule", input_fingerprint="a" * 64)
    fields.update(overrides)
    return TaxAlert(**fields)


async def test_open_alerts_are_deduplicated_but_resolved_history_is_retained(session_factory):
    async with session_factory() as session:
        session.add(alert())
        await session.commit()
        session.add(alert())
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()
        session.add(alert(status="dismissed"))
        await session.commit()
        assert await session.scalar(select(func.count()).select_from(TaxAlert)) == 2


async def test_database_rejects_invalid_confidence(session_factory):
    async with session_factory() as session:
        session.add(alert(confidence=1.01))
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()


async def test_forecast_requires_a_real_variant_reference(session_factory):
    async with session_factory() as session:
        session.add(
            Forecast(
                product_id=1,
                variant_id=None,
                run_date=date.today(),
                data_profile="full",
                method="moving_average",
                horizon_days=7,
                forecast_qty=10,
                lower_bound=5,
                upper_bound=15,
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()


async def test_forecast_daily_points_reject_duplicate_dates_and_invalid_bounds(session_factory):
    async with session_factory() as session:
        forecast = Forecast(
            product_id=1,
            variant_id=2,
            run_date=date.today(),
            data_profile="full",
            method="moving_average",
            horizon_days=7,
            forecast_qty=10,
            lower_bound=5,
            upper_bound=15,
        )
        session.add(forecast)
        await session.flush()
        forecast_id = forecast.id
        session.add(
            ForecastPoint(
                forecast_id=forecast_id, forecast_date=date.today(), predicted_qty=10, lower_bound=5, upper_bound=15
            )
        )
        await session.commit()
        session.add(
            ForecastPoint(
                forecast_id=forecast_id, forecast_date=date.today(), predicted_qty=10, lower_bound=5, upper_bound=15
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()
        session.add(
            ForecastPoint(
                forecast_id=forecast_id,
                forecast_date=date(2099, 1, 1),
                predicted_qty=10,
                lower_bound=12,
                upper_bound=15,
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()


async def test_rejection_records_reason_and_does_not_clear_other_pending_answers(session_factory):
    async with session_factory() as session:
        session.add(ChatSession(id="review", user_id=7, status="pending_expert"))
        await session.flush()
        first = ChatMessage(
            session_id="review", role="assistant", content="A", needs_expert=True, review_status="pending"
        )
        second = ChatMessage(
            session_id="review", role="assistant", content="B", needs_expert=True, review_status="pending"
        )
        session.add_all([first, second])
        await session.commit()
        first_id, second_id = first.id, second.id
    service = ChatService(session_factory, None)
    with pytest.raises(HTTPException) as error:
        await service.expert_review("review", first_id, "", 9, False)
    assert error.value.status_code == 422
    result = await service.expert_review("review", first_id, "", 9, False, "Wrong legal basis")
    assert result["status"] == "pending_expert"
    async with session_factory() as session:
        review = await session.scalar(select(ChatReview))
        assert review.decision == "rejected" and review.reason == "Wrong legal basis"
        assert (await session.get(ChatMessage, first_id)).review_status == "rejected"
    await service.expert_review("review", second_id, "Corrected answer", 9, True)
    async with session_factory() as session:
        expert = await session.scalar(select(ChatMessage).where(ChatMessage.role == "expert"))
        assert expert.reply_to_message_id == second_id
        assert (await session.get(ChatSession, "review")).status == "active"
    await service.feedback("review", first_id, 7, False, "Please check again")
    async with session_factory() as session:
        assert (await session.get(ChatMessage, first_id)).review_status == "pending"


async def test_failed_reingestion_does_not_publish_new_source_metadata(session_factory, tmp_path):
    from app.services.ingestion.extract import IngestionError

    document_id = await add_document(session_factory)
    runner = pipeline(session_factory, tmp_path)
    await runner.run(document_id)
    with pytest.raises(IngestionError):
        await runner.run(document_id, metadata={"title": "Broken revision", "minio_key": "legal/broken.xlsx"})
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        assert document.title != "Broken revision" and document.minio_key.endswith(".docx")


async def test_chunk_cannot_use_another_documents_version_or_parent(session_factory):
    first_id = await add_document(session_factory, document_number="FIRST")
    second_id = await add_document(session_factory, document_number="SECOND")
    async with session_factory() as session:
        version = LegalDocumentVersion(document_id=first_id, version_no=1, minio_key="first.docx")
        session.add(version)
        await session.flush()
        version_id = version.id
        parent = LegalChunk(
            document_id=first_id,
            document_version_id=version_id,
            level="dieu",
            structure_path="Điều 1",
            content="Parent",
            token_count=1,
        )
        session.add(parent)
        await session.commit()
        parent_id = parent.id
        session.add(
            LegalChunk(
                document_id=second_id,
                document_version_id=version_id,
                structure_path="Wrong source",
                content="Child",
                token_count=1,
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()

        session.add(
            LegalChunk(
                document_id=second_id,
                parent_chunk_id=parent_id,
                structure_path="Wrong parent",
                content="Child",
                token_count=1,
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()


async def test_changed_expert_basis_reopens_original_review_without_invalidating_valid_corrections(session_factory):
    first_id = await add_document(session_factory, document_number="ORIGINAL")
    second_id = await add_document(session_factory, document_number="CORRECTED")
    async with session_factory() as session:
        original_chunk = LegalChunk(document_id=first_id, structure_path="A", content="Old source", token_count=2)
        corrected_chunk = LegalChunk(document_id=second_id, structure_path="B", content="New source", token_count=2)
        session.add_all([original_chunk, corrected_chunk, ChatSession(id="corrected", user_id=7)])
        await session.flush()
        original = ChatMessage(session_id="corrected", role="assistant", content="Old answer", review_status="approved")
        session.add(original)
        await session.flush()
        corrected = ChatMessage(
            session_id="corrected",
            role="expert",
            content="New answer",
            review_status="approved",
            reply_to_message_id=original.id,
        )
        session.add(corrected)
        await session.flush()
        session.add_all(
            [
                ChatCitation(message_id=original.id, chunk_id=original_chunk.id, quote="Old source"),
                ChatCitation(message_id=corrected.id, chunk_id=corrected_chunk.id, quote="New source"),
            ]
        )
        await session.commit()
        await invalidate_citations(session, [original_chunk.id])
        await session.commit()
        await session.refresh(original)
        assert original.review_status == "approved"
        await invalidate_citations(session, [corrected_chunk.id])
        await session.commit()
        await session.refresh(original)
        await session.refresh(corrected)
        assert original.review_status == "pending" and original.needs_expert
        assert corrected.review_status == "pending" and not corrected.needs_expert


async def test_user_memory_and_answer_case_constraints(session_factory):
    """Revisions 0010-0011 (research 2026-11-17): kinds and statuses are closed sets; one case per corrected answer."""
    from sqlalchemy import text

    async with session_factory() as session:
        for statement in (
            "INSERT INTO user_memories (id, user_id, kind, content) VALUES (gen_random_uuid(), 1, 'secret', 'x')",
            "INSERT INTO user_memories (id, user_id, kind, content) VALUES (gen_random_uuid(), 1, 'fact', '')",
            "INSERT INTO user_memories (id, user_id, kind, content, status) "
            "VALUES (gen_random_uuid(), 1, 'fact', 'x', 'deleted')",
            "INSERT INTO answer_cases (id, question, wrong_answer, corrected_answer, status) "
            "VALUES (gen_random_uuid(), 'q', 'w', 'c', 'draft')",
        ):
            with pytest.raises(IntegrityError):
                async with session.begin_nested():
                    await session.execute(text(statement))
        await session.execute(text("INSERT INTO user_memory_settings (user_id) VALUES (42)"))
        assert (await session.execute(text("SELECT enabled FROM user_memory_settings WHERE user_id = 42"))).scalar()
        # 0012: habits are a memory kind, with topic and evidence; user questions carry an embedding
        await session.execute(text("INSERT INTO user_memories (id, user_id, kind, content, topic, evidence) VALUES "
                                   "(gen_random_uuid(), 1, 'habit', 'Hay hỏi GTGT', 'Chủ đề hay hỏi', "
                                   "'{\"count\": 2}'::jsonb)"))
        assert (await session.execute(text(
            "SELECT count(*) FROM information_schema.columns WHERE table_name = 'chat_messages' "
            "AND column_name = 'embedding'"))).scalar() == 1

