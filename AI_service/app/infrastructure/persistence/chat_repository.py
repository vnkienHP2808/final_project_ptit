from datetime import UTC, datetime

from sqlalchemy import delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.agent_action_repository import as_row
from app.infrastructure.persistence.models import (
    AgentAction,
    ChatCitation,
    ChatFile,
    ChatMessage,
    ChatReview,
    ChatSession,
    LegalChunk,
    LegalDocument,
)
from app.modules.tax_qa.domain.actions import action_card
from app.modules.tax_qa.domain.chat import ChatFileRecord, LegalBasis, MessageRecord, SessionRecord

TITLE_MAX_LENGTH = 255
EXCERPT_LENGTH = 200


def excerpt(text: str | None) -> str | None:
    return " ".join(text.split())[:EXCERPT_LENGTH] if text else None


async def get_or_create_session(
    session: AsyncSession, session_id: str, user_id: int | None, company_context: dict, first_question: str
) -> ChatSession:
    chat = await session.get(ChatSession, session_id)
    title = " ".join(first_question.split())[:TITLE_MAX_LENGTH] or None
    if chat is None:
        # Two first requests of one conversation can arrive together (a second file attached while the first is being
        # read): the later waits for the earlier to commit, then uses its session instead of failing on the key.
        await session.execute(insert(ChatSession).values(id=session_id, user_id=user_id, title=title,
                                                         company_context=company_context, status="active")
                              .on_conflict_do_nothing(index_elements=[ChatSession.id]))
        chat = await session.get(ChatSession, session_id)
    if company_context:
        chat.company_context = company_context
    if chat.title is None and title:
        # a session an upload made (spec 2026-11-30-chat-file-attachments §2.3): its first question names it
        chat.title = title
    return chat


async def recent_history(session: AsyncSession, session_id: str, max_turns: int) -> list[dict[str, str]]:
    rows = await session.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id, ChatMessage.role.in_(("user", "assistant", "expert")))
        .order_by(ChatMessage.created_at.desc())
        .limit(max_turns * 2)
    )
    messages = list(reversed(list(rows)))
    message_ids = [m.id for m in messages if m.role in {"assistant", "expert"}
                   and m.review_status != "rejected" and m.is_correct is not False]
    citations = await session.scalars(select(ChatCitation).where(ChatCitation.message_id.in_(message_ids))
                                     .order_by(ChatCitation.order_no)) if message_ids else []
    by_message = {}
    for citation in citations:
        by_message.setdefault(citation.message_id, []).append({"chunk_id": citation.chunk_id})
    history = []
    for message in messages:
        content = message.content
        # Clarification is a separate API field, but it is part of what the user saw.
        # Include it for all consumers, including old exchanges already in the DB.
        if message.role == "assistant" and message.clarification and message.clarification not in content:
            content = f"{content}\n{message.clarification}"
        history.append({"role": message.role, "content": content, "message_id": message.id,
                        "citations": by_message.get(message.id, []), "clarification": message.clarification,
                        "conversation_state": message.conversation_state or {}})
    return history


async def save_exchange(session: AsyncSession, session_id: str, question: str, result: dict) -> ChatMessage:
    now = datetime.now(UTC)
    user_fields = {"id": result["_user_message_id"]} if result.get("_user_message_id") else {}
    state = {}
    if result.get("_memory_excluded"):
        # a temporary chat (memory v2): this question never feeds the user's memory, habits or history search
        state["memory_excluded"] = True
    if result.get("_user_files"):
        state["files"] = list(result["_user_files"])  # the attachments this question was asked about
    if state:
        user_fields["conversation_state"] = state
    session.add(ChatMessage(session_id=session_id, role="user", content=question, created_at=now, **user_fields))
    reply = ChatMessage(
        session_id=session_id,
        role="assistant",
        content=result["answer"],
        intent=result.get("intent"),
        conversation_state=result.get("_conversation_state") or {},
        confidence=result.get("confidence"),
        needs_expert=bool(result.get("needs_expert")),
        review_status="pending" if result.get("needs_expert") else "unreviewed",
        clarification=result.get("clarification"),
        caveats=list(result.get("caveats") or []),
        trace_id=result.get("trace_id"),
        # strictly after the question so history ordering is stable
        created_at=now.replace(microsecond=min(now.microsecond + 1, 999_999)),
    )
    session.add(reply)
    await session.flush()
    turn = result.get("_user_message_id")
    if turn:  # spec 2026-11-21-agent-confirmed-actions §3.3: cards shown join the reply, the rest of the turn closes
        shown = [str(card["id"]) for card in result.get("actions") or []]
        if shown:
            await session.execute(update(AgentAction).where(
                AgentAction.session_id == session_id, AgentAction.turn_id == turn, AgentAction.id.in_(shown),
            ).values(message_id=reply.id))
        closing = [AgentAction.session_id == session_id, AgentAction.turn_id == turn, AgentAction.status == "proposed"]
        if shown:
            closing.append(AgentAction.id.not_in(shown))
        await session.execute(update(AgentAction).where(*closing).values(
            status="dismissed", result_detail="answer_failed", updated_at=now))
    for order, citation in enumerate(result.get("citations") or []):
        session.add(
            ChatCitation(
                message_id=reply.id,
                chunk_id=citation["chunk_id"],
                document_number=citation.get("document_number"),
                structure_path=citation.get("structure_path"),
                quote=citation.get("quote", ""),
                label=citation.get("label"),
                order_no=order,
            )
        )
    return reply


