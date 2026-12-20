"""Per-account memory and expert answer cases (migrations 0010, 0011). Every query is scoped by user_id; a user's
memory never reaches another account (research 2026-11-17 §4.4). Each call opens its own short transaction, so the
background learning after a turn never shares the turn's session."""

from datetime import UTC, datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.persistence.models import (
    AnswerCase,
    ChatCitation,
    ChatMessage,
    ChatSession,
    UserMemory,
    UserMemorySetting,
)


def _counted(stmt):
    """Only questions that may feed memory: a temporary chat's questions are marked memory_excluded."""
    return stmt.where(ChatMessage.conversation_state["memory_excluded"].as_boolean().is_not(True))


def _row(m: UserMemory, distance: float | None = None) -> dict:
    return {"id": m.id, "kind": m.kind, "content": m.content, "value": m.value or {}, "quote": m.quote,
            "topic": m.topic, "evidence": m.evidence or {},
            "created_at": m.created_at, "updated_at": m.updated_at, "last_used_at": m.last_used_at,
            **({"distance": float(distance)} if distance is not None else {})}


class SqlAlchemyMemoryRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def enabled(self, user_id: int) -> bool:
        async with self.session_factory() as s:
            row = await s.get(UserMemorySetting, user_id)
            return True if row is None else row.enabled

    async def set_enabled(self, user_id: int, enabled: bool) -> None:
        async with self.session_factory() as s:
            row = await s.get(UserMemorySetting, user_id)
            if row is None:
                s.add(UserMemorySetting(user_id=user_id, enabled=enabled))
            else:
                row.enabled = enabled
                row.updated_at = datetime.now(UTC)
            await s.commit()

    async def active(self, user_id: int, kinds: tuple[str, ...] | None = None) -> list[dict]:
        async with self.session_factory() as s:
            stmt = select(UserMemory).where(UserMemory.user_id == user_id, UserMemory.status == "active")
            if kinds:
                stmt = stmt.where(UserMemory.kind.in_(kinds))
            rows = await s.scalars(stmt.order_by(UserMemory.updated_at.desc()))
            return [_row(m) for m in rows]

    async def nearest(self, user_id: int, embedding: list[float], kinds: tuple[str, ...], limit: int,
                      max_distance: float) -> list[dict]:
        async with self.session_factory() as s:
            distance = UserMemory.embedding.cosine_distance(embedding)
            rows = await s.execute(
                select(UserMemory, distance.label("d"))
                .where(UserMemory.user_id == user_id, UserMemory.status == "active", UserMemory.kind.in_(kinds),
                       UserMemory.embedding.is_not(None), distance <= max_distance)
                .order_by(distance).limit(limit))
            return [_row(m, d) for m, d in rows.all()]

    async def add(self, user_id: int, kind: str, content: str, *, value: dict | None = None, quote: str | None = None,
                  source_message_id: str | None = None, embedding: list[float] | None = None,
                  replaces: list[str] | None = None, topic: str | None = None, evidence: dict | None = None) -> str:
        """Insert a memory; the ones it replaces become superseded by it (same transaction)."""
        async with self.session_factory() as s:
            memory = UserMemory(user_id=user_id, kind=kind, content=content[:500], value=value or {}, quote=quote,
                                source_message_id=source_message_id, embedding=embedding, topic=topic,
                                evidence=evidence or {})
            s.add(memory)
            await s.flush()
            if replaces:
                await s.execute(update(UserMemory).where(UserMemory.user_id == user_id, UserMemory.id.in_(replaces))
                                .values(status="superseded", superseded_by=memory.id, updated_at=datetime.now(UTC)))
            await s.commit()
            return memory.id

    async def retire(self, user_id: int, ids: list[str]) -> int:
        if not ids:
            return 0
        async with self.session_factory() as s:
            result = await s.execute(update(UserMemory).where(UserMemory.user_id == user_id, UserMemory.id.in_(ids))
                                     .values(status="superseded", updated_at=datetime.now(UTC)))
            await s.commit()
            return result.rowcount or 0

    async def touch(self, user_id: int, ids: list[str]) -> None:
        if not ids:
            return
        async with self.session_factory() as s:
            await s.execute(update(UserMemory).where(UserMemory.user_id == user_id, UserMemory.id.in_(ids))
                            .values(last_used_at=datetime.now(UTC)))
            await s.commit()

    async def edit(self, user_id: int, memory_id: str, content: str, embedding: list[float] | None) -> bool:
        async with self.session_factory() as s:
            result = await s.execute(
                update(UserMemory)
                .where(UserMemory.user_id == user_id, UserMemory.id == memory_id, UserMemory.status == "active")
                .values(content=content[:500], embedding=embedding, updated_at=datetime.now(UTC)))
            await s.commit()
            return bool(result.rowcount)

    async def delete(self, user_id: int, memory_id: str | None = None) -> int:
        """Delete one memory, or all of the user's (memory_id None). Superseded history goes too."""
        async with self.session_factory() as s:
            stmt = delete(UserMemory).where(UserMemory.user_id == user_id)
            if memory_id is not None:
                stmt = stmt.where(UserMemory.id == memory_id)
            await s.execute(update(UserMemory).where(UserMemory.user_id == user_id).values(superseded_by=None))
            result = await s.execute(stmt)
            await s.commit()
            return result.rowcount or 0

    async def add_case(self, message_id: str, question: str, wrong_answer: str, corrected_answer: str,
                       reason: str | None, created_by: int | None, embedding: list[float] | None) -> str:
        async with self.session_factory() as s:
            existing = await s.scalar(select(AnswerCase).where(AnswerCase.message_id == message_id))
            case = existing or AnswerCase(message_id=message_id)
            case.question, case.wrong_answer, case.corrected_answer = question, wrong_answer, corrected_answer
            case.reason, case.created_by, case.embedding, case.status = reason, created_by, embedding, "active"
            if existing is None:
                s.add(case)
            await s.commit()
            return case.id

    async def nearest_cases(self, embedding: list[float], limit: int, max_distance: float) -> list[dict]:
        async with self.session_factory() as s:
            distance = AnswerCase.embedding.cosine_distance(embedding)
            rows = await s.execute(
                select(AnswerCase, distance.label("d"))
                .where(AnswerCase.status == "active", AnswerCase.embedding.is_not(None), distance <= max_distance)
                .order_by(distance).limit(limit))
            found = rows.all()
            cited = await self._case_citations(s, [c.message_id for c, _ in found if c.message_id])
            return [{"id": c.id, "question": c.question, "corrected_answer": c.corrected_answer, "reason": c.reason,
                     "distance": float(d), "chunk_ids": cited.get(c.message_id, [])} for c, d in found]

    @staticmethod
    async def _case_citations(s, message_ids: list[str]) -> dict[str, list[str]]:
        """The passages the expert cited in the corrected answer of each case, in order (checked verbatim and in force
        when the expert approved it): the agent reads them as sources, the case itself is none (CASE_STORE_20261127).
        The latest expert answer of a message counts."""
        if not message_ids:
            return {}
        rows = await s.execute(
            select(ChatMessage.reply_to_message_id, ChatMessage.id, ChatCitation.chunk_id)
            .join(ChatCitation, ChatCitation.message_id == ChatMessage.id)
            .where(ChatMessage.role == "expert", ChatMessage.reply_to_message_id.in_(message_ids),
                   ChatCitation.chunk_id.is_not(None))
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id, ChatCitation.order_no))
        latest: dict[str, str] = {}
        cited: dict[str, list[str]] = {}
        for original, expert, chunk_id in rows.all():
            if latest.setdefault(original, expert) == expert and chunk_id not in cited.setdefault(original, []):
                cited[original].append(chunk_id)
        return cited

    # --- memory v2: the user's own conversations (research 2026-11-17-memory-v2-research) --------------------------

    async def recent_user_questions(self, user_id: int, limit: int) -> list[dict]:
        """The user's latest questions across conversations (only their words, as ChatGPT's chat history memory)."""
        async with self.session_factory() as s:
            rows = await s.execute(
                select(ChatMessage.id, ChatMessage.session_id, ChatMessage.content, ChatMessage.created_at)
                .join(ChatSession, ChatSession.id == ChatMessage.session_id)
                .where(ChatSession.user_id == user_id, ChatMessage.role == "user")
                .where(ChatMessage.conversation_state["memory_excluded"].as_boolean().is_not(True))
                .order_by(ChatMessage.created_at.desc()).limit(limit))
            return [{"id": i, "session_id": sid, "content": c, "created_at": at} for i, sid, c, at in rows.all()]

    async def count_user_questions(self, user_id: int) -> int:
        async with self.session_factory() as s:
            return int(await s.scalar(
                select(func.count(ChatMessage.id)).join(ChatSession, ChatSession.id == ChatMessage.session_id)
                .where(ChatSession.user_id == user_id, ChatMessage.role == "user")
                .where(ChatMessage.conversation_state["memory_excluded"].as_boolean().is_not(True))) or 0)

    async def recent_sessions(self, user_id: int, exclude_session: str | None, limit: int) -> list[dict]:
        """The user's latest other conversations: title, last activity, first question."""
        async with self.session_factory() as s:
            counted = _counted(select(ChatMessage.session_id).where(ChatMessage.role == "user"))
            stmt = select(ChatSession).where(ChatSession.user_id == user_id, ChatSession.id.in_(counted))
            if exclude_session:
                stmt = stmt.where(ChatSession.id != exclude_session)
            sessions = list(await s.scalars(stmt.order_by(ChatSession.updated_at.desc()).limit(limit)))
            first: dict[str, str] = {}
            if sessions:
                rows = await s.execute(
                    select(ChatMessage.session_id, ChatMessage.content)
                    .where(ChatMessage.session_id.in_([x.id for x in sessions]), ChatMessage.role == "user")
                    .distinct(ChatMessage.session_id).order_by(ChatMessage.session_id, ChatMessage.created_at))
                first = dict(rows.all())
            return [{"session_id": x.id, "title": x.title or "", "updated_at": x.updated_at,
                     "question": first.get(x.id, "")} for x in sessions]

    async def set_message_embedding(self, message_id: str, embedding: list[float]) -> None:
        async with self.session_factory() as s:
            await s.execute(update(ChatMessage).where(ChatMessage.id == message_id).values(embedding=embedding))
            await s.commit()

    async def unembedded_questions(self, limit: int) -> list[dict]:
        async with self.session_factory() as s:
            rows = await s.execute(select(ChatMessage.id, ChatMessage.content)
                                   .where(ChatMessage.role == "user", ChatMessage.embedding.is_(None))
                                   .where(ChatMessage.conversation_state["memory_excluded"].as_boolean().is_not(True))
                                   .limit(limit))
            return [{"id": i, "content": c} for i, c in rows.all()]

    async def nearest_past_exchanges(self, user_id: int, embedding: list[float], exclude_session: str | None,
                                     limit: int, max_distance: float) -> list[dict]:
        """The user's own past questions closest to this one, each with the answer that followed it (never an answer
        the user marked wrong or an expert rejected)."""
        async with self.session_factory() as s:
            distance = ChatMessage.embedding.cosine_distance(embedding)
            stmt = (select(ChatMessage, ChatSession.title, distance.label("d"))
                    .join(ChatSession, ChatSession.id == ChatMessage.session_id)
                    .where(ChatSession.user_id == user_id, ChatMessage.role == "user",
                           ChatMessage.embedding.is_not(None), distance <= max_distance)
                    .where(ChatMessage.conversation_state["memory_excluded"].as_boolean().is_not(True)))
            if exclude_session:
                stmt = stmt.where(ChatMessage.session_id != exclude_session)
            found = (await s.execute(stmt.order_by(distance).limit(limit))).all()
            out = []
            for question, title, d in found:
                answer = await s.scalar(
                    select(ChatMessage).where(ChatMessage.session_id == question.session_id,
                                              ChatMessage.role.in_(("assistant", "expert")),
                                              ChatMessage.created_at > question.created_at)
                    .order_by(ChatMessage.created_at).limit(1))
                usable = answer is not None and answer.is_correct is not False and answer.review_status != "rejected"
                out.append({"session_id": question.session_id, "title": title or "", "question": question.content,
                            "answer": answer.content if usable else "", "created_at": question.created_at,
                            "distance": float(d)})
            return out

    async def users_with_questions(self) -> list[int]:
        async with self.session_factory() as s:
            rows = await s.scalars(select(ChatSession.user_id).where(ChatSession.user_id.is_not(None)).distinct())
            return [int(u) for u in rows]

    async def replace_habits(self, user_id: int, habits: list[dict]) -> list[str]:
        """The newly learned habits replace the previous ones in one transaction. A habit with `keep_id` is the same
        habit restated: its row keeps its id (the page does not show it as newly learned); only text and counts
        change."""
        now = datetime.now(UTC)
        keep = [h["keep_id"] for h in habits if h.get("keep_id")]
        async with self.session_factory() as s:
            await s.execute(update(UserMemory).where(UserMemory.user_id == user_id, UserMemory.kind == "habit",
                                                     UserMemory.status == "active", UserMemory.id.not_in(keep))
                            .values(status="superseded", updated_at=now))
            ids = []
            for h in habits:
                if h.get("keep_id"):
                    await s.execute(update(UserMemory).where(UserMemory.user_id == user_id,
                                                             UserMemory.id == h["keep_id"])
                                    .values(content=h["content"][:500], topic=h["topic"], evidence=h["evidence"],
                                            updated_at=now))
                    ids.append(h["keep_id"])
                    continue
                memory = UserMemory(user_id=user_id, kind="habit", content=h["content"][:500], topic=h["topic"],
                                    evidence=h["evidence"])
                s.add(memory)
                await s.flush()
                ids.append(memory.id)
            await s.commit()
            return ids
