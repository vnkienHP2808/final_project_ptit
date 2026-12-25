"""Memory v2 service (research 2026-11-17-memory-v2-research): commands applied in the turn and confirmed, temporary
chats, habits learned from several conversations, recent conversations and past exchanges in the context."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.modules.tax_qa.application.memory import HABIT_EVERY, MemoryService
from app.modules.tax_qa.application.service import with_memory
from app.modules.tax_qa.domain.memory import DEFAULT_ADDRESS, HabitProposal, HabitProposals, MemoryProposals
from tests.unit.test_user_memory_service import Embedder, FakeRepo


class FakeRepoV2(FakeRepo):
    def __init__(self):
        super().__init__()
        self.questions, self.sessions, self.embedded, self.past = [], [], {}, []

    async def recent_user_questions(self, user_id, limit):
        return [q for q in self.questions if q["user_id"] == user_id][-limit:][::-1]

    async def count_user_questions(self, user_id):
        return len([q for q in self.questions if q["user_id"] == user_id])

    async def recent_sessions(self, user_id, exclude_session, limit):
        return [s for s in self.sessions if s["user_id"] == user_id and s["session_id"] != exclude_session][:limit]

    async def set_message_embedding(self, message_id, embedding):
        self.embedded[message_id] = embedding

    async def nearest_past_exchanges(self, user_id, embedding, exclude_session, limit, max_distance):
        return [p for p in self.past if p["user_id"] == user_id and p["session_id"] != exclude_session][:limit]

    async def replace_habits(self, user_id, habits):
        keep = {h["keep_id"] for h in habits if h.get("keep_id")}
        for r in self.rows:
            if r["user_id"] == user_id and r["kind"] == "habit" and r["status"] == "active" and r["id"] not in keep:
                r["status"] = "superseded"
        ids = []
        for h in habits:
            if h.get("keep_id"):
                row = next(r for r in self.rows if r["id"] == h["keep_id"])
                row["content"], row["evidence"] = h["content"], h["evidence"]
                ids.append(row["id"])
                continue
            ids.append(await self.add(user_id, "habit", h["content"]))
            self.rows[-1]["topic"], self.rows[-1]["evidence"] = h["topic"], h["evidence"]
        return ids


def service(proposals=None):
    gateway = SimpleNamespace(structured_completion=AsyncMock(return_value=proposals or MemoryProposals()))
    repo = FakeRepoV2()
    return MemoryService(repo, Embedder(), gateway), repo, gateway


NOW = datetime(2026, 11, 17, 9, tzinfo=UTC)


async def test_remember_and_forget_are_applied_in_the_turn():
    memory, repo, _ = service()
    ctx = await memory.turn_context(1, "Nhớ giúp tôi là công ty có 2 chi nhánh ở Hà Nội. Thuế môn bài chi nhánh?")
    assert [s["content"] for s in ctx["saved"]] == ["Người dùng dặn: công ty có 2 chi nhánh ở Hà Nội"]
    assert [r["content"] for r in await repo.active(1)] == ["Người dùng dặn: công ty có 2 chi nhánh ở Hà Nội"]
    ctx = await memory.turn_context(1, "Quên chuyện công ty có 2 chi nhánh ở Hà Nội đi")
    assert ctx["forgotten"] == ["công ty có 2 chi nhánh ở Hà Nội"] and await repo.active(1) == []
    ctx = await memory.turn_context(1, "Quên chuyện xuất khẩu đi")
    assert ctx["missing"] == ["xuất khẩu"]


async def test_sensitive_data_is_refused_and_forget_all_clears_everything():
    memory, repo, _ = service()
    ctx = await memory.turn_context(1, "Nhớ giúp tôi là số tài khoản 190006123456")
    assert ctx["refused"] is True and ctx["saved"] == [] and await repo.active(1) == []
    await memory.turn_context(1, "tao hỏi mày, nhớ là trả lời ngắn")
    assert len(await repo.active(1)) == 2
    ctx = await memory.turn_context(1, "thôi quên hết những gì đã nhớ về tao đi")
    assert ctx["forgotten"] and await repo.active(1) == [] and ctx["address"] == DEFAULT_ADDRESS


async def test_a_temporary_chat_neither_reads_nor_writes_memory():
    memory, repo, _ = service()
    await repo.add(1, "preference", "Người dùng muốn câu trả lời ngắn")
    ctx = await memory.turn_context(1, "Nhớ giúp tôi là công ty có kho ở Bắc Ninh", use_memory=False)
    assert ctx["notes"] == [] and ctx["saved"] == [] and "enabled" not in ctx
    assert len(await repo.active(1)) == 1


async def test_recent_conversations_and_referred_past_exchanges_reach_the_turn():
    memory, repo, _ = service()
    repo.sessions = [{"user_id": 1, "session_id": "s0", "title": "Thuế quý 3", "updated_at": NOW,
                      "question": "tính thuế quý 3"},
                     {"user_id": 1, "session_id": "cur", "title": "Đang hỏi", "updated_at": NOW, "question": "x"},
                     {"user_id": 2, "session_id": "other", "title": "Của người khác", "updated_at": NOW,
                      "question": "y"}]
    repo.past = [{"user_id": 1, "session_id": "s0", "title": "Hóa đơn", "question": "Khách trả hàng?",
                  "answer": "Lập hóa đơn điều chỉnh", "created_at": NOW, "distance": 0.2}]
    plain = await memory.turn_context(1, "Hạn nộp tờ khai GTGT tháng 9?", session_id="cur")
    assert [r["title"] for r in plain["recent"]] == ["Thuế quý 3"] and plain["history"] == []
    asked = await memory.turn_context(1, "Như lần trước tôi hỏi về hàng trả lại, giờ thì sao?", session_id="cur")
    assert asked["history"] == [{"session_id": "s0", "date": "17/11/2026", "title": "Hóa đơn",
                                 "question": "Khách trả hàng?", "answer": "Lập hóa đơn điều chỉnh"}]


async def test_habits_are_learned_every_few_questions_with_checked_evidence():
    memory, repo, gateway = service()
    repo.questions = [{"user_id": 1, "id": f"m{i}", "session_id": f"s{i % 3}", "content": f"Hạn nộp GTGT tháng {i}?",
                       "created_at": NOW} for i in range(HABIT_EVERY)]
    gateway.structured_completion.side_effect = [
        MemoryProposals(),  # learn: nothing said explicitly
        HabitProposals(items=[HabitProposal(topic="Chủ đề hay hỏi", content="Thường hỏi hạn nộp tờ khai GTGT",
                                            evidence=["Q1", "Q2", "Q3"]),
                              HabitProposal(topic="Chủ đề hay hỏi", content="Bịa ra", evidence=["Q1", "Q40"])]),
    ]
    changed = await memory.after_turn(1, "Hạn nộp GTGT tháng 4?", "…", "m4", [0.1])
    assert changed == 1 and repo.embedded == {"m4": [0.1]}
    habits = await repo.active(1, ("habit",))
    assert [h["content"] for h in habits] == ["Thường hỏi hạn nộp tờ khai GTGT (3 lần, 3 cuộc trò chuyện)"]
    assert (await memory.turn_context(1, "câu khác"))["habits"] == [habits[0]["content"]]
    overview = await memory.overview(1)
    assert overview["items"][0]["topic"] == "Chủ đề hay hỏi"


async def test_too_few_conversations_learn_no_habit():
    memory, repo, gateway = service()
    repo.questions = [{"user_id": 1, "id": f"m{i}", "session_id": "s1", "content": "GTGT?", "created_at": NOW}
                      for i in range(6)]
    assert await memory.consolidate(1) == 0
    gateway.structured_completion.assert_not_awaited()


def test_with_memory_confirms_and_reports_used_memories():
    context = {"address": {"user": "mày", "self": "tao"},
               "saved": [{"id": "x", "kind": "preference", "content": "Người dùng dặn: trả lời ngắn"}],
               "forgotten": [], "missing": ["xuất khẩu"], "refused": False, "notes": ["Người dùng muốn bảng"],
               "habits": ["Thường hỏi GTGT (3 lần, 2 cuộc trò chuyện)"], "cases": [{}], "recent": [{}, {}],
               "history": [{"session_id": "s0", "title": "Hóa đơn", "date": "15/11/2026", "question": "q"}]}
    out = with_memory({"answer": "Hạn nộp là 20/10/2026."}, context)
    assert out["answer"].startswith("Tao đã ghi nhớ: trả lời ngắn. Tao chưa ghi nhớ điều gì về \"xuất khẩu\".")
    assert out["memory"]["saved"][0]["content"] == "Người dùng dặn: trả lời ngắn"
    assert out["memory"]["used"] == {"notes": ["Người dùng muốn bảng"],
                                     "habits": ["Thường hỏi GTGT (3 lần, 2 cuộc trò chuyện)"], "cases": 1,
                                     "recent": 2, "history": [{"session_id": "s0", "title": "Hóa đơn",
                                                               "date": "15/11/2026"}]}
    assert with_memory({"answer": "a"}, None) == {"answer": "a"}


def test_a_revenue_answer_says_it_used_no_memory():
    # code writes it from the invoices (spec 2026-12-07); on 07/12 the page showed "Dùng ký ức: 2 thói quen" under it
    context = {"address": None, "notes": ["n"], "habits": ["h"], "recent": [1], "cases": [{"id": 1}], "history": [],
               "saved": [{"id": 1, "kind": "note", "content": "c"}]}
    out = with_memory({"answer": "Doanh thu…", "intent": "business_data"}, context)
    assert out["memory"]["used"] == {"notes": [], "habits": [], "cases": 0, "recent": 0, "history": []}
    assert out["memory"]["saved"] == context["saved"]


class VectorEmbedder:
    """Bag-of-words vectors, so the service's own cosine distance can compare two wordings."""

    vocab: dict[str, int] = {}

    async def embed_query(self, text):
        v = [0.0] * 64
        for w in text.lower().split():
            v[self.vocab.setdefault(w, len(self.vocab) % 64)] += 1
        return v


