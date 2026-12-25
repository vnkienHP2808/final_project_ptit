from dataclasses import replace

import pytest

from app.entrypoints.schemas import ChatResponse
from app.modules.tax_qa.application.jev_guard import JevGuard
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.schemas import ConversationResult, IntentResult
from app.shared.errors import JevUnavailableError, LLMUnavailableError
from app.shared.tracing import TraceContext
from tests.unit.test_jev_guard import FakeDecisions
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


def conversation_deps(*, jev=False, result=None, intent="conversation"):
    gateway = base_gateway(
        intent=IntentResult(intent=intent, confidence=0.9),
        conversation=result or ConversationResult(route="reply", answer="Phản hồi do model kiểm thử tạo."),
    )
    retrieval = FakeRetrieval([retrieved("a", 0.8)])
    base = deps(gateway, retrieval)
    settings = base.settings.model_copy(update={"enable_jev": jev})
    provider = FakeDecisions(intent=intent)
    dependency = replace(base, settings=settings, jev=JevGuard(provider, settings) if jev else None)
    return dependency, gateway, retrieval, provider


@pytest.mark.parametrize("jev", [False, True])
async def test_semantic_conversation_is_generated_not_a_fixed_local_answer(jev):
    dependency, gateway, retrieval, provider = conversation_deps(jev=jev)
    trace = TraceContext()
    question = "Em có thể giúp j được cho anh?"
    result = await run_tax_qa(request(question), dependency, trace)
    parsed = ChatResponse.model_validate({**result, "session_id": "s", "message_id": "m"})
    assert parsed.intent == "conversation" and parsed.status == "answered"
    assert parsed.answer == "Phản hồi do model kiểm thử tạo."
    assert not parsed.citations and not parsed.needs_expert
    assert parsed.citation_check["generated"] is True and "paid_calls" not in parsed.citation_check
    assert retrieval.search_calls == []
    tasks = [c["task"] for c in gateway.calls]
    assert tasks == (["conversation"] if jev else ["intent", "conversation"])
    assert len(provider.calls) == (1 if jev else 0)
    call = next(c for c in gateway.calls if c["task"] == "conversation")
    assert question in call["user"] and "SmallBiz" in call["system"]
    model_events = [e for e in trace.events if e.model_name]
    assert model_events[-1].node_name == "generate_conversation"
    assert model_events[-1].model_name == "fake/conversation"
    assert trace.events[-1].node_name == "qa_graph_total"
    assert trace.events[-1].estimated_cost == 0


@pytest.mark.parametrize("jev", [False, True])
async def test_router_and_generator_receive_history_and_original_text(jev):
    dependency, gateway, _, provider = conversation_deps(jev=jev)
    req = request("Vậy em còn giúp gì khác nữa?")
    req["history"] = [
        {"role": "user", "content": "Tôi muốn biết khả năng trợ lý."},
        {"role": "assistant", "content": "Mình hỗ trợ tra cứu thuế và kế toán."},
    ]
    await run_tax_qa(req, dependency)
    assert req["question"] in gateway.calls[-1]["user"]
    assert "Tôi muốn biết khả năng trợ lý." in gateway.calls[-1]["user"]
    if jev:
        assert provider.calls[0][0]["history"] == req["history"]
        criteria = provider.calls[0][1]["intent"]["criteria"]
        assert "conversation" in criteria
    else:
        assert "Tôi muốn biết khả năng trợ lý." in gateway.calls[0]["user"]


@pytest.mark.parametrize("jev", [False, True])
async def test_greeting_with_tax_content_uses_grounded_workflow(jev):
    dependency, gateway, retrieval, _ = conversation_deps(jev=jev, intent="tax_question")
    q = "Chào em, giúp anh xem thuế hàng xuất khẩu được không?"
    result = await run_tax_qa(request(q), dependency)
    assert result["intent"] == "tax_question" and result["citations"]
    assert retrieval.search_calls
    assert not any(c["task"] == "conversation" for c in gateway.calls)
    assert q in next(c["user"] for c in gateway.calls if c["task"] == "rewrite")


@pytest.mark.parametrize("jev", [False, True])
async def test_conversation_model_can_hand_misrouted_tax_request_back_to_rag(jev):
    dependency, gateway, retrieval, _ = conversation_deps(
        jev=jev, result=ConversationResult(route="tax_question", tax_type="VAT", answer="Untrusted draft")
    )
    result = await run_tax_qa(request("Chào cậu, hàng xuất khẩu chịu thuế gì?"), dependency)
    assert result["intent"] == "tax_question" and result["citations"]
    assert "Untrusted draft" not in result["answer"]
    assert retrieval.search_calls
    assert sum(c["task"] == "conversation" for c in gateway.calls) == 1
    assert any(c["task"] == "answer" for c in gateway.calls)


async def test_conversation_cannot_answer_an_unrelated_factual_task():
    dependency, gateway, retrieval, _ = conversation_deps(result=ConversationResult(route="out_of_scope"))
    result = await run_tax_qa(request("Cho tôi dự báo thời tiết ngày mai."), dependency)
    assert result["status"] == "out_of_scope" and not result["citations"]
    assert not retrieval.search_calls


async def test_generation_outage_returns_technical_error_not_a_canned_greeting():
    def unavailable(_):
        raise LLMUnavailableError("synthetic outage")

    dependency, gateway, retrieval, _ = conversation_deps(result=unavailable)
    result = await run_tax_qa(request("Chào cậu"), dependency)
    assert result["status"] == "error" and result["error_code"] == "conversation_unavailable"
    assert not result["citations"] and not retrieval.search_calls
    assert [c["task"] for c in gateway.calls] == ["intent", "conversation"]


async def test_jev_outage_is_not_hidden_by_a_local_phrase_match():
    dependency, gateway, retrieval, provider = conversation_deps(jev=True)
    provider.fail = JevUnavailableError("synthetic outage")
    result = await run_tax_qa(request("Chào cậu"), dependency)
    assert result["error_code"] == "jev_unavailable"
    assert gateway.calls == [] and retrieval.search_calls == []


@pytest.mark.parametrize("answer", ["", "  ", "Quy định này nằm ở [C1]."])
def test_conversation_contract_rejects_empty_replies_and_invented_source_labels(answer):
    with pytest.raises(ValueError):
        ConversationResult(route="reply", answer=answer)
