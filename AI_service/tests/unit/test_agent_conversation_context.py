"""The agent answers a follow-up with the conversation it follows (feedback 12/11: "tính cho tôi số tiền phải trả"
after the user gave a 5-billion revenue was answered as if no revenue were known)."""

from app.modules.tax_qa.domain.query import agent_question
from tests.conftest import FakeLLMGateway
from tests.unit.test_agent_answer import (
    CHUNKS,
    INVOICE_Q,
    agent_state,
    research,
    run,
    st,
    turn,
    verdicts,
)

TNDN = "Quý 3 doanh nghiệp tôi phải tạm nộp bao nhiêu thuế TNDN?"
REVENUE = "Doanh thu năm của doanh nghiệp khoảng 5 tỷ"
FOLLOW_UP = "tính cho tôi số tiền phải trả đi?"
REPLY = "Em cần biết doanh thu năm 2025 để chọn thuế suất."
FACT = {"fact_id": "f1", "source_turn_id": "t2", "field": "revenue", "period": "năm", "assertion": "hypothetical",
        "quote": REVENUE, "superseded_by": None}
HISTORY = [{"role": "user", "content": TNDN, "message_id": "t1"},
           {"role": "assistant", "content": REPLY, "clarification": None},
           {"role": "user", "content": REVENUE, "message_id": "t2"},
           {"role": "assistant", "content": "Thuế suất 17%."}]


def follow_up(**resolution):
    return {"question": FOLLOW_UP, "history": HISTORY, "conversation_resolution": {
        "mode": "follow_up", "related_turn_ids": ["t1", "t2"], "active_facts": [FACT], **resolution}}


def test_without_a_resolved_conversation_the_question_is_unchanged():
    assert agent_question({"question": FOLLOW_UP}) == FOLLOW_UP
    assert agent_question({"question": FOLLOW_UP, "history": HISTORY}) == FOLLOW_UP


def test_a_follow_up_carries_the_related_user_requests_and_the_checked_facts():
    text = agent_question(follow_up())
    assert text.index(TNDN) < text.index(REVENUE) < text.index(FOLLOW_UP)
    assert text.rstrip().endswith(f"Lượt hiện tại: {FOLLOW_UP}")
    assert "revenue (năm)" in text and "giả định" in text  # field, period and the user's own hedge are kept


def test_assistant_text_is_never_carried():
    text = agent_question(follow_up())
    assert REPLY not in text and "17%" not in text


def test_a_new_topic_carries_nothing_from_unrelated_turns():
    assert agent_question(follow_up(mode="new_topic", related_turn_ids=[], active_facts=[])) == FOLLOW_UP


def test_a_reported_fact_is_not_called_an_assumption():
    text = agent_question(follow_up(active_facts=[{**FACT, "assertion": "reported"}]))
    assert "revenue (năm)" in text and "giả định" not in text


def test_text_already_in_the_question_is_not_repeated():
    # A clarification reply already carries its pending request (pending_question): nothing is listed twice.
    state = follow_up(related_turn_ids=["t2"])
    state["question"] = REVENUE
    assert agent_question(state) == REVENUE


async def test_research_and_check_see_the_conversation_and_its_amount_survives_the_code_check():
    statement = st("Doanh thu năm khoảng 5 tỷ thì được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))
    gateway = FakeLLMGateway({"answer": [turn(statements=[statement])], "verify": verdicts(True)})
    state = agent_state(**follow_up())
    out = await research(gateway, state=state)
    assert TNDN in gateway.calls[0]["user"] and REVENUE in gateway.calls[0]["user"]
    checked = await run("agent_check", gateway, {**state, **out, "agent_chunks": CHUNKS})
    assert TNDN in gateway.calls[1]["user"]
    # 5 tỷ is the user's own number: the amount check reads the same question and keeps the statement.
    assert [k["text"] for k in checked["agent_kept"]] == [statement["text"]]
