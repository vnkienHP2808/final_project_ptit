"""A request stays owed until a turn answers it: re-sending or adding facts after a failed turn continues it."""

from datetime import date

import pytest
from pydantic import ValidationError

from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.domain.conversation_memory import (
    FAILED_REPLY,
    completed_memory,
    conversation_view,
    prompt_memory,
    resolve_conversation,
    with_failed_replies_marked,
)
from app.modules.tax_qa.domain.task_context import (
    OWED_REQUEST_MAX_AGE,
    TASK_CONTEXT_INSTRUCTIONS,
    TASK_CONTEXT_VERSION,
    open_requests,
    owed_request_turn_ids,
    task_for_turn,
)
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.request_units import bound_unit_schema, unit_sources
from tests.unit.test_conversation_memory import plan

ASK = "Doanh thu năm 2025 là 2,5 tỷ đồng. Ước tính công ty phải nộp bao nhiêu tiền thuế TNDN cho năm 2026?"
FACT = "Thu nhập tính thuế TNDN năm 2026 của công ty đã xác định là 500 triệu đồng."


def state(question, history, turn_id="current"):
    # As the service does: the latest saved conversation state is the memory for the next turn.
    memory = next((m["conversation_state"] for m in reversed(history) if m.get("conversation_state")), {})
    return {"current_turn_id": turn_id, "question": question, "history": history, "conversation_memory": memory,
            "on_date": date(2026, 10, 28), "tax_type": "CIT", "source_type": "legal"}


def turn(history, turn_id, question, status, *, field=None, decision=None, saved=True, unit_turns=None):
    s = state(question, history, turn_id)
    if decision:
        s["conversation_resolution"] = resolve_conversation(s, decision)
    s["request_units"] = [{"unit_id": f"U{i}", "source_turn_id": t} for i, t in enumerate(unit_turns or [], 1)]
    result = {"status": status, "clarification": clarification_for(field) if field else None}
    memory = completed_memory(s, result) if saved else {}
    return history + [{"message_id": turn_id, "role": "user", "content": question},
                      {"message_id": "a" + turn_id, "role": "assistant", "content": result["clarification"] or "x",
                       "clarification": result["clarification"], "conversation_state": memory}]


def asked_then(status, *, saved=True):
    """u1 asks and is asked for its taxable income; u2 supplies it and ends with `status`."""
    history = turn([], "u1", ASK, "needs_clarification", field="taxable_income")
    return turn(history, "u2", FACT, status, decision=plan(mode="clarification", related_turn_ids=["u1"]),
                saved=saved)


def payload(s, source_turn, mode, related):
    source = next(x["source_id"] for x in unit_sources(s) if x["source_turn_id"] == source_turn)
    return {"query": "Ước tính thuế TNDN năm 2026 với thu nhập tính thuế 500 triệu đồng", "keywords": [],
            "search_queries": [], "requested_outputs": [],
            "conversation": plan(mode=mode, related_turn_ids=related),
            "units": [{"source_id": source, "query": "Ước tính thuế TNDN năm 2026",
                       "fallback_query": "Thuế suất thuế TNDN", "tax_type": "CIT", "keywords": []}]}


@pytest.mark.parametrize("status", ["insufficient_evidence", "error"])
@pytest.mark.parametrize("mode", ["clarification", "follow_up"])
@pytest.mark.parametrize("saved", [True, False])
def test_resending_a_fact_after_a_failed_turn_continues_the_original_request(status, mode, saved):
    # saved=False is an error that returned before conversation memory was written.
    s = state(FACT, asked_then(status, saved=saved))
    accepted = bound_unit_schema(s).model_validate(payload(s, "u1", mode, ["u1", "u2"]))
    assert unit_sources(s)[accepted.units[0].source_id - 1]["source_turn_id"] == "u1"
    if mode == "clarification":
        assert "u1" in resolve_conversation(s, plan(mode=mode, related_turn_ids=["u1", "u2"]))[
            "task"]["pending_request_turn_ids"]


def test_live_r7_shape_old_saved_failed_turn_without_pending_ids_still_continues():
    # Sessions saved before this rule: the failed turn's task kept no pending IDs; the asking turn still does.
    history = asked_then("insufficient_evidence")
    history[-1]["conversation_state"]["requests"][-1]["task"]["pending_request_turn_ids"] = []
    s = state(FACT, history)
    assert owed_request_turn_ids(conversation_view(s)["requests"], {"u1", "u2"}) == ["u1"]
    bound_unit_schema(s).model_validate(payload(s, "u1", "clarification", ["u1", "u2"]))


