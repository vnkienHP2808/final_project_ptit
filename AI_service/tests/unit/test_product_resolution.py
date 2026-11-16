import json
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
import respx
from pydantic import ValidationError

from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.domain.product_resolution import normalized, resolve_candidates, search_scope
from app.modules.tax_qa.domain.query import focused_request
from app.modules.tax_qa.workflows.nodes.generation import make_nodes
from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
from app.modules.tax_qa.workflows.request_units import bound_unit_schema, unit_sources
from app.modules.tax_qa.workflows.statement_answer import StatementAnswerResult
from app.shared.errors import LLMOutputError, LLMUnavailableError
from app.shared.tracing import TraceContext
from tests.conftest import TEST_BASE_URL, chat_completion_json
from tests.unit.test_product_chat import PRODUCT, uow
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps


def product(number=2, name="Trà xanh", sku="TEST-TEA-001"):
    return {**deepcopy(PRODUCT), "id": number, "name": name,
            "variants": [{"id": number, "sku": sku, "variant_name": name}]}


@pytest.mark.parametrize("question", ["Trà xanh bên anh bán thì thuế bao nhiêu?", "TRA XANH áp dụng VAT gì?"])
def test_accent_case_and_plain_product_names_resolve(question):
    chosen, result = resolve_candidates(question, [product()])
    assert [p["id"] for p in chosen] == [2] and result["matched_by"] == "name"
    assert normalized("ĐỒ UỐNG") == "do uong"


def test_exact_sku_disambiguates_and_partial_name_never_guesses():
    rows = [product(), product(3, "Trà xanh", "C2-500")]
    chosen, result = resolve_candidates("Thuế TEST-TEA-001 là bao nhiêu?", rows)
    assert [p["id"] for p in chosen] == [2] and result["matched_by"] == "sku"
    assert resolve_candidates("Thuế trà xanh thế nào?", rows)[1]["status"] == "ambiguous"
    assert resolve_candidates("Thuế trà thế nào?", [product()])[0] == []


def test_different_products_are_not_collapsed_to_one_longest_name():
    rows = [product(2, "Trà xanh", "A"), product(3, "Bánh quy bơ", "B")]
    assert resolve_candidates("Thuế trà xanh và bánh quy bơ?", rows)[1]["status"] == "ambiguous"
    assert resolve_candidates("Thuế trà xanh?", [product(1, "Trà", "A"), product()])[0][0]["id"] == 2


def test_search_tokens_do_not_select_export_product_from_generic_export_question():
    scope = search_scope("Thuế suất hàng xuất khẩu và trong nước là gì?")
    assert "xuat" not in scope["search_tokens"] and "nuoc" not in scope["search_tokens"]


def test_single_word_product_is_not_auto_selected_from_generic_words():
    chosen, result = resolve_candidates("Tra cứu thuế giúp tôi", [product(4, "Trà", "TEA-4")])
    assert chosen == [] and result is None  # 16/11: "Tra" is not "Trà"; not even a hint
    chosen, result = resolve_candidates("Thuế suất trà là bao nhiêu", [product(4, "Trà", "TEA-4")])
    assert chosen == [] and result["status"] == "ambiguous"  # named as is: a hint, never auto-selected
    assert search_scope("Tra cứu thuế giúp tôi")["search_tokens"] == ["giup"]


async def test_natural_unique_name_reaches_workflow_without_client_product_id():
    database = uow()
    reader = SimpleNamespace(products=AsyncMock(return_value=[product()]))
    workflow = AsyncMock(return_value={"answer": "Test", "needs_expert": False})
    result = await ChatService(lambda: database, workflow, 4, reader).ask(
        "s", "Trà xanh bên anh bán thì thuế GTGT bao nhiêu?", {}, 7)
    assert workflow.call_args.args[0]["selected_products"][0]["id"] == 2
    assert result["product_resolution"]["matched_by"] == "name"
    assert database.chat.save_exchange.call_args.args[2]["_conversation_state"]["product_selection"][
        "explicit_selection"] is False


async def test_ambiguity_returns_choices_with_zero_workflow_calls_and_saves_pending_state():
    database = uow()
    reader = SimpleNamespace(products=AsyncMock(return_value=[product(), product(3, sku="C2-500")]))
    workflow = AsyncMock()
    result = await ChatService(lambda: database, workflow, 4, reader).ask("s", "Trà xanh VAT bao nhiêu?", {}, 7)
    workflow.assert_not_awaited()
    assert result["status"] == "needs_clarification" and result["citations"] == []
    assert len(result["product_resolution"]["candidates"]) == 2
    assert database.chat.save_exchange.call_args.args[2]["_conversation_state"]["product_resolution"][
        "status"] == "ambiguous"


