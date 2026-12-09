"""Per-account memory and learning from feedback (research 2026-11-17-user-memory-research, decided 17/11).

- Before a turn (hot path, no model call): the user's address pair (updated at once when the message asks for one),
  their preferences, the facts and corrections relevant to the question, and the expert-corrected cases similar to it.
- After a turn (background, one cheap model call): durable preferences, facts and corrections the user stated, each kept
  only with a verbatim quote; a newer note on the same point supersedes the older one (Mem0-style update).
- Feedback: a "Cần xem lại" with a note teaches this user's memory at once (PAHF post-action channel); only an expert's
  corrected answer becomes a case for every account (Memento-style case bank).
Nothing here ever fails a turn: a memory error is logged and the turn answers without memory.
"""

import logging
import math
import re
from typing import Any, Protocol

from app.modules.tax_qa.domain.memory import (
    DEFAULT_ADDRESS,
    MIN_HABIT_SESSIONS,
    NOTE_KINDS,
    HabitProposals,
    MemoryProposals,
    checked_habits,
    detect_address,
    detect_command,
    is_sensitive,
    quote_in,
    refers_to_history,
    topic_of,
)

log = logging.getLogger(__name__)

PREFERENCES_IN_PROMPT = 3
RELEVANT_NOTES = 4
# Cosine distances (bge-m3), measured 17/11 on pairs of real sentences: the same point restated 0.055, the opposite
# preference ("ngắn" / "chi tiết") 0.185, two different preferences 0.41; a question and a related note 0.54, an
# unrelated one 0.66; an expert case asked again in other words 0.115, a close but different question 0.206.
RELEVANT_DISTANCE = 0.58  # farther notes do not concern the question
# A new note this close to an old one of the same kind replaces it (an update or a change of mind)
SAME_POINT_DISTANCE = 0.25
FORGET_DISTANCE = 0.35
# An expert case guides only the same question, not a neighbouring one. 0.16 (17/11, one pair) found 3 of 8 cases asked
# again in other words; measured 27/11 (CASE_STORE_20261127) the restatements lie at 0.082-0.189 and a question on the
# same topic but another point at 0.190 or more from the nearest case: 0.18 finds 5 of 8 and none of the 8 others.
CASE_DISTANCE = 0.18
CASES_IN_PROMPT = 2

HABITS_IN_PROMPT = 4
RECENT_SESSIONS = 8  # as ChatGPT's recent conversation summary (about 15 there; fewer here, every prompt pays for it)
HISTORY_RESULTS = 3
HISTORY_DISTANCE = 0.5  # a past question this close to one that refers back to it is the conversation meant
HABIT_EVERY = 5  # re-learn habits after every 5 questions of the user
HABIT_QUESTIONS = 30

HABIT_SYSTEM = """Bạn rút THÓI QUEN của một người dùng trợ lý thuế từ các câu hỏi gần đây của chính họ.
Mỗi thói quen là một câu ngắn ngôi thứ ba, thuộc một chủ đề:
- "Chủ đề hay hỏi": loại thuế, kỳ (tháng/quý/năm), nghiệp vụ hay hỏi (hạn nộp, hóa đơn, quyết toán...).
- "Vai trò và công việc": điều các câu hỏi cho thấy về công việc của họ (phụ trách lương, kho, bán hàng...).
- "Cách muốn được trả lời": cách hỏi lặp lại cho thấy họ muốn câu trả lời thế nào (luôn hỏi số cụ thể, hỏi ngắn...).
Chỉ nêu điều lặp lại ở NHIỀU câu hỏi; "evidence" liệt kê mã câu hỏi (Q…) chứng minh, ít nhất 2 câu ở 2 cuộc
trò chuyện (S…) khác nhau. Không đoán thông tin cá nhân, không ghi số liệu của một kỳ. Tối đa 5 thói quen;
không có gì lặp lại thì trả items rỗng."""


