"""Memory v2 rules (research 2026-11-17-memory-v2-research): explicit commands handled in the turn, sensitive data never
kept, habits only with evidence from two conversations, past chats searched only when the user refers to them."""

import pytest

from app.modules.tax_qa.domain.memory import (
    HabitProposal,
    checked_habits,
    detect_command,
    is_sensitive,
    memory_block,
    memory_confirmation,
    refers_to_history,
    topic_of,
)


@pytest.mark.parametrize(("text", "expected"), [
    ("Nhớ giúp tôi là công ty có 2 chi nhánh ở Hà Nội nhé",
     {"action": "remember", "kind": "fact", "content": "Người dùng dặn: công ty có 2 chi nhánh ở Hà Nội nhé"}),
    ("Em nhớ là trả lời ngắn gọn cho anh", {"action": "remember", "kind": "preference",
                                             "content": "Người dùng dặn: trả lời ngắn gọn cho anh"}),
    ("Từ giờ trả lời ngắn thôi. Hạn nộp GTGT tháng 9?", {"action": "remember", "kind": "preference",
                                                       "content": "Người dùng dặn: từ nay trả lời ngắn thôi"}),
    ("Quên chuyện trả lời ngắn đi", {"action": "forget", "content": "trả lời ngắn"}),
    ("thôi, quên hết những gì đã nhớ về tôi đi", {"action": "forget_all"}),
])
def test_explicit_commands(text, expected):
    assert detect_command(text) == expected


@pytest.mark.parametrize("text", [
    "Tôi quên nộp tờ khai quý 3 thì bị phạt bao nhiêu?",
    "Tôi nhớ là thuế suất GTGT của sữa là 5% đúng không?",
    "Từ giờ đến cuối năm doanh thu bao nhiêu thì phải khai theo tháng?",
    "Hạn nộp tờ khai thuế GTGT tháng 9/2026?",
])
def test_questions_are_not_commands(text):
    assert detect_command(text) is None


def test_sensitive_data_is_recognised_but_amounts_are_not():
    assert is_sensitive("số tài khoản của tôi là 190006123456")
    assert is_sensitive("mật khẩu là abc")
    assert is_sensitive("CCCD 001203004567")
    assert not is_sensitive("doanh thu quý 3 là 5.569.771.050 đồng")
    assert not is_sensitive("công ty có 2 chi nhánh")


def test_confirmation_line():
    line = memory_confirmation([{"content": "Người dùng dặn: trả lời ngắn"}], ["chuyện bảng biểu"], True)
    assert line.startswith("Em đã ghi nhớ: trả lời ngắn.")
    assert "Em đã quên: chuyện bảng biểu." in line and "không lưu thông tin nhạy cảm" in line
    assert memory_confirmation([], [], False) == ""


def test_habits_need_real_evidence_from_two_conversations():
    questions = {"Q1": {"id": "a", "session_id": "s1"}, "Q2": {"id": "b", "session_id": "s1"},
                 "Q3": {"id": "c", "session_id": "s2"}}
    kept = checked_habits([
        HabitProposal(topic="Chủ đề hay hỏi", content="Thường hỏi hạn nộp tờ khai GTGT", evidence=["Q1", "Q3"]),
        HabitProposal(topic="Chủ đề hay hỏi", content="Hay hỏi về TNCN", evidence=["Q1", "Q2"]),  # one conversation
        HabitProposal(topic="Chủ đề hay hỏi", content="Hỏi về hóa đơn", evidence=["Q1", "Q9"]),  # invented id
    ], questions)
    assert kept == [{"topic": "Chủ đề hay hỏi", "content": "Thường hỏi hạn nộp tờ khai GTGT (2 lần, 2 cuộc trò chuyện)",
                     "evidence": {"question_ids": ["a", "c"], "count": 2, "sessions": 2}}]


@pytest.mark.parametrize(("text", "yes"), [
    ("Như lần trước tôi hỏi về hóa đơn trả hàng, giờ hàng đã đổi thì sao?", True),
    ("Hôm qua em bảo là hạn nộp 20/10, đúng không?", True),
    ("Hạn nộp tờ khai thuế GTGT tháng 9/2026?", False),
])
def test_history_reference(text, yes):
    assert refers_to_history(text) is yes


def test_topics_and_prompt_block_v2():
    assert topic_of({"kind": "preference"}) == "Cách muốn được trả lời"
    assert topic_of({"kind": "habit", "topic": "Chủ đề hay hỏi"}) == "Chủ đề hay hỏi"
    block = memory_block({"address": {"user": "anh", "self": "em"}, "habits": ["Thường hỏi GTGT (3 lần, 2 cuộc)"],
                          "recent": [{"date": "16/11", "title": "Thuế quý 3", "question": "tính thuế quý 3"}],
                          "history": [{"date": "15/11", "question": "Hóa đơn trả hàng?", "answer": "Lập điều chỉnh"}]})
    assert "THÓI QUEN" in block and "Thường hỏi GTGT" in block
    assert "16/11: Thuế quý 3 — hỏi: tính thuế quý 3" in block
    assert "Ngày 15/11, người dùng hỏi: Hóa đơn trả hàng?" in block and "Lập điều chỉnh" in block
