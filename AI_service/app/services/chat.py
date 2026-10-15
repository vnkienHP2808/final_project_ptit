"""Workflow boundary of Luồng 1: load history, run the graph, persist the exchange, citations and traces."""

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.graphs.tax_qa.graph import TaxQADeps, run_tax_qa
from app.models.ai_tables import ChatCitation, ChatMessage, ChatReview, ChatSession, LegalChunk, LegalDocument
from app.repositories import chat as chat_repo
from app.tracing import TraceContext, trace_rows


def _check_owner(chat: ChatSession, user_id: int | None) -> None:
    """A session belongs to the user who opened it; others may neither read nor append to it."""
    if chat.user_id is not None and user_id is not None and chat.user_id != user_id:
        raise HTTPException(403, "Chat session belongs to another user")


class ChatService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession], deps: TaxQADeps) -> None:
        self.session_factory = session_factory
        self.deps = deps

    async def ask(self, session_id: str, question: str, company_context: dict, user_id: int | None) -> dict:
        async with self.session_factory() as session:
            chat = await chat_repo.get_or_create_session(session, session_id, user_id, company_context, question)
            _check_owner(chat, user_id)
            history = await chat_repo.recent_history(session, session_id, self.deps.settings.history_max_turns)
            context = company_context or chat.company_context or {}
            await session.commit()

        trace = TraceContext(flow="tax_qa", session_id=session_id)
        result = await run_tax_qa(
            {"session_id": session_id, "question": question, "company_context": context, "history": history},
            self.deps,
            trace,
        )

        async with self.session_factory() as session:
            reply = await chat_repo.save_exchange(session, session_id, question, result)
            if result.get("needs_expert"):
                chat = await session.get(ChatSession, session_id)
                chat.status = "pending_expert"
            session.add_all(trace_rows(trace))
            await session.commit()
        return {**result, "session_id": session_id, "message_id": reply.id}

    async def history(self, session_id: str, user_id: int | None = None) -> dict:
        async with self.session_factory() as session:
            chat = await session.get(ChatSession, session_id)
            if chat is None:
                raise HTTPException(404, "Chat session not found")
            _check_owner(chat, user_id)
            messages = await chat_repo.messages_with_citations(session, session_id)
            return {"session_id": session_id, "title": chat.title, "status": chat.status, "messages": messages}

    async def expert_review(
        self,
        session_id: str,
        message_id: str,
        reviewed_answer: str,
        reviewer_id: int,
        approved: bool,
        reason: str | None = None,
        citations: list[dict] | None = None,
    ) -> dict:
        if not approved and not (reason or "").strip():
            raise HTTPException(422, "A rejection reason is required")
        async with self.session_factory() as session:
            chat = await session.scalar(select(ChatSession).where(ChatSession.id == session_id).with_for_update())
            message = await session.scalar(select(ChatMessage).where(ChatMessage.id == message_id).with_for_update())
            if chat is None or message is None or message.session_id != session_id or message.role != "assistant":
                raise HTTPException(404, "Assistant message not found in this session")
            if message.review_status in {"approved", "rejected"}:
                raise HTTPException(409, "This answer has already been reviewed")
            original_citations = list(
                await session.scalars(select(ChatCitation).where(ChatCitation.message_id == message_id))
            )
            edited = approved and bool(reviewed_answer.strip()) and reviewed_answer.strip() != message.content.strip()
            if edited and original_citations and not citations:
                raise HTTPException(422, "An edited legal answer requires its own citations")
            basis = citations if edited else [{"chunk_id": c.chunk_id, "quote": c.quote} for c in original_citations]
            if approved:
                from datetime import date

                for citation in basis or []:
                    chunk = (
                        await session.get(LegalChunk, citation.get("chunk_id")) if citation.get("chunk_id") else None
                    )
                    document = await session.get(LegalDocument, chunk.document_id) if chunk else None
                    today = date.today()
                    if (
                        chunk is None
                        or document is None
                        or chunk.status != "active"
                        or document.status != "active"
                        or any(
                            (row.effective_from and row.effective_from > today)
                            or (row.effective_to and row.effective_to <= today)
                            for row in (chunk, document)
                        )
                    ):
                        raise HTTPException(409, "Legal basis is no longer active; revise the answer and its citations")
                    if not citation.get("quote", "").strip() or citation["quote"] not in chunk.content:
                        raise HTTPException(422, "Citation quote must belong to its source chunk")
            now = datetime.now(UTC)
            message.reviewed_by = reviewer_id
            message.reviewed_at = now
            message.review_status = "approved" if approved else "rejected"
            message.review_reason = reason
            message.needs_expert = False
            corrected = None
            if edited:
                corrected = ChatMessage(
                    session_id=session_id,
                    role="expert",
                    content=reviewed_answer.strip(),
                    created_at=now,
                    reply_to_message_id=message_id,
                    review_status="approved",
                    reviewed_by=reviewer_id,
                    reviewed_at=now,
                )
                session.add(corrected)
                await session.flush()
                for order, citation in enumerate(citations or []):
                    chunk = await session.get(LegalChunk, citation["chunk_id"])
                    document = await session.get(LegalDocument, chunk.document_id)
                    session.add(
                        ChatCitation(
                            message_id=corrected.id,
                            chunk_id=chunk.id,
                            quote=citation["quote"],
                            document_number=document.document_number,
                            structure_path=chunk.structure_path,
                            label=citation.get("label"),
                            order_no=order,
                        )
                    )
            session.add(
                ChatReview(
                    message_id=message_id,
                    corrected_message_id=corrected.id if corrected else None,
                    reviewer_id=reviewer_id,
                    decision=message.review_status,
                    reason=reason,
                )
            )
            await session.flush()
            pending = await session.scalar(
                select(func.count())
                .select_from(ChatMessage)
                .where(ChatMessage.session_id == session_id, ChatMessage.needs_expert.is_(True))
            )
            chat.status = "pending_expert" if pending else "active"
            await session.commit()
            return {"session_id": session_id, "message_id": message_id, "status": chat.status, "approved": approved}

    async def feedback(
        self, session_id: str, message_id: str, user_id: int | None, is_correct: bool, note: str | None
    ) -> dict:
        async with self.session_factory() as session:
            chat = await session.scalar(select(ChatSession).where(ChatSession.id == session_id).with_for_update())
            if chat is None:
                raise HTTPException(404, "Chat session not found")
            _check_owner(chat, user_id)
            message = await session.scalar(select(ChatMessage).where(ChatMessage.id == message_id).with_for_update())
            if message is None or message.session_id != session_id or message.role not in {"assistant", "expert"}:
                raise HTTPException(404, "Answer not found in this session")
            message.is_correct = is_correct
            message.feedback_note = note
            if not is_correct:
                target = (
                    await session.get(ChatMessage, message.reply_to_message_id) if message.role == "expert" else message
                )
                if target:
                    target.needs_expert = True
                    target.review_status = "pending"
                    target.review_reason = "User reported an incorrect answer"
                    chat.status = "pending_expert"
            await session.commit()
            return {"message_id": message_id, "is_correct": is_correct, "status": chat.status}