def test_a_failed_new_request_can_be_retried_by_reference():
    history = turn([], "u1", ASK, "insufficient_evidence")
    s = state("Anh thử lại câu vừa rồi giúp em.", history)
    bound_unit_schema(s).model_validate(payload(s, "u1", "follow_up", ["u1"]))


def test_an_answered_request_is_closed_and_a_follow_up_must_state_its_own_work():
    s = state("Thế còn năm 2027 thì sao?", asked_then("answered"))
    assert owed_request_turn_ids(conversation_view(s)["requests"], {"u1", "u2"}) == []
    with pytest.raises(ValidationError, match="not been answered yet"):
        bound_unit_schema(s).model_validate(payload(s, "u1", "follow_up", ["u1", "u2"]))


def test_an_owed_request_is_not_reusable_by_a_new_topic_or_an_unrelated_turn():
    s = state("Thuế GTGT của gạo là bao nhiêu?", asked_then("insufficient_evidence"))
    with pytest.raises(ValidationError, match="not been answered yet"):
        bound_unit_schema(s).model_validate(payload(s, "u1", "new_topic", []))
    other = turn(turn([], "u0", "Hóa đơn điện tử là gì?", "answered"), "u1", ASK, "insufficient_evidence")
    s = state(FACT, other)
    with pytest.raises(ValidationError, match="not been answered yet"):
        bound_unit_schema(s).model_validate(payload(s, "u1", "follow_up", ["u0"]))


def test_a_later_answer_on_the_same_task_closes_a_request_a_failed_turn_left_open():
    history = turn(asked_then("insufficient_evidence"), "u3", FACT, "answered",
                   decision=plan(mode="clarification", related_turn_ids=["u1", "u2"]))
    s = state("Cảm ơn, thế còn năm 2027?", history)
    assert owed_request_turn_ids(conversation_view(s)["requests"], {"u1", "u2", "u3"}) == []


@pytest.mark.parametrize("status,owed", [("answered", False), ("out_of_scope", False),
    ("insufficient_evidence", True), ("error", True), ("needs_clarification", True)])
def test_task_frame_keeps_the_request_pending_until_it_is_answered(status, owed):
    frame = task_for_turn("u2", [], {"mode": "clarification", "task": {"root_turn_ids": ["u1"],
                                     "pending_request_turn_ids": ["u1"]}}, {"status": status})
    assert frame["pending_request_turn_ids"] == (["u1"] if owed else [])
    assert frame["pending_field"] is None


def test_an_open_request_expires_after_the_conversation_moves_on():
    history = asked_then("insufficient_evidence")
    for i in range(3, 3 + OWED_REQUEST_MAX_AGE):
        history = turn(history, f"u{i}", f"Câu hỏi khác số {i}?", "answered")
    s = state(FACT, history)
    assert open_requests(conversation_view(s)["requests"]) == []
    with pytest.raises(ValidationError, match="not been answered yet"):
        bound_unit_schema(s).model_validate(payload(s, "u1", "follow_up", ["u1", "u2"]))


def test_the_model_sees_open_requests_as_an_explicit_list():
    s = state(FACT, asked_then("insufficient_evidence"))
    entries = prompt_memory(s)["open_requests"]
    assert [(e["turn_id"], e["last_status"], e["question"]) for e in entries] == [
        ("u1", "insufficient_evidence", ASK)]
    waiting = prompt_memory(state(FACT, turn([], "u1", ASK, "needs_clarification", field="taxable_income")))
    assert waiting["open_requests"][0]["waiting_for"] == "taxable_income"
    assert prompt_memory(state("Cảm ơn", asked_then("answered")))["open_requests"] == []
    assert "open_requests" in TASK_CONTEXT_INSTRUCTIONS and TASK_CONTEXT_VERSION == "v3"


@pytest.mark.parametrize("status,hidden", [("insufficient_evidence", True), ("error", True),
    ("answered", False), ("out_of_scope", False)])