async def test_a_restated_habit_keeps_its_row_and_is_not_newly_learned():
    memory, repo, gateway = service()
    repo.questions = [{"user_id": 1, "id": f"m{i}", "session_id": f"s{i % 2}", "content": "GTGT?", "created_at": NOW}
                      for i in range(6)]
    first = HabitProposals(items=[HabitProposal(topic="Chủ đề hay hỏi", content="Thường hỏi hạn nộp tờ khai GTGT",
                                                evidence=["Q1", "Q2"])])
    again = HabitProposals(items=[HabitProposal(topic="Chủ đề hay hỏi", content="Thường hỏi hạn nộp tờ khai GTGT",
                                                evidence=["Q1", "Q2", "Q3"])])
    gateway.structured_completion.side_effect = [first, again]
    memory.embedder = VectorEmbedder()
    assert await memory.consolidate(1) == 1
    old_id = (await repo.active(1, ("habit",)))[0]["id"]
    assert await memory.consolidate(1) == 0  # nothing new learned
    habits = await repo.active(1, ("habit",))
    assert [h["id"] for h in habits] == [old_id] and habits[0]["content"].endswith("(3 lần, 2 cuộc trò chuyện)")


async def test_background_learning_does_not_repeat_a_command_of_the_same_turn():
    memory, repo, gateway = service()
    q = "Nhớ giúp tôi là công ty có 2 chi nhánh ở Hà Nội và Bắc Ninh"
    await memory.turn_context(1, q)
    gateway.structured_completion.return_value = MemoryProposals(items=[
        __import__("app.modules.tax_qa.domain.memory", fromlist=["MemoryProposal"]).MemoryProposal(
            action="add", kind="fact", content="Công ty có 2 chi nhánh ở Hà Nội và Bắc Ninh",
            quote="công ty có 2 chi nhánh ở Hà Nội và Bắc Ninh")])
    memory.embedder = VectorEmbedder()
    repo.rows[0]["content"] = "công ty có 2 chi nhánh ở hà nội và bắc ninh"  # same point as the proposal
    assert await memory.learn(1, q) == 0
    assert len(await repo.active(1)) == 1


