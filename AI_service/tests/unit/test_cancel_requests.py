"""An explicit cancel closes an open request (Rasa's pattern_cancel_flow); nothing else is read as one."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.conversation_memory import (
    completed_memory,
    conversation_view,
    resolve_conversation,
    says_cancel,
)
from app.modules.tax_qa.domain.task_context import open_requests
from app.modules.tax_qa.workflows.conversation import cancellable_schema
from app.modules.tax_qa.workflows.conversation import make_nodes as conversation_nodes
from app.modules.tax_qa.workflows.nodes.understanding import make_nodes as understanding_nodes
from app.modules.tax_qa.workflows.request_units import bound_unit_schema, unit_sources
from app.modules.tax_qa.workflows.schemas import ConversationResult
from tests.unit.test_conversation_memory import plan
from tests.unit.test_owed_requests import ASK, FACT, asked_then, payload, state
from tests.unit.test_tax_qa_graph import deps

CANCEL = "Thôi bỏ qua câu đó, anh không cần tính nữa."


def cancel_plan(**updates):
    return plan(**{"mode": "cancel", "related_turn_ids": ["u1"], "cancelled_turn_ids": ["u1"],
                   "cancel_quote": "Thôi bỏ qua câu đó", **updates})


def after(s, result, decision):
    """History after the current turn was saved with `decision`."""
    s = {**s, "conversation_resolution": decision}
    memory = completed_memory(s, result)
    return s["history"] + [{"message_id": s["current_turn_id"], "role": "user", "content": s["question"]},
                           {"message_id": "a-cancel", "role": "assistant", "content": result["answer"],
                            "conversation_state": memory}]


def gateway_returning(data):
    return SimpleNamespace(structured_completion=AsyncMock(
        side_effect=lambda task, system, user, schema, **kw: schema.model_validate(data)))


def test_a_cancel_only_turn_closes_the_open_request():
    s = state(CANCEL, asked_then("insufficient_evidence"))
    assert [e["turn_id"] for e in open_requests(conversation_view(s)["requests"])] == ["u1"]
    decision = resolve_conversation(s, cancel_plan())
    assert decision["cancelled_turn_ids"] == ["u1"] and decision["memory_chunk_ids"] == []
    history = after(s, {"status": "answered", "answer": "ok"}, decision)
    s2 = state(FACT, history, "next")
    assert open_requests(conversation_view(s2)["requests"]) == []
    with pytest.raises(ValidationError, match="not been answered yet"):  # it cannot be continued any more
        bound_unit_schema(s2).model_validate(payload(s2, "u1", "follow_up", ["u1", "u2"]))


def test_a_cancel_with_new_work_closes_the_old_request_and_keeps_the_new_one():
    question = "Thôi bỏ qua câu đó. Hóa đơn điện tử lập khi nào?"
    s = state(question, asked_then("insufficient_evidence"))
    decision = resolve_conversation(s, plan(mode="new_topic", related_turn_ids=[], cancelled_turn_ids=["u1"],
                                            cancel_quote="Thôi bỏ qua câu đó"))
    assert decision["cancelled_turn_ids"] == ["u1"]
    data = payload(s, "current", "new_topic", [])
    data["conversation"].update(cancelled_turn_ids=["u1"], cancel_quote="Thôi bỏ qua câu đó")
    bound_unit_schema(s).model_validate(data)


@pytest.mark.parametrize("updates,match", [
    ({"cancel_quote": "anh muốn huỷ"}, "verbatim"),
    ({"cancel_quote": ""}, "verbatim"),
    ({"cancelled_turn_ids": []}, "must name the open request"),
    ({"cancelled_turn_ids": ["u2"], "related_turn_ids": ["u2"]}, "Only an open request"),
    ({"related_turn_ids": ["u1", "u2"]}, "relates only to the requests it cancels"),
])
def test_a_cancel_needs_its_own_words_and_an_open_request(updates, match):
    s = state(CANCEL, asked_then("insufficient_evidence"))
    with pytest.raises(ValueError, match=match):
        resolve_conversation(s, cancel_plan(**updates))


def test_an_answered_request_cannot_be_cancelled_and_a_cancel_cannot_also_continue_it():
    with pytest.raises(ValueError, match="Only an open request"):
        resolve_conversation(state(CANCEL, asked_then("answered")), cancel_plan())
    s = state(CANCEL, asked_then("insufficient_evidence"))
    with pytest.raises(ValueError, match="cannot also be continued"):
        resolve_conversation(s, plan(related_turn_ids=["u1"], cancelled_turn_ids=["u1"],
                                     cancel_quote="Thôi bỏ qua câu đó"))
    with pytest.raises(ValueError, match="without cancelled_turn_ids"):
        resolve_conversation(s, plan(cancel_quote="Thôi bỏ qua câu đó"))


async def test_the_rewrite_node_confirms_a_cancel_and_stops_before_retrieval():
    s = state(CANCEL, asked_then("insufficient_evidence"))
    data = payload(s, "current", "cancel", ["u1"])
    data["conversation"].update(cancelled_turn_ids=["u1"], cancel_quote="Thôi bỏ qua câu đó")
    dependencies = deps(gateway_returning(data), None)
    dependencies.prompts = PromptVersions(rewrite="v17")
    update = await understanding_nodes(dependencies, None)["rewrite_query"](s)
    reply = update["response"]
    assert reply["status"] == "answered" and reply["citation_check"]["cancelled_turn_ids"] == ["u1"]
    assert reply["answer"].startswith("Em đã dừng yêu cầu: \"" + ASK[:40])
    assert update["conversation_resolution"]["cancelled_turn_ids"] == ["u1"]
    assert [x["source_turn_id"] for x in unit_sources(s)][0] == "current"


async def test_the_conversation_node_can_cancel_when_a_request_is_open():
    s = state(CANCEL, asked_then("insufficient_evidence"))
    gateway = gateway_returning({"route": "reply", "answer": "Dạ vâng.", "tax_type": None,
                                 "cancelled_turn_ids": ["u1"], "cancel_quote": "anh không cần tính nữa"})
    update = await conversation_nodes(deps(gateway, None), None)["generate_conversation"](s)
    assert update["conversation_resolution"] == {"mode": "cancel", "related_turn_ids": ["u1"],
                                                 "cancelled_turn_ids": ["u1"]}
    assert update["response"]["answer"].startswith("Em đã dừng yêu cầu:")
    system, user = gateway.structured_completion.call_args.args[1:3]
    assert "OPEN_REQUESTS" in system and '"turn_id": "u1"' in user
    history = after(s, update["response"], update["conversation_resolution"])
    assert open_requests(conversation_view(state("Chào em", history, "n"))["requests"]) == []


@pytest.mark.parametrize("question", ["tôi ngu ko", "Cảm ơn em nhé.", "làm yêu cầu 2", "ngu"])
async def test_words_that_give_nothing_up_do_not_close_a_request(question):
    # Trace 25/12: "tôi ngu ko" came back as a cancel of two open requests, next to an ordinary reply.
    s = state(question, asked_then("insufficient_evidence"))
    gateway = gateway_returning({"route": "reply", "answer": "Dạ, em nghe ạ.", "tax_type": None,
                                 "cancelled_turn_ids": ["u1"], "cancel_quote": question})
    update = await conversation_nodes(deps(gateway, None), None)["generate_conversation"](s)
    assert "conversation_resolution" not in update and update["response"]["answer"] == "Dạ, em nghe ạ."


@pytest.mark.parametrize("quote", ["thôi bỏ qua", "Không cần nữa", "ko cần nữa đâu", "huỷ câu đó", "hủy đi", "Dừng lại",
                                   "khỏi tính nữa", "thoi khong can nua"])
def test_the_usual_ways_to_cancel_are_recognised(quote):
    assert says_cancel(quote)


async def test_thanks_is_not_a_cancel_and_plain_dialogue_keeps_its_plain_schema():
    s = state("Cảm ơn em nhé.", asked_then("insufficient_evidence"))
    gateway = gateway_returning({"route": "reply", "answer": "Dạ không có gì.", "tax_type": None,
                                 "cancelled_turn_ids": [], "cancel_quote": ""})
    update = await conversation_nodes(deps(gateway, None), None)["generate_conversation"](s)
    assert "conversation_resolution" not in update and update["response"]["answer"] == "Dạ không có gì."
    history = after(s, update["response"], {})
    assert [e["turn_id"] for e in open_requests(conversation_view(state("x", history, "n"))["requests"])] == ["u1"]

    with pytest.raises(ValidationError, match="verbatim"):  # an unquoted cancel is rejected, never applied
        cancellable_schema(s).model_validate({"route": "reply", "answer": "Dạ.", "tax_type": None,
                                              "cancelled_turn_ids": ["u1"], "cancel_quote": "anh muốn huỷ"})
    with pytest.raises(ValidationError, match="business question is not a cancel"):
        cancellable_schema(s).model_validate({"route": "tax_question", "answer": "", "tax_type": "CIT",
                                              "cancelled_turn_ids": ["u1"], "cancel_quote": "Cảm ơn em"})

    fresh = state("Chào em", [])
    plain = gateway_returning({"route": "reply", "answer": "Chào anh.", "tax_type": None})
    await conversation_nodes(deps(plain, None), None)["generate_conversation"](fresh)
    assert plain.structured_completion.call_args.args[3] is ConversationResult