def _core(habit: str) -> str:
    """A habit without its code-written count, for comparing two wordings of the same habit."""
    return re.sub(r"\s*\(\d+ lần, \d+ cuộc trò chuyện\)$", "", habit)


def _distance(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 1 - dot / norm if norm else 1.0


def _day(value) -> str:
    return value.strftime("%d/%m/%Y") if hasattr(value, "strftime") else str(value or "")[:10]


EXTRACT_SYSTEM = """Bạn trích BỘ NHỚ DÀI HẠN về một người dùng trợ lý thuế từ lời của chính họ.
Chỉ lấy điều còn đúng ở các cuộc trò chuyện sau, tối đa 3 mục:
- preference: cách người dùng muốn được trả lời (ngắn/dài, có bảng, theo quý hay tháng, không cần nêu điều luật...).
- fact: thông tin ổn định về người dùng hoặc công việc của họ (chức vụ, chi nhánh, mặt hàng chính,
  kỳ khai quen dùng...).
- correction: người dùng chỉ ra trợ lý đã sai hoặc làm chưa đúng ý và cách đúng phải là gì.
KHÔNG lấy: câu hỏi; số liệu chỉ của một kỳ (doanh thu quý 3, BHXH tháng 9...); loại hình/ngành nghề công ty
(đã có hồ sơ công ty); cách xưng hô (hệ thống tự nhận); điều trợ lý nói.
"quote" phải là NGUYÊN VĂN một đoạn trong lời người dùng. "content" là một câu ngắn tiếng Việt về người dùng
(ví dụ "Người dùng muốn câu trả lời ngắn, có bảng tổng hợp").
Nếu người dùng bảo quên điều gì, trả action "forget" với content mô tả điều cần quên.
Không có gì đáng nhớ thì trả items rỗng."""


class MemoryRepository(Protocol):
    async def enabled(self, user_id: int) -> bool: ...
    async def set_enabled(self, user_id: int, enabled: bool) -> None: ...
    async def active(self, user_id: int, kinds: tuple[str, ...] | None = None) -> list[dict]: ...
    async def nearest(self, user_id: int, embedding: list[float], kinds: tuple[str, ...], limit: int,
                      max_distance: float) -> list[dict]: ...
    async def add(self, user_id: int, kind: str, content: str, **kwargs: Any) -> str: ...
    async def retire(self, user_id: int, ids: list[str]) -> int: ...
    async def touch(self, user_id: int, ids: list[str]) -> None: ...
    async def edit(self, user_id: int, memory_id: str, content: str, embedding: list[float] | None) -> bool: ...
    async def delete(self, user_id: int, memory_id: str | None = None) -> int: ...
    async def add_case(self, message_id: str, question: str, wrong_answer: str, corrected_answer: str,
                       reason: str | None, created_by: int | None, embedding: list[float] | None) -> str: ...
    async def nearest_cases(self, embedding: list[float], limit: int, max_distance: float) -> list[dict]: ...


class MemoryService:
    def __init__(self, repository: MemoryRepository, embedder: Any, gateway: Any) -> None:
        self.repository = repository
        self.embedder = embedder
        self.gateway = gateway

    async def _embed(self, text: str) -> list[float] | None:
        try:
            return await self.embedder.embed_query(text)
        except Exception:  # noqa: BLE001 - no embedding means no similarity, never a failed turn
            log.warning("memory embedding failed", exc_info=True)
            return None

    async def address(self, user_id: int) -> dict:
        rows = await self.repository.active(user_id, ("address",))
        return dict(rows[0]["value"]) if rows and rows[0].get("value") else dict(DEFAULT_ADDRESS)

    async def turn_context(self, user_id: int | None, question: str, session_id: str | None = None,
                           use_memory: bool = True) -> dict:
        """What the answer of this turn reads (research 2026-11-17 + memory v2): address, notes, habits, recent
        conversations, past exchanges the user refers to, and expert cases. Explicit "nhớ/quên" commands are applied
        at once and reported in `saved`/`forgotten` for the answer to confirm. Expert cases are system-wide and come
        even when memory is off; a temporary chat (use_memory False) reads and writes nothing else."""
        context: dict = {"address": dict(DEFAULT_ADDRESS), "notes": [], "habits": [], "recent": [], "history": [],
                         "cases": [], "used_ids": [], "saved": [], "forgotten": [], "missing": [], "refused": False}
        try:
            embedding = await self._embed(question)
            context["_embedding"] = embedding
            if embedding is not None:
                context["cases"] = await self.repository.nearest_cases(embedding, CASES_IN_PROMPT, CASE_DISTANCE)
            if user_id is None or not use_memory or not await self.repository.enabled(user_id):
                return context
            context["enabled"] = True
            address = await self.address(user_id)
            asked = detect_address(question)
            if asked and asked != address:
                old = await self.repository.active(user_id, ("address",))
                await self.repository.add(
                    user_id, "address", f"Gọi người dùng là {asked['user']}, tự xưng {asked['self']}",
                    value=asked, quote=question[:300], replaces=[r["id"] for r in old])
                address = asked
            context["address"] = address
            await self._apply_command(user_id, question, context)
            preferences = (await self.repository.active(user_id, ("preference",)))[:PREFERENCES_IN_PROMPT]
            relevant = (await self.repository.nearest(user_id, embedding, ("fact", "correction"), RELEVANT_NOTES,
                                                      RELEVANT_DISTANCE) if embedding is not None else [])
            habits = (await self.repository.active(user_id, ("habit",)))[:HABITS_IN_PROMPT]
            used = [*preferences, *relevant]
            context["notes"] = [r["content"] for r in used]
            context["habits"] = [r["content"] for r in habits]
            context["used_ids"] = [r["id"] for r in [*used, *habits]]
            context["recent"] = [{"session_id": r["session_id"], "date": _day(r["updated_at"]), "title": r["title"],
                                  "question": r["question"]}
                                 for r in await self.repository.recent_sessions(user_id, session_id, RECENT_SESSIONS)]
            if embedding is not None and refers_to_history(question):
                past = await self.repository.nearest_past_exchanges(user_id, embedding, session_id,
                                                                    HISTORY_RESULTS * 2, HISTORY_DISTANCE)
                seen: set[str] = set()
                for h in past:  # the same question asked in several chats is one past exchange
                    key = " ".join(h["question"].lower().split())
                    if key in seen or len(context["history"]) >= HISTORY_RESULTS:
                        continue
                    seen.add(key)
                    context["history"].append({"session_id": h["session_id"], "date": _day(h["created_at"]),
                                               "title": h["title"], "question": h["question"], "answer": h["answer"]})
            await self.repository.touch(user_id, context["used_ids"])
        except Exception:  # noqa: BLE001
            log.warning("memory context unavailable", exc_info=True)
        return context

    async def _apply_command(self, user_id: int, question: str, context: dict) -> None:
        """"Nhớ giúp …", "từ giờ …", "quên … đi", "quên hết": applied now, confirmed in this answer."""
        command = detect_command(question)
        if command is None:
            return
        if command["action"] == "forget_all":
            if await self.repository.delete(user_id):
                context["forgotten"].append("mọi điều đã ghi nhớ về " + context["address"]["user"])
                context["address"] = dict(DEFAULT_ADDRESS)
            return
        if command["action"] == "forget":
            embedding = await self._embed(command["content"])
            near = (await self.repository.nearest(user_id, embedding, (*NOTE_KINDS, "habit"), 5, FORGET_DISTANCE)
                    if embedding is not None else [])
            if near and await self.repository.retire(user_id, [r["id"] for r in near]):
                context["forgotten"].append(command["content"])
            else:
                context["missing"].append(command["content"])
            return
        if is_sensitive(command["content"]):
            context["refused"] = True
            return
        embedding = await self._embed(command["content"])
        same = (await self.repository.nearest(user_id, embedding, (command["kind"],), 3, SAME_POINT_DISTANCE)
                if embedding is not None else [])
        new_id = await self.repository.add(user_id, command["kind"], command["content"], quote=question[:300],
                                           embedding=embedding, replaces=[r["id"] for r in same])
        context["saved"].append({"id": new_id, "kind": command["kind"], "content": command["content"]})

    async def after_turn(self, user_id: int | None, question: str, answer: str, user_message_id: str,
                         embedding: list[float] | None) -> int:
        """Background after the answer is saved: index the question for later search, learn what the user said, and
        every HABIT_EVERY questions re-learn their habits. Returns how many memories changed."""
        if user_id is None:
            return 0
        try:
            if embedding is not None:
                await self.repository.set_message_embedding(user_message_id, embedding)
            changed = await self.learn(user_id, question, answer, user_message_id)
            if await self.repository.count_user_questions(user_id) % HABIT_EVERY == 0:
                changed += await self.consolidate(user_id)
            return changed
        except Exception:  # noqa: BLE001
            log.warning("memory after-turn failed", exc_info=True)
            return 0

    async def consolidate(self, user_id: int) -> int:
        """Habits from the user's latest questions across conversations (ChatGPT "dreaming", Claude memory topics):
        a cheap model proposes, code keeps only habits proven by questions from at least two conversations."""
        try:
            if not await self.repository.enabled(user_id):
                return 0
            rows = await self.repository.recent_user_questions(user_id, HABIT_QUESTIONS)
            if len(rows) < 4 or len({r["session_id"] for r in rows}) < MIN_HABIT_SESSIONS:
                return 0
            sessions = {sid: f"S{i}" for i, sid in enumerate(dict.fromkeys(r["session_id"] for r in rows), start=1)}
            questions = {f"Q{i}": r for i, r in enumerate(reversed(rows), start=1)}
            listing = "\n".join(f"{q} [{sessions[r['session_id']]}, {_day(r['created_at'])}]: {r['content'][:220]}"
                                for q, r in questions.items())
            proposals = await self.gateway.structured_completion(
                "rewrite", HABIT_SYSTEM, f"CÁC CÂU HỎI GẦN ĐÂY CỦA NGƯỜI DÙNG:\n{listing}", HabitProposals,
                node_name="memory_habits")
            habits = checked_habits(proposals.items, questions)
            # A habit that only restates something the user said explicitly is not kept twice
            stated = [await self._embed(r["content"].removeprefix("Người dùng dặn: "))
                      for r in await self.repository.active(user_id, NOTE_KINDS)]
            kept_habits = []
            for habit in habits:
                vector = await self._embed(_core(habit["content"]))
                if vector and any(v and _distance(vector, v) <= SAME_POINT_DISTANCE for v in stated):
                    continue
                kept_habits.append(habit)
            habits = kept_habits
            old = await self.repository.active(user_id, ("habit",))
            old_vectors = [(r["id"], await self._embed(_core(r["content"]))) for r in old]
            kept: set[str] = set()
            for habit in habits:
                vector = await self._embed(_core(habit["content"]))
                match = min(((rid, _distance(vector, v)) for rid, v in old_vectors if rid not in kept and v),
                            key=lambda x: x[1], default=None) if vector else None
                if match and match[1] <= SAME_POINT_DISTANCE:
                    habit["keep_id"] = match[0]
                    kept.add(match[0])
            await self.repository.replace_habits(user_id, habits)
            return len([h for h in habits if "keep_id" not in h])
        except Exception:  # noqa: BLE001
            log.warning("habit consolidation failed", exc_info=True)
            return 0

    async def backfill_embeddings(self, batch: int = 64) -> int:
        """Embed past user questions that have none yet (so earlier conversations can be searched too)."""
        done = 0
        while rows := await self.repository.unembedded_questions(batch):
            for row in rows:
                embedding = await self._embed(row["content"])
                if embedding is None:
                    return done
                await self.repository.set_message_embedding(row["id"], embedding)
                done += 1
        return done

    async def learn(self, user_id: int | None, question: str, answer: str = "", source_message_id: str | None = None,
                    note: str | None = None) -> int:
        """Background, after the turn or a feedback: keep the durable things the user said. Returns how many changed."""
        if user_id is None:
            return 0
        try:
            if not await self.repository.enabled(user_id):
                return 0
            said = question if not note else f"{note}\n(Câu hỏi trước đó: {question})"
            user_text = (f"LỜI NGƯỜI DÙNG:\n{said}\n\nTRỢ LÝ ĐÃ TRẢ LỜI (chỉ để hiểu ngữ cảnh, không trích):\n"
                         f"{answer[:1500]}")
            if note:
                user_text += "\n\nĐây là PHẢN HỒI người dùng gửi kèm đánh giá 'Cần xem lại' cho câu trả lời trên."
            proposals = await self.gateway.structured_completion(
                "rewrite", EXTRACT_SYSTEM, user_text, MemoryProposals, node_name="memory_extract")
            changed = 0
            for item in proposals.items:
                if is_sensitive(item.content) or is_sensitive(item.quote):
                    log.info("memory proposal dropped: sensitive data is never kept")
                    continue
                if not quote_in(item.quote, question, note or ""):
                    log.info("memory proposal dropped: quote not in the user's words")
                    continue
                embedding = await self._embed(item.content)
                if item.action == "forget":
                    near = (await self.repository.nearest(user_id, embedding, NOTE_KINDS, 5, FORGET_DISTANCE)
                            if embedding is not None else [])
                    changed += await self.repository.retire(user_id, [r["id"] for r in near])
                    continue
                kind = "correction" if note and item.kind == "fact" else item.kind
                same = (await self.repository.nearest(user_id, embedding, NOTE_KINDS, 3, SAME_POINT_DISTANCE)
                        if embedding is not None else [])
                if any(r.get("quote") and quote_in(item.quote, r["quote"]) for r in same):
                    continue  # already kept from these very words (a "nhớ giúp …" command in this turn)
                same = [r for r in same if r["kind"] == kind]
                await self.repository.add(user_id, kind, item.content, quote=item.quote[:300],
                                          source_message_id=source_message_id, embedding=embedding,
                                          replaces=[r["id"] for r in same])
                changed += 1
            return changed
        except Exception:  # noqa: BLE001
            log.warning("memory learning failed", exc_info=True)
            return 0

    async def add_case(self, message_id: str, question: str, wrong_answer: str, corrected_answer: str,
                       reason: str | None, reviewer_id: int | None) -> str | None:
        """An expert corrected an answer: every account's similar questions are guided by it from now on."""
        try:
            embedding = await self._embed(question)
            return await self.repository.add_case(message_id, question, wrong_answer, corrected_answer, reason,
                                                  reviewer_id, embedding)
        except Exception:  # noqa: BLE001
            log.warning("answer case not saved", exc_info=True)
            return None

    # "Trợ lý nhớ gì về tôi" (research §4.4): view, edit, delete, clear, turn off
    async def overview(self, user_id: int) -> dict:
        rows = await self.repository.active(user_id)
        items = [{**{k: r.get(k) for k in ("id", "kind", "content", "quote", "created_at", "updated_at")},
                  "topic": topic_of(r), "evidence": r.get("evidence") or {}} for r in rows]
        return {"enabled": await self.repository.enabled(user_id), "address": await self.address(user_id),
                "items": items}

    async def set_enabled(self, user_id: int, enabled: bool) -> dict:
        await self.repository.set_enabled(user_id, enabled)
        return await self.overview(user_id)

    async def edit(self, user_id: int, memory_id: str, content: str) -> bool:
        return await self.repository.edit(user_id, memory_id, content.strip(), await self._embed(content))

    async def delete(self, user_id: int, memory_id: str | None = None) -> int:
        return await self.repository.delete(user_id, memory_id)