async def messages_with_citations(session: AsyncSession, session_id: str) -> list[dict]:
    messages = list(
        await session.scalars(
            select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at)
        )
    )
    citations = (
        list(
            await session.scalars(
                select(ChatCitation)
                .where(ChatCitation.message_id.in_([m.id for m in messages] or [""]))
                .order_by(ChatCitation.order_no)
            )
        )
        if messages
        else []
    )
    by_message: dict[str, list[dict]] = {}
    for c in citations:
        by_message.setdefault(c.message_id, []).append(
            {
                "chunk_id": c.chunk_id,
                "document_number": c.document_number,
                "structure_path": c.structure_path,
                "quote": c.quote,
                "label": c.label,
            }
        )
    cards: dict[str, list[dict]] = {}
    replies = [m.id for m in messages if m.role == "assistant"]
    if replies:
        now = datetime.now(UTC)
        for row in await session.scalars(select(AgentAction).where(AgentAction.message_id.in_(replies))
                                         .order_by(AgentAction.label)):
            cards.setdefault(row.message_id, []).append(action_card(as_row(row), now))
    return [
        {
            "message_id": m.id,
            "role": m.role,
            "content": m.content,
            "intent": m.intent,
            "confidence": m.confidence,
            "needs_expert": m.needs_expert,
            "clarification": m.clarification,
            "caveats": m.caveats or [],
            "reviewed_by": m.reviewed_by,
            "reviewed_at": m.reviewed_at,
            "review_status": m.review_status,
            "review_reason": m.review_reason,
            "reply_to_message_id": m.reply_to_message_id,
            "is_correct": m.is_correct,
            "feedback_note": m.feedback_note,
            "citations": by_message.get(m.id, []),
            "created_at": m.created_at,
            **({"product_resolution": m.conversation_state["product_resolution"]}
               if (m.conversation_state or {}).get("product_resolution") else {}),
            **({"web_sources": m.conversation_state["web_sources"]}
               if (m.conversation_state or {}).get("web_sources") else {}),
            **({"web_search_available": True} if (m.conversation_state or {}).get("web_offer")
               and "web_sources" not in m.conversation_state else {}),
            **({"actions": cards[m.id]} if m.id in cards else {}),
            **({"files": m.conversation_state["files"]}
               if m.role == "user" and (m.conversation_state or {}).get("files") else {}),
        }
        for m in messages
    ]


def file_record(row: ChatFile) -> ChatFileRecord:
    return ChatFileRecord(row.id, row.session_id, row.user_id, row.name, row.kind, row.pages, row.chars, row.content,
                          row.created_at)


def session_record(row: ChatSession) -> SessionRecord:
    return SessionRecord(row.id, row.user_id, row.title, row.status, row.company_context)