async def test_product_inheritance_is_deferred_to_semantic_workflow_instead_of_guessed_from_reply():
    database = uow()
    database.chat.recent_history.return_value = [{"role": "assistant",
        "content": clarification_for("product_form"), "conversation_state": {
            "product_selection": {"products": [product()]}}}]
    reader = SimpleNamespace(products=AsyncMock(side_effect=[[product()], []]))
    workflow = AsyncMock(return_value={"answer": "Test"})
    service = ChatService(lambda: database, workflow, 4, reader)
    await service.ask("s", "Đồ uống đóng chai đã chế biến.", {}, 7)
    assert "selected_products" not in workflow.call_args.args[0]
    assert workflow.call_args.args[0]["history"][0]["conversation_state"]["product_selection"]
    reader.products.assert_not_awaited()  # The resolved task binding owns the later ID reload.
    await service.ask("s", "Thuế TNDN tính thế nào?", {}, 7)
    assert "selected_products" not in workflow.call_args.args[0]


def test_product_form_reply_keeps_original_user_task_and_provenance():
    state = {"question": "Đồ uống đóng chai đã chế biến.", "current_turn_id": "u2", "history": [
        {"role": "user", "message_id": "u1", "content": "Trà xanh thuế GTGT bao nhiêu?"},
        {"role": "assistant", "message_id": "a1", "content": clarification_for("product_form")} ]}
    focus = focused_request(state, segment=True)
    assert focus["clarification_field"] == "product_form" and "Trà xanh" in focus["question"]
    sources = unit_sources(state)
    old = next(s["source_id"] for s in sources if s["source_turn_id"] == "u1")
    payload = {"query": "Thuế GTGT cho trà xanh đóng chai đã chế biến?", "keywords": [], "search_queries": [],
        "requested_outputs": [], "conversation": {"mode": "clarification", "related_turn_ids": ["u1"],
            "fact_ids": [], "facts": [], "tax_type": "VAT", "inherit_date_from": None},
        "units": [{"source_id": old, "query": "Thuế GTGT cho trà xanh đóng chai đã chế biến?",
                   "fallback_query": "Thuế GTGT đồ uống đóng chai", "tax_type": "VAT", "keywords": []}]}
    assert bound_unit_schema(state).model_validate(payload).units[0].source_id == old
    payload["conversation"]["mode"] = "follow_up"
    with pytest.raises(ValidationError, match="current user"):
        bound_unit_schema(state).model_validate(payload)


def test_product_clarification_fields_are_in_wire_schema_and_generic_details_still_rejected():
    schema = StatementAnswerResult.model_json_schema()
    field = schema["properties"]["missing_field"]["anyOf"][0]["enum"]
    assert "product_form" in field and "product_composition" in field and "details" not in field
    parsed = StatementAnswerResult.model_validate({"statements": [], "confidence": .2,
        "needs_clarification": True, "missing_field": "product_form"})
    assert parsed.needs_clarification
    with pytest.raises(ValidationError, match="specific decisive"):
        StatementAnswerResult.model_validate({"confidence": .2, "needs_clarification": True,
                                             "missing_field": "details"})


@pytest.mark.parametrize("failure,code", [(LLMOutputError("invalid"), "answer_contract_invalid"),
                                         (LLMUnavailableError("offline"), "answer_unavailable")])
async def test_schema_failure_is_distinct_from_provider_outage_without_an_extra_call(failure, code):
    gateway = SimpleNamespace(structured_completion=AsyncMock(side_effect=failure))
    dependencies = deps(gateway, FakeRetrieval([]))
    dependencies.prompts = PromptVersions(answer="v15")
    result = await make_nodes(dependencies, None)["generate_with_citation"]({
        "question": "Trà xanh thuế bao nhiêu?", "context_chunks": [], "request_types": ["rate"]})
    assert result["response"]["error_code"] == code
    gateway.structured_completion.assert_awaited_once()


async def test_product_form_is_not_requested_again_after_user_supplies_it():
    current = {"question": "Đồ uống đóng chai đã chế biến.", "history": [{"role": "assistant",
        "content": clarification_for("product_form")}], "answer": {"answer": "", "citations": [],
        "needs_clarification": True, "missing_field": "product_form"}}
    result = await verification_nodes(deps(base_gateway(), FakeRetrieval([])), None)["validate_answer"](current)
    assert "vừa cung cấp" in result["validation_error"]


@respx.mock
async def test_existing_bounded_schema_repair_can_return_typed_product_clarification(gateway):
    invalid = {"statements": [], "caveats": [], "confidence": .2, "insufficient_context": False,
               "needs_clarification": True, "missing_field": "details"}
    valid = {**invalid, "missing_field": "product_form"}
    route = respx.post(TEST_BASE_URL + "/chat/completions").mock(side_effect=[
        httpx.Response(200, json=chat_completion_json(json.dumps(invalid))),
        httpx.Response(200, json=chat_completion_json(json.dumps(valid))),
    ])
    trace = TraceContext()
    result = await gateway.structured_completion("answer", "Test product clarification", "Trà xanh?",
                                                StatementAnswerResult, trace=trace)
    assert result.missing_field == "product_form" and route.call_count == 2
    wire = json.loads(route.calls[0].request.content)["response_format"]["json_schema"]["schema"]
    assert "details" not in wire["properties"]["missing_field"]["anyOf"][0]["enum"]
    assert any(e.node_name == "structured_output_repair" for e in trace.events)
