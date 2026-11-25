"""Per-account memory and learning from feedback (research 2026-11-17-user-memory-research, decided 17/11)."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.tax_qa.application.memory import MemoryService
from app.modules.tax_qa.application.service import ChatService, addressed
from app.modules.tax_qa.domain.memory import DEFAULT_ADDRESS, MemoryProposal, MemoryProposals
from tests.unit.test_chat_application import FakeUnitOfWork


class FakeRepo:
    """In-memory repository with a word-overlap distance; scoped by user like the SQL one."""

    def __init__(self):
        self.rows, self.settings, self.cases = [], {}, []

    @staticmethod
    def _distance(a, b):
        sa, sb = set(a.lower().split()), set(b.lower().split())
        return 1 - len(sa & sb) / max(1, len(sa | sb))

    async def enabled(self, user_id):
        return self.settings.get(user_id, True)

    async def set_enabled(self, user_id, enabled):
        self.settings[user_id] = enabled

    async def active(self, user_id, kinds=None):
        return [dict(r) for r in reversed(self.rows) if r["user_id"] == user_id and r["status"] == "active"
                and (kinds is None or r["kind"] in kinds)]

    async def nearest(self, user_id, embedding, kinds, limit, max_distance):
        found = [{**r, "distance": self._distance(r["content"], embedding)} for r in self.rows
                 if r["user_id"] == user_id and r["status"] == "active" and r["kind"] in kinds]
        return sorted([r for r in found if r["distance"] <= max_distance], key=lambda r: r["distance"])[:limit]

    async def add(self, user_id, kind, content, *, value=None, quote=None, source_message_id=None, embedding=None,
                  replaces=None):
        new_id = str(uuid4())
        for r in self.rows:
            if r["id"] in (replaces or []) and r["user_id"] == user_id:
                r["status"] = "superseded"
        self.rows.append({"id": new_id, "user_id": user_id, "kind": kind, "content": content, "value": value or {},
                          "quote": quote, "status": "active", "created_at": None, "updated_at": None})
        return new_id

    async def retire(self, user_id, ids):
        n = 0
        for r in self.rows:
            if r["id"] in ids and r["user_id"] == user_id:
                r["status"], n = "superseded", n + 1
        return n

    async def touch(self, user_id, ids):
        return None

    async def edit(self, user_id, memory_id, content, embedding):
        for r in self.rows:
            if r["id"] == memory_id and r["user_id"] == user_id:
                r["content"] = content
                return True
        return False

    async def delete(self, user_id, memory_id=None):
        before = len(self.rows)
        self.rows = [r for r in self.rows if not (r["user_id"] == user_id and memory_id in (None, r["id"]))]
        return before - len(self.rows)

    async def add_case(self, message_id, question, wrong_answer, corrected_answer, reason, created_by, embedding):
        self.cases.append({"id": message_id, "question": question, "corrected_answer": corrected_answer,
                           "reason": reason, "embedding": embedding})
        return message_id

    async def nearest_cases(self, embedding, limit, max_distance):
        return [c for c in self.cases if self._distance(c["question"], embedding) <= max_distance][:limit]


class Embedder:
    async def embed_query(self, text):
        return text  # FakeRepo compares texts directly


def service(proposals=()):
    gateway = SimpleNamespace(structured_completion=AsyncMock(return_value=MemoryProposals(items=list(proposals))))
    repo = FakeRepo()
    return MemoryService(repo, Embedder(), gateway), repo, gateway


async def test_address_is_learned_at_once_and_kept_for_later_turns():
    memory, repo, _ = service()
    first = await memory.turn_context(1, "tao hỏi mày, thuế GTGT quý 3 bao nhiêu?")
    assert first["address"] == {"user": "mày", "self": "tao"}
    later = await memory.turn_context(1, "Hạn nộp tờ khai quý 3 là ngày nào?")
    assert later["address"] == {"user": "mày", "self": "tao"}
    changed = await memory.turn_context(1, "thôi gọi tôi là chị nhé, hạn nộp là ngày nào?")
    assert changed["address"] == {"user": "chị", "self": "em"}
    assert len(await repo.active(1, ("address",))) == 1  # the older pair is superseded
    # another account never sees it
    assert (await memory.turn_context(2, "Hạn nộp tờ khai quý 3?"))["address"] == DEFAULT_ADDRESS


async def test_learning_keeps_only_the_users_own_words_and_updates_the_same_point():
    memory, repo, gateway = service([
        MemoryProposal(action="add", kind="preference", content="Người dùng muốn câu trả lời ngắn có bảng",
                       quote="trả lời ngắn gọn, có bảng"),
        MemoryProposal(action="add", kind="fact", content="Người dùng có 2 chi nhánh", quote="tôi có 5 chi nhánh"),
    ])
    assert await memory.learn(1, "Từ giờ trả lời ngắn gọn, có bảng nhé") == 1  # the fact's quote is not the user's
    assert [r["content"] for r in await repo.active(1)] == ["Người dùng muốn câu trả lời ngắn có bảng"]
    gateway.structured_completion.return_value = MemoryProposals(items=[
        MemoryProposal(action="add", kind="preference", content="Người dùng muốn câu trả lời ngắn có bảng tổng hợp",
                       quote="ngắn, có bảng tổng hợp")])
    await memory.learn(1, "Nhớ là trả lời ngắn, có bảng tổng hợp")
    assert [r["content"] for r in await repo.active(1)] == ["Người dùng muốn câu trả lời ngắn có bảng tổng hợp"]
    gateway.structured_completion.return_value = MemoryProposals(items=[
        MemoryProposal(action="forget", kind="preference", content="Người dùng muốn câu trả lời ngắn có bảng tổng hợp",
                       quote="quên chuyện trả lời ngắn")])
    await memory.learn(1, "Thôi quên chuyện trả lời ngắn đi")
    assert await repo.active(1) == []


async def test_notes_reach_the_turn_and_a_turned_off_memory_keeps_only_expert_cases():
    memory, repo, _ = service()
    await repo.add(1, "preference", "Người dùng muốn câu trả lời ngắn")
    await repo.add(1, "fact", "Người dùng bán thuốc lá tại cửa hàng")
    await repo.add_case("m1", "hóa đơn trả hàng xử lý thế nào", "sai", "Lập hóa đơn điều chỉnh giảm", "ND 70", 9, None)
    context = await memory.turn_context(1, "hóa đơn trả hàng xử lý thế nào")
    assert context["notes"][0] == "Người dùng muốn câu trả lời ngắn"
    assert context["cases"][0]["corrected_answer"] == "Lập hóa đơn điều chỉnh giảm"
    await memory.set_enabled(1, False)
    off = await memory.turn_context(1, "hóa đơn trả hàng xử lý thế nào")
    assert off["notes"] == [] and off["address"] == DEFAULT_ADDRESS and off["cases"]
    assert await memory.learn(1, "Nhớ là trả lời ngắn") == 0


async def test_memory_failures_never_fail_a_turn():
    memory, _, gateway = service()
    gateway.structured_completion.side_effect = RuntimeError("provider down")
    assert await memory.learn(1, "Nhớ là trả lời ngắn") == 0
    memory.repository.enabled = AsyncMock(side_effect=OSError("db down"))
    assert (await memory.turn_context(1, "tao hỏi mày"))["address"] == DEFAULT_ADDRESS


def test_addressed_rewrites_answer_clarification_and_caveats():
    out = addressed({"answer": "Anh/chị chọn sản phẩm.", "clarification": "anh/chị gửi thêm số liệu",
                     "caveats": ["Em chưa xét hàng khuyến mại.", 3]}, {"user": "mày", "self": "tao"})
    assert out == {"answer": "Mày chọn sản phẩm.", "clarification": "mày gửi thêm số liệu",
                   "caveats": ["Tao chưa xét hàng khuyến mại.", 3]}
    lead = addressed({"answer": "Hạn nộp là 20/10/2026.", "status": "answered"}, {"user": "bố", "self": "con"})
    assert lead["answer"] == "Con trả lời bố nhé.\n\nHạn nộp là 20/10/2026."
    assert addressed({"answer": "Lỗi", "status": "error"}, {"user": "bố", "self": "con"})["answer"] == "Lỗi"
    assert addressed({"answer": "Anh/chị"}, None) == {"answer": "Anh/chị"}


def chat_with_memory(memory):
    # assistant answers keep no reply_to link (live 17/11): the question is found by question_for
    message = SimpleNamespace(id="a1", session_id="s", role="assistant", content="Câu trả lời cũ",
                              reply_to_message_id=None, review_status="pending")
    question = SimpleNamespace(id="u1", session_id="s", role="user", content="Hóa đơn trả hàng xử lý thế nào?")
    chat = SimpleNamespace(id="s", user_id=1, title="t", status="active", company_context={})
    repo = SimpleNamespace(
        get_session=AsyncMock(return_value=chat),
        get_message=AsyncMock(side_effect=lambda mid, lock=False: {"a1": message, "u1": question}.get(mid)),
        set_feedback=AsyncMock(), flag_for_review=AsyncMock(return_value=True), set_session_status=AsyncMock(),
        citations_for=AsyncMock(return_value=[]), record_review_decision=AsyncMock(),
        add_expert_answer=AsyncMock(return_value="e1"), add_review=AsyncMock(), pending_count=AsyncMock(return_value=0),
        question_for=AsyncMock(return_value=question.content),
    )
    return ChatService(lambda: FakeUnitOfWork(repo), AsyncMock(), 4, memory=memory)


async def test_feedback_with_a_note_teaches_this_users_memory():
    memory = SimpleNamespace(learn=AsyncMock(return_value=1), add_case=AsyncMock())
    chat = chat_with_memory(memory)
    result = await chat.feedback("s", "a1", 1, False, "  Sai rồi, phải lập hóa đơn điều chỉnh giảm  ")
    assert result == {"message_id": "a1", "is_correct": False, "status": "pending_expert"}
    await asyncio.sleep(0)
    memory.learn.assert_awaited_once_with(1, "Hóa đơn trả hàng xử lý thế nào?", "Câu trả lời cũ", "a1",
                                          note="Sai rồi, phải lập hóa đơn điều chỉnh giảm")
    memory.learn.reset_mock()
    assert (await chat.feedback("s", "a1", 1, False, None))["is_correct"] is False  # nothing to learn
    assert (await chat.feedback("s", "a1", 1, True, "đúng rồi"))["is_correct"] is True
    await asyncio.sleep(0)
    memory.learn.assert_not_awaited()


@pytest.mark.parametrize(("reviewed", "approved", "case"), [
    ("Lập hóa đơn điều chỉnh giảm theo Nghị định 70", True, True),
    ("", True, False),  # approved unchanged: nothing to learn
])
async def test_only_an_expert_correction_becomes_a_case(reviewed, approved, case):
    memory = SimpleNamespace(learn=AsyncMock(), add_case=AsyncMock())
    chat = chat_with_memory(memory)
    await chat.expert_review("s", "a1", reviewed, 9, approved, reason="Sai nghị định", citations=[])
    await asyncio.sleep(0)
    if case:
        memory.add_case.assert_awaited_once_with("a1", "Hóa đơn trả hàng xử lý thế nào?", "Câu trả lời cũ",
                                                 reviewed, "Sai nghị định", 9)
    else:
        memory.add_case.assert_not_awaited()


def test_a_streamed_reply_is_stored_exactly_as_it_was_shown():
    """The reader already saw the streamed text; changing it afterwards made history differ from the screen."""
    shown = {"answer": "Chào em, anh giúp gì được?", "status": "answered",
             "citation_check": {"mode": "conversation", "streamed": True}}
    assert addressed(shown, {"user": "mày", "self": "tao"}) == shown
