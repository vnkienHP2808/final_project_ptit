from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_tables import ChatCitation, ChatMessage, ChatSession

TITLE_MAX_LENGTH = 255


async def get_or_create_session(
    session: AsyncSession, session_id: str, user_id: int | None, company_context: dict, first_question: str
) -> ChatSession:
    chat = await session.get(ChatSession, session_id)
    if chat is None:
        chat = ChatSession(
            id=session_id,
            user_id=user_id,
            title=" ".join(first_question.split())[:TITLE_MAX_LENGTH],
            company_context=company_context,
            status="active",
        )
        session.add(chat)
        await session.flush()
    elif company_context:
        chat.company_context = company_context
    return chat


async def recent_history(session: AsyncSession, session_id: str, max_turns: int) -> list[dict[str, str]]:
    rows = await session.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id, ChatMessage.role.in_(("user", "assistant", "expert")))
        .order_by(ChatMessage.created_at.desc())
        .limit(max_turns * 2)
    )
    return [{"role": m.role, "content": m.content} for m in reversed(list(rows))]


async def save_exchange(session: AsyncSession, session_id: str, question: str, result: dict) -> ChatMessage:
    now = datetime.now(UTC)
    session.add(ChatMessage(session_id=session_id, role="user", content=question, created_at=now))
    reply = ChatMessage(
        session_id=session_id,
        role="assistant",
        content=result["answer"],
        intent=result.get("intent"),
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
        }
        for m in messages
    ]
