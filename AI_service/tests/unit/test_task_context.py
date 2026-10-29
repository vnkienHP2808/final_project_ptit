"""Real task binding + fake semantic decisions; no provider or database calls."""

from copy import deepcopy
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.domain.conversation_memory import completed_memory, conversation_view, resolve_conversation
from app.modules.tax_qa.domain.products import product_snapshot
from app.modules.tax_qa.domain.query import answered_product_field, focused_request
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.task_context import make_nodes as binding_nodes
from app.modules.tax_qa.workflows.nodes.understanding import make_nodes
from app.modules.tax_qa.workflows.request_units import bound_unit_schema, unit_sources
from app.shared.errors import ServiceUnavailable
from app.shared.tracing import TraceContext
from tests.unit.test_conversation_memory import fact, plan
from tests.unit.test_product_chat import PRODUCT, uow
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, retrieved


def prior_turn(number="u1", product=PRODUCT, field=None):
    question = "Thuế GTGT của mặt hàng này là bao nhiêu?"
    s = {"current_turn_id": number, "question": question, "on_date": date(2026, 10, 28),
         "selected_products": [product], "history": []}
    result = {"status": "needs_clarification" if field else "answered",
              "clarification": clarification_for(field) if field else None}
    memory = completed_memory(s, result)
    return [{"message_id": number, "role": "user", "content": question},
            {"message_id": "a" + number, "role": "assistant", "content": result["clarification"] or "Test",
             "conversation_state": {**memory, "product_selection": {"products": [product]}}}]


def state(question, history=None):
    return {"current_turn_id": "current", "question": question, "history": history or prior_turn(),
            "on_date": date(2026, 10, 28), "tax_type": "VAT", "source_type": "legal"}


@pytest.mark.parametrize("question", ["Thế còn nhập khẩu?", "Nếu xuất ra nước ngoài thì sao?",
    "Còn trường hợp mua từ nước ngoài?", "Vậy cần chứng từ gì?", "Giải thích rõ hơn giúp anh."])
async def test_followup_binds_by_semantic_source_turn_not_phrase_match(question):
    s = state(question)
    s["conversation_resolution"] = resolve_conversation(s, plan(tax_type="VAT"))
    reader = SimpleNamespace(products=AsyncMock(return_value=[{**PRODUCT, "rate": "10.00"}]))
    dependencies = deps(base_gateway(), None)
    dependencies.product_reader = reader
    trace = TraceContext()
    update = await binding_nodes(dependencies, trace)["bind_task_context"](s)
    reader.products.assert_awaited_once_with({"product_ids": [2]})
    assert update["selected_products"][0]["rate"] == "10.00"
    assert update["product_resolution"]["matched_by"] == "follow_up"
    assert "unexpected_secret" not in update["selected_products"][0]
    assert any(e.node_name == "task_context_binding" for e in trace.events)


@pytest.mark.parametrize("field,reply", [("tax_method", "Khấu trừ"), ("revenue", "2,5 tỷ đồng"),
    ("business_type", "Cho doanh nghiệp"), ("product_form", "Đồ uống đóng chai đã chế biến."),
    ("product_composition", "Thành phần gồm trà và nước."), ("purpose", "Dùng để bán lại"),
    ("tax_period", "Quý 3 năm 2026"), ("seller_invoice", "Hóa đơn GTGT"),
    ("unit_accounting", "Hạch toán phụ thuộc"), ("accounting_regime", "Thông tư 200")])
async def test_every_pending_slot_can_resume_original_work_with_bound_product(field, reply):
    s = state(reply, prior_turn(field=field))
    sources = unit_sources(s)
    source = next(x["source_id"] for x in sources if x["source_turn_id"] == "u1")
    payload = {"query": "Thuế GTGT trà xanh theo dữ kiện vừa bổ sung", "keywords": [], "search_queries": [],
        "requested_outputs": [], "conversation": plan(mode="clarification", tax_type="VAT"),
        "units": [{"source_id": source, "query": "Thuế GTGT trà xanh theo dữ kiện vừa bổ sung",
                   "fallback_query": "Điều kiện áp dụng thuế GTGT trà xanh", "tax_type": "VAT", "keywords": []}]}
    gateway = SimpleNamespace(structured_completion=AsyncMock(side_effect=
        lambda task, system, user, schema, **kw: schema.model_validate(payload)))
    dependencies = deps(gateway, None)
    dependencies.prompts = PromptVersions(rewrite="v17")
    dependencies.product_reader = SimpleNamespace(products=AsyncMock(return_value=[PRODUCT]))
    update = await make_nodes(dependencies, None)["rewrite_query"](s)
    assert "response" not in update
    s.update(update)
    bound = await binding_nodes(dependencies, None)["bind_task_context"](s)
    assert bound["selected_products"][0]["id"] == 2
    assert update["request_units"][0]["source_turn_id"] == "u1"
    assert update["conversation_resolution"]["task"]["root_turn_ids"] == ["u1"]
    assert gateway.structured_completion.await_count == 1
    assert "TASK_CONTEXT v3" in gateway.structured_completion.call_args.args[1]


