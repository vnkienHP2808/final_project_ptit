"""Workflow boundary of Luồng 1: load history, run the graph, persist the exchange, citations and traces."""

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.graphs.tax_qa.graph import TaxQADeps, run_tax_qa
from app.models.ai_tables import ChatMessage, ChatSession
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
        self, session_id: str, message_id: str, reviewed_answer: str, reviewer_id: int, approved: bool
    ) -> dict:
        async with self.session_factory() as session:
            chat = await session.get(ChatSession, session_id)
            message = await session.get(ChatMessage, message_id)
            if chat is None or message is None or message.session_id != session_id or message.role != "assistant":
                raise HTTPException(404, "Assistant message not found in this session")
            now = datetime.now(UTC)
            message.reviewed_by = reviewer_id
            message.reviewed_at = now
            if reviewed_answer.strip() and reviewed_answer.strip() != message.content.strip():
                session.add(ChatMessage(session_id=session_id, role="expert", content=reviewed_answer, created_at=now))
            if approved:
                message.needs_expert = False
                chat.status = "active"
            await session.commit()
            return {"session_id": session_id, "message_id": message_id, "status": chat.status, "approved": approved}