class SqlAlchemyChatRepository:
    """Maps ORM state to application records; never commits a transaction."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create_session(self, session_id, user_id, company_context, first_question) -> SessionRecord:
        return session_record(
            await get_or_create_session(self.session, session_id, user_id, company_context, first_question)
        )

    async def get_session(self, session_id: str, *, lock: bool = False) -> SessionRecord | None:
        stmt = select(ChatSession).where(ChatSession.id == session_id)
        row = await self.session.scalar(stmt.with_for_update() if lock else stmt)
        return session_record(row) if row else None

    async def get_message(self, message_id: str, *, lock: bool = False) -> MessageRecord | None:
        stmt = select(ChatMessage).where(ChatMessage.id == message_id)
        row = await self.session.scalar(stmt.with_for_update() if lock else stmt)
        return (
            MessageRecord(row.id, row.session_id, row.role, row.content, row.review_status, row.reply_to_message_id)
            if row
            else None
        )

    async def acquire_session_lock(self, session_id: str, until: datetime, now: datetime) -> bool:
        # Atomic: a concurrent request waits on the row lock, then sees the new locked_until and is refused.
        result = await self.session.execute(
            update(ChatSession)
            .where(
                ChatSession.id == session_id,
                or_(ChatSession.locked_until.is_(None), ChatSession.locked_until <= now),
            )
            .values(locked_until=until)
            .returning(ChatSession.id)
        )
        return result.scalar_one_or_none() is not None

    async def delete_session(self, session_id: str, now: datetime) -> bool:
        # Same condition as acquire_session_lock: a session a turn is answering is not deleted under it. Messages,
        # citations and reviews go with it (ON DELETE CASCADE).
        result = await self.session.execute(
            delete(ChatSession)
            .where(
                ChatSession.id == session_id,
                or_(ChatSession.locked_until.is_(None), ChatSession.locked_until <= now),
            )
            .returning(ChatSession.id)
        )
        return result.scalar_one_or_none() is not None

    async def question_for(self, message_id: str) -> str | None:
        """The latest user message before this answer in its session (the question it replied to)."""
        answer = await self.session.get(ChatMessage, message_id)
        if answer is None:
            return None
        return await self.session.scalar(
            select(ChatMessage.content)
            .where(ChatMessage.session_id == answer.session_id, ChatMessage.role == "user",
                   ChatMessage.created_at <= answer.created_at)
            .order_by(ChatMessage.created_at.desc()).limit(1))

    async def release_session_lock(self, session_id: str) -> None:
        await self.session.execute(
            update(ChatSession)
            .where(ChatSession.id == session_id)
            .values(locked_until=None, updated_at=datetime.now(UTC))
        )

    async def has_reviewable_messages(self, session_id: str) -> bool:
        return bool(
            await self.session.scalar(
                select(
                    exists().where(
                        ChatMessage.session_id == session_id,
                        or_(
                            ChatMessage.needs_expert.is_(True),
                            ChatMessage.review_status.in_(("pending", "approved", "rejected")),
                        ),
                    )
                )
            )
        )

    async def recent_history(self, session_id, max_turns) -> list[dict[str, str]]:
        return await recent_history(self.session, session_id, max_turns)

    async def save_exchange(self, session_id, question, result) -> str:
        return (await save_exchange(self.session, session_id, question, result)).id

    async def messages_with_citations(self, session_id) -> list[dict]:
        return await messages_with_citations(self.session, session_id)

    async def citations_for(self, message_id) -> list[dict]:
        rows = await self.session.scalars(select(ChatCitation).where(ChatCitation.message_id == message_id))
        return [{"chunk_id": row.chunk_id, "quote": row.quote} for row in rows]

    async def legal_basis(self, chunk_id) -> LegalBasis | None:
        chunk = await self.session.get(LegalChunk, chunk_id) if chunk_id else None
        document = await self.session.get(LegalDocument, chunk.document_id) if chunk else None
        if chunk is None or document is None:
            return None
        return LegalBasis(
            chunk.content,
            chunk.status,
            document.status,
            chunk.effective_from,
            chunk.effective_to,
            document.effective_from,
            document.effective_to,
        )

    async def set_session_status(self, session_id, status) -> None:
        row = await self.session.get(ChatSession, session_id)
        row.status = status

    async def record_review_decision(self, message_id, reviewer_id, approved, reason, now) -> None:
        row = await self.session.get(ChatMessage, message_id)
        row.reviewed_by = reviewer_id
        row.reviewed_at = now
        row.review_status = "approved" if approved else "rejected"
        row.review_reason = reason
        row.needs_expert = False

    async def add_expert_answer(self, session_id, message_id, content, reviewer_id, now, citations) -> str:
        corrected = ChatMessage(
            session_id=session_id,
            role="expert",
            content=content,
            created_at=now,
            reply_to_message_id=message_id,
            review_status="approved",
            reviewed_by=reviewer_id,
            reviewed_at=now,
        )
        self.session.add(corrected)
        await self.session.flush()
        for order, citation in enumerate(citations):
            chunk = await self.session.get(LegalChunk, citation["chunk_id"])
            document = await self.session.get(LegalDocument, chunk.document_id)
            self.session.add(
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
        return corrected.id

    async def add_review(self, message_id, corrected_id, reviewer_id, approved, reason) -> None:
        self.session.add(
            ChatReview(
                message_id=message_id,
                corrected_message_id=corrected_id,
                reviewer_id=reviewer_id,
                decision="approved" if approved else "rejected",
                reason=reason,
            )
        )
        await self.session.flush()

    async def pending_count(self, session_id) -> int:
        return await self.session.scalar(
            select(func.count())
            .select_from(ChatMessage)
            .where(
                ChatMessage.session_id == session_id,
                ChatMessage.needs_expert.is_(True),
            )
        )

    async def conversation_state(self, message_id: str) -> dict:
        message = await self.session.get(ChatMessage, message_id)
        return dict(message.conversation_state or {}) if message else {}

    async def update_conversation_state(self, message_id: str, values: dict) -> None:
        message = await self.session.get(ChatMessage, message_id)
        message.conversation_state = {**(message.conversation_state or {}), **values}  # a new dict: JSONB change seen

    async def set_feedback(self, message_id, is_correct, note) -> None:
        message = await self.session.get(ChatMessage, message_id)
        message.is_correct = is_correct
        message.feedback_note = note

    async def flag_for_review(self, message_id) -> bool:
        message = await self.session.get(ChatMessage, message_id)
        if message is None:
            return False
        message.needs_expert = True
        message.review_status = "pending"
        message.review_reason = "User reported an incorrect answer"
        return True

    async def list_sessions(self, user_id: int | None, offset: int, limit: int) -> list[dict]:
        owner = ChatSession.user_id == user_id if user_id is not None else ChatSession.user_id.is_(None)
        rows = list(
            await self.session.scalars(
                # a session an upload made has no title and no message yet: not a conversation to list
                select(ChatSession).where(owner, or_(ChatSession.title.is_not(None),
                                                     exists().where(ChatMessage.session_id == ChatSession.id)))
                .order_by(ChatSession.updated_at.desc(), ChatSession.id).offset(offset).limit(limit)
            )
        )
        last: dict[str, str] = {}
        if rows:
            latest = (
                select(ChatMessage.session_id, ChatMessage.content)
                .where(ChatMessage.session_id.in_([row.id for row in rows]))
                .distinct(ChatMessage.session_id)
                .order_by(ChatMessage.session_id, ChatMessage.created_at.desc())
            )
            last = {session_id: content for session_id, content in (await self.session.execute(latest)).all()}
        return [
            {"id": row.id, "title": row.title, "status": row.status, "updated_at": row.updated_at,
             "last_message_excerpt": excerpt(last.get(row.id))}
            for row in rows
        ]

    async def add_file(self, session_id: str, user_id: int | None, name: str, kind: str, pages: int | None,
                       content: str) -> ChatFileRecord:
        row = ChatFile(session_id=session_id, user_id=user_id, name=name[:255], kind=kind, pages=pages,
                       chars=len(content), content=content)
        self.session.add(row)
        await self.session.flush()
        return file_record(row)

    async def session_files(self, session_id: str, ids: list[str] | None = None) -> list[ChatFileRecord]:
        query = select(ChatFile).where(ChatFile.session_id == session_id)
        if ids is not None:
            query = query.where(ChatFile.id.in_(ids or [""]))
        rows = await self.session.scalars(query.order_by(ChatFile.created_at, ChatFile.id))
        return [file_record(row) for row in rows]

    async def delete_file(self, session_id: str, file_id: str) -> bool:
        deleted = await self.session.execute(
            delete(ChatFile).where(ChatFile.session_id == session_id, ChatFile.id == file_id))
        return bool(deleted.rowcount)

    async def review_queue(self, status: str, offset: int, limit: int) -> list[dict]:
        if status == "pending":
            condition = or_(ChatMessage.needs_expert.is_(True), ChatMessage.review_status == "pending")
        else:
            condition = ChatMessage.review_status == status
        rows = (
            await self.session.execute(
                select(ChatMessage, ChatSession.user_id)
                .join(ChatSession, ChatSession.id == ChatMessage.session_id)
                .where(ChatMessage.role == "assistant", condition)
                .order_by(ChatMessage.created_at, ChatMessage.id).offset(offset).limit(limit)
            )
        ).all()
        items = []
        for message, asked_by in rows:
            question = await self.session.scalar(
                select(ChatMessage.content)
                .where(ChatMessage.session_id == message.session_id, ChatMessage.role == "user",
                       ChatMessage.created_at < message.created_at)
                .order_by(ChatMessage.created_at.desc()).limit(1)
            )
            citations = await self.session.scalars(
                select(ChatCitation).where(ChatCitation.message_id == message.id).order_by(ChatCitation.order_no)
            )
            items.append({
                "message_id": message.id, "session_id": message.session_id, "asked_by": asked_by,
                "question": question, "answer": message.content,
                "citations": [{"chunk_id": c.chunk_id, "document_number": c.document_number,
                               "structure_path": c.structure_path, "quote": c.quote, "label": c.label}
                              for c in citations],
                "caveats": message.caveats or [], "review_status": message.review_status,
                "needs_expert": message.needs_expert, "created_at": message.created_at,
            })
        return items