async def test_new_topic_does_not_rehydrate_old_entities_or_evidence():
    s = state("Thuế TNDN tính theo công thức nào?")
    s["conversation_resolution"] = resolve_conversation(s, plan(mode="new_topic", related_turn_ids=[]))
    dependencies = deps(base_gateway(), None)
    dependencies.product_reader = SimpleNamespace(products=AsyncMock())
    update = await binding_nodes(dependencies, None)["bind_task_context"](s)
    assert update == {} and s["conversation_resolution"]["memory_chunk_ids"] == []
    dependencies.product_reader.products.assert_not_awaited()


def test_explicit_new_product_does_not_inherit_old_product_attributes():
    s = state("Đổi sang bánh quy bơ, thuế bao nhiêu?")
    s["selected_products"] = [{**PRODUCT, "id": 4, "name": "Bánh quy bơ"}]
    decision = resolve_conversation(s, plan())
    assert decision["task"]["entity_refs"][0]["id"] == 4
    assert decision["task"]["root_turn_ids"] == ["current"]
    with pytest.raises(ValueError, match="another product"):
        resolve_conversation(s, plan(facts=[fact("u1", "mặt hàng này", "", field="product_form")]))


async def test_multiple_entity_tasks_require_clarification_without_erp_or_generation():
    cookie = {**PRODUCT, "id": 4, "name": "Bánh quy bơ"}
    s = state("Thế còn nhập khẩu?", prior_turn() + prior_turn("u2", cookie))
    s["conversation_resolution"] = resolve_conversation(s, plan(related_turn_ids=["u1", "u2"]))
    dependencies = deps(base_gateway(), None)
    dependencies.product_reader = SimpleNamespace(products=AsyncMock())
    result = await binding_nodes(dependencies, None)["bind_task_context"](s)
    assert result["response"]["status"] == "needs_clarification" and result["selected_products"] == []
    dependencies.product_reader.products.assert_not_awaited()


def test_return_to_named_task_after_interruption_does_not_take_latest_product():
    history = prior_turn() + [{"role": "user", "message_id": "thanks", "content": "Cảm ơn"},
        {"role": "assistant", "content": "Test"}] + prior_turn("u2", {**PRODUCT, "id": 4, "name": "Bánh"})
    resolved = resolve_conversation(state("Quay lại trà xanh, nếu nhập khẩu?", history), plan())
    assert resolved["task"]["entity_refs"][0]["id"] == 2


def test_repeated_clarifications_keep_task_root_and_pending_source():
    s = state("Khấu trừ", prior_turn(field="tax_method"))
    s["conversation_resolution"] = resolve_conversation(s, plan(mode="clarification"))
    s["selected_products"] = [PRODUCT]
    result = {"status": "needs_clarification", "clarification": clarification_for("product_form")}
    memory = completed_memory(s, result)
    history = s["history"] + [{"role": "user", "message_id": "current", "content": s["question"]},
        {"role": "assistant", "content": result["clarification"], "conversation_state": memory}]
    next_state = state("Đã chế biến", history)
    next_state["current_turn_id"] = "u3"
    focus = focused_request(next_state)
    assert "Thuế GTGT" in focus["question"] and "Khấu trừ" in focus["question"]
    resolved = resolve_conversation(next_state, plan(mode="clarification", related_turn_ids=["current"]))
    assert resolved["task"]["root_turn_ids"] == ["u1"]
    assert resolved["task"]["entity_refs"][0]["source_turn_id"] == "u1"
    sources = unit_sources(next_state)
    source = next(x["source_id"] for x in sources if x["source_turn_id"] == "u1")
    payload = {"query": "Thuế GTGT trà xanh", "keywords": [], "search_queries": [], "requested_outputs": [],
        "conversation": plan(mode="clarification", related_turn_ids=["current"], tax_type="VAT"),
        "units": [{"source_id": source, "query": "Thuế GTGT trà xanh", "fallback_query": "Thuế GTGT đồ uống",
                   "tax_type": "VAT", "keywords": []}]}
    assert bound_unit_schema(next_state).model_validate(payload).units[0].source_id == source
    payload["units"][0]["source_id"] = next(x["source_id"] for x in sources if x["source_turn_id"] == "u3")
    with pytest.raises(ValidationError, match="original pending task"):
        bound_unit_schema(next_state).model_validate(payload)