async def test_a_habit_restating_a_stated_preference_is_dropped_and_past_questions_are_unique():
    memory, repo, gateway = service()
    memory.embedder = VectorEmbedder()
    await repo.add(1, "preference", "Người dùng muốn câu trả lời ngắn gọn")
    repo.questions = [{"user_id": 1, "id": f"m{i}", "session_id": f"s{i % 2}", "content": "q", "created_at": NOW}
                      for i in range(6)]
    gateway.structured_completion.return_value = HabitProposals(items=[
        HabitProposal(topic="Cách muốn được trả lời", content="Người dùng muốn câu trả lời ngắn gọn",
                      evidence=["Q1", "Q2"]),
        HabitProposal(topic="Chủ đề hay hỏi", content="Thường hỏi hạn nộp tờ khai GTGT", evidence=["Q1", "Q2"])])
    assert await memory.consolidate(1) == 1
    assert [h["content"] for h in await repo.active(1, ("habit",))] == [
        "Thường hỏi hạn nộp tờ khai GTGT (2 lần, 2 cuộc trò chuyện)"]
    repo.past = [{"user_id": 1, "session_id": s, "title": "t", "question": "Hạn nộp GTGT tháng 9?", "answer": "a",
                  "created_at": NOW, "distance": 0.1} for s in ("p1", "p2")]
    ctx = await memory.turn_context(1, "Như lần trước tôi hỏi, hạn nộp GTGT tháng 9?", session_id="cur")
    assert [h["session_id"] for h in ctx["history"]] == ["p1"]


def test_save_exchange_marks_a_temporary_question():
    from app.infrastructure.persistence import chat_repository

    added = []
    session = SimpleNamespace(add=added.append)
    import asyncio as _asyncio

    async def run():
        try:
            await chat_repository.save_exchange(session, "s", "q", {"answer": "a", "_user_message_id": "u1",
                                                                     "_memory_excluded": True})
        except Exception:  # noqa: BLE001 - only the user message matters here
            pass

    _asyncio.run(run())
    assert added[0].role == "user" and added[0].conversation_state == {"memory_excluded": True}