def test_a_failed_reply_is_hidden_from_models_but_its_user_turn_stays(status, hidden):
    history = asked_then(status)
    marked = with_failed_replies_marked(history)
    assert [m["content"] for m in marked if m["role"] == "user"] == [ASK, FACT]
    assert marked[1] == history[1]  # a clarification question is what the user must answer: never hidden
    assert (marked[-1]["content"] == FAILED_REPLY.format(status=status)) is hidden


@pytest.mark.parametrize("failure", ["jev", "deadline"])
async def test_a_failed_run_still_checkpoints_memory_so_the_request_stays_open(failure):
    from dataclasses import replace

    from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps

    history = turn([], "u1", ASK, "needs_clarification", field="taxable_income")
    dependencies = deps(base_gateway(), FakeRetrieval([]))
    dependencies = replace(dependencies, settings=dependencies.settings.model_copy(update={
        "tax_qa_conversation_memory_enabled": True, "chat_deadline_seconds": 0.0001}))
    request = {"session_id": "s", "current_turn_id": "u2", "question": FACT, "history": history,
               "conversation_memory": history[-1]["conversation_state"]}
    result = await (run_tax_qa(request, dependencies, use_jev=True) if failure == "jev"
                    else run_tax_qa(request, replace(dependencies, gateway=_slow_gateway())))
    assert result["status"] == "error"
    assert result["error_code"] == {"jev": "jev_unavailable", "deadline": "deadline_exceeded"}[failure]
    saved = result["_conversation_state"]
    assert saved["requests"][-1]["turn_id"] == "u2" and saved["requests"][-1]["status"] == "error"
    after = history + [{"message_id": "u2", "role": "user", "content": FACT},
                       {"message_id": "au2", "role": "assistant", "content": result["answer"],
                        "conversation_state": saved}]
    assert [e["turn_id"] for e in open_requests(conversation_view(state("Gửi lại", after))["requests"])] == [
        "u1", "u2"]


def _slow_gateway():
    import asyncio

    from tests.unit.test_tax_qa_graph import base_gateway

    gateway = base_gateway()
    original = gateway.structured_completion

    async def slow(*args, **kwargs):
        await asyncio.sleep(1)
        return await original(*args, **kwargs)

    gateway.structured_completion = slow
    return gateway


@pytest.mark.parametrize("legacy", [False, True])
def test_live_r9_shape_repeated_resends_then_the_slot_reply_resumes_the_turn_that_states_the_request(legacy):
    # r1 fails (deadline), r2 re-sends and fails, r3 re-sends and is asked for its taxable income; the user
    # then answers. unit_sources keeps only r1's copy of the identical question, so r1 is the request.
    history = turn([], "r1", ASK, "error")
    history = turn(history, "r2", ASK, "error", decision=plan(related_turn_ids=["r1"]), unit_turns=["r1"])
    history = turn(history, "r3", ASK, "needs_clarification", field="taxable_income",
                   decision=plan(related_turn_ids=["r2"]), unit_turns=["r1"])
    assert history[-1]["conversation_state"]["requests"][-1]["task"]["pending_request_turn_ids"] == ["r1"]
    if legacy:  # saved before the fix: the re-send waited on itself, not on the turn that states the request
        history[-1]["conversation_state"]["requests"][-1]["task"]["pending_request_turn_ids"] = ["r3"]
    s = state(FACT, history)
    assert [x["source_turn_id"] for x in unit_sources(s)] == ["current", "r1"]
    bound_unit_schema(s).model_validate(payload(s, "r1", "clarification", ["r3"]))
    with pytest.raises(ValidationError, match="original pending task"):
        bound_unit_schema(s).model_validate(payload(s, "current", "clarification", ["r3"]))


def test_a_follow_up_with_its_own_new_work_waits_on_itself():
    frame = task_for_turn("u3", [], {"mode": "follow_up", "task": {"root_turn_ids": ["u1"]}},
                          {"status": "error"}, ["u3"])
    assert frame["pending_request_turn_ids"] == ["u3"]
    assert task_for_turn("u3", [], {"mode": "follow_up"}, {"status": "error"})["pending_request_turn_ids"] == ["u3"]