def test_manual_picker_resending_same_product_does_not_reset_pending_task_root():
    s = state("Khấu trừ", prior_turn(field="tax_method"))
    s["selected_products"] = [PRODUCT]
    resolved = resolve_conversation(s, plan(mode="clarification"))
    assert resolved["task"]["root_turn_ids"] == ["u1"]
    assert resolved["task"]["entity_refs"][0]["source_turn_id"] == "u1"


def test_current_product_selection_after_disambiguation_keeps_original_goal():
    history = prior_turn(field="product")
    history[-1]["conversation_state"]["requests"][-1]["task"]["entity_refs"] = []
    history[-1]["conversation_state"].pop("product_selection")
    s = state("TEA-1", history)
    s["selected_products"] = [PRODUCT]
    resolved = resolve_conversation(s, plan(mode="clarification"))
    assert resolved["task"]["root_turn_ids"] == ["u1"]
    assert resolved["task"]["entity_refs"][0]["source_turn_id"] == "current"


@pytest.mark.parametrize("failure", [[], ServiceUnavailable("offline")])
async def test_missing_or_unavailable_erp_never_uses_old_snapshot(failure):
    s = state("Thế còn nhập khẩu?")
    s["conversation_resolution"] = resolve_conversation(s, plan())
    dependencies = deps(base_gateway(), None)
    reader = AsyncMock(return_value=failure) if isinstance(failure, list) else AsyncMock(side_effect=failure)
    dependencies.product_reader = SimpleNamespace(products=reader)
    update = await binding_nodes(dependencies, None)["bind_task_context"](s)
    assert "selected_products" not in update or not update["selected_products"]
    assert update["response"]["status"] in {"error", "needs_clarification"}


def test_unrelated_fact_reuse_rejected_and_current_confirmation_not_reasked():
    s = state("Khấu trừ", prior_turn(field="tax_method"))
    proposal = fact("current", "Khấu trừ", "", field="tax_method")
    resolved = resolve_conversation(s, plan(mode="clarification", facts=[proposal]))
    s["conversation_resolution"] = resolved
    assert answered_product_field(s, "tax_method")
    assert not answered_product_field(s, "revenue")
    s["conversation_memory"] = {"facts": resolved["facts"]}
    with pytest.raises(ValueError, match="related task"):
        resolve_conversation(s, plan(mode="new_topic", related_turn_ids=[], facts=[
            fact("u1", "mặt hàng này", "", field="other")]))


@pytest.mark.parametrize("reply,mode,field", [("Thế còn nhập khẩu?", "follow_up", None),
                                            ("Khấu trừ", "clarification", "tax_method")])
async def test_service_through_graph_carries_product_to_real_generation_nodes(reply, mode, field):
    database = uow()
    database.chat.recent_history.return_value = prior_turn(field=field)
    reader = SimpleNamespace(products=AsyncMock(return_value=[PRODUCT]))
    gateway = base_gateway()
    s = state(reply, database.chat.recent_history.return_value)
    source = next(x["source_id"] for x in unit_sources(s)
                  if x["source_turn_id"] == ("u1" if field else "current"))
    gateway.set("rewrite", {"query": "Thuế GTGT trà xanh nhập khẩu", "keywords": [], "search_queries": [],
        "requested_outputs": [], "conversation": plan(mode=mode, tax_type="VAT"),
        "units": [{"source_id": source, "query": "Thuế GTGT trà xanh nhập khẩu",
                   "fallback_query": "Điều kiện thuế GTGT hàng nhập khẩu", "tax_type": "VAT", "keywords": []}]})
    dependencies = deps(gateway, FakeRetrieval([retrieved("a", .9)]))
    # v16 tests the shared graph binding without unrelated unit retrieval adapters.
    gateway.responses["rewrite"].pop("units")
    gateway.responses["rewrite"]["request_parts"] = [reply]
    dependencies.prompts = PromptVersions(rewrite="v16")
    dependencies.settings = dependencies.settings.model_copy(update={"tax_qa_conversation_memory_enabled": True})
    dependencies.product_reader = reader

    async def workflow(request, trace):
        return await run_tax_qa(request, dependencies, trace)

    result = await ChatService(lambda: database, workflow, 8, reader).ask("s", reply, {}, 7)
    assert result["status"] == "answered"
    assert result["product_resolution"]["products"][0]["id"] == 2
    assert "_conversation_state" not in result
    assert sum(c["task"] == "rewrite" for c in gateway.calls) == 1
    for task in ("answer", "verify"):
        assert "Trà xanh" in next(c["user"] for c in gateway.calls if c["task"] == task)
    saved = database.chat.save_exchange.call_args.args[2]["_conversation_state"]
    assert saved["product_selection"]["products"][0] == product_snapshot(PRODUCT)
    assert saved["requests"][-1]["task"]["root_turn_ids"] == ["u1"]
    assert len(conversation_view({"conversation_memory": deepcopy(saved)})["requests"]) == 2