def test_re_sending_a_failed_follow_up_keeps_the_facts_of_the_request_it_followed():
    # Live 28/10 (R3): T1 answered with "not a subsidiary"; T2 "if 2026 revenue is ..." followed it and failed;
    # T3 changed topic; T2 re-sent named only T2 and its parent's facts were rejected.
    from tests.unit.test_conversation_memory import fact

    parent = "Công ty không phải là công ty con"
    t1 = turn([], "t1", parent + ". Thuế TNDN năm 2026 là bao nhiêu?", "answered",
              decision=plan(mode="new_topic", related_turn_ids=[], facts=[fact("t1", parent, "",
                                                                              field="related_party")]))
    follow = "Nếu doanh thu năm 2026 là 2,8 tỷ đồng thì thuế năm 2027 là bao nhiêu?"
    t2 = turn(t1, "t2", follow, "error", decision=plan(related_turn_ids=["t1"]), unit_turns=["t2"])
    other = "Hóa đơn điện tử lập khi nào?"
    t3 = turn(t2, "t3", other, "answered", decision=plan(mode="new_topic", related_turn_ids=[],
              facts=[fact("t3", "Hóa đơn điện tử", "", field="other")]), unit_turns=["t3"])
    s = state(follow, t3)
    view = conversation_view(s)
    parent_fact = next(f["fact_id"] for f in view["facts"] if f["source_turn_id"] == "t1")
    other_fact = next(f["fact_id"] for f in view["facts"] if f["source_turn_id"] == "t3")
    resolved = resolve_conversation(s, plan(related_turn_ids=["t2"], fact_ids=[parent_fact]))
    assert [f["quote"] for f in resolved["active_facts"]] == [parent]
    with pytest.raises(ValueError, match="current or explicitly related task"):
        resolve_conversation(s, plan(related_turn_ids=["t2"], fact_ids=[other_fact]))
    with pytest.raises(ValueError, match="current or explicitly related task"):
        resolve_conversation(s, plan(mode="new_topic", related_turn_ids=[], fact_ids=[parent_fact]))


def test_a_new_fact_with_an_unproven_period_is_skipped_and_a_correction_still_fails_loudly():
    # Live 28/10 a side fact ("toàn bộ từ hoạt động bán lẻ siêu thị" filed with period "năm 2026") failed the
    # whole rewrite three times. A new fact is skipped instead; a correction must still name its period exactly.
    from tests.unit.test_conversation_memory import fact

    s = state(FACT, asked_then("needs_clarification"))
    decision = resolve_conversation(s, plan(mode="new_topic", related_turn_ids=[], facts=[
        fact("current", "500 triệu đồng", "năm 2025", field="taxable_income"),
        fact("current", "Thu nhập tính thuế TNDN năm 2026", "năm 2026", field="taxable_income")]))
    assert [f["quote"] for f in decision["active_facts"]] == ["Thu nhập tính thuế TNDN năm 2026"]
    # 2025 is said nowhere in the sentence (2026, said before the figure, would be its year since 22/11)
    assert decision["ignored_facts"] == [{"field": "taxable_income", "period": "năm 2025",
                                          "quote": "500 triệu đồng", "reason": "period not within quote"}]
    with pytest.raises(ValueError, match=r"widen the quote.*field=taxable_income, period='năm 2025', "
                                         r"quote='500 triệu đồng'"):
        resolve_conversation(s, plan(mode="correction", related_turn_ids=["u1"], facts=[
            fact("current", "500 triệu đồng", "năm 2025", field="taxable_income", replaces_fact_ids=["F1"])]))


@pytest.mark.parametrize("mode", ["correction", "follow_up", "clarification"])
def test_a_first_turn_marked_as_continuing_an_earlier_turn_is_a_new_topic(mode):
    # Live 22/11 act_08: "Hồ sơ thuế đang ghi sai: … Sửa loại hình giúp." opened a session and the rewrite called it a
    # correction; with no earlier request to name, every repair failed and the turn ended in error.
    s = state(ASK, [])
    result = bound_unit_schema(s).model_validate(payload(s, "current", mode, []))
    assert result.conversation.mode == "new_topic"
    assert result.conversation.related_turn_ids == []


def test_a_later_turn_marked_as_continuing_must_still_name_its_source():
    s = state(FACT, asked_then("answered"))
    with pytest.raises(ValidationError, match="must identify its source turns"):
        bound_unit_schema(s).model_validate(payload(s, "current", "correction", []))
