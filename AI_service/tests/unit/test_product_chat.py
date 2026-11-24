from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.entrypoints.schemas import ChatRequest
from app.modules.tax_qa.application.jev_guard import decision_state
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.chat import SessionRecord
from app.modules.tax_qa.domain.products import product_context
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.common import format_request_company
from app.shared.errors import InvalidInput, ServiceUnavailable
from tests.unit.test_chat_application import FakeUnitOfWork
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


def uow():
    return FakeUnitOfWork(SimpleNamespace(
        get_or_create_session=AsyncMock(return_value=SessionRecord("s", 7, "Title", "active", {})),
        acquire_session_lock=AsyncMock(return_value=True), release_session_lock=AsyncMock(),
        recent_history=AsyncMock(return_value=[]), save_exchange=AsyncMock(return_value="reply"),
        set_session_status=AsyncMock()))


PRODUCT = {"id": 2, "name": "Trà xanh", "rate": "8.00", "treatment": "UNCLASSIFIED",
           "variants": [{"id": 2, "sku": "TEA-1", "variant_name": "Hộp"}], "unexpected_secret": "omit"}


@pytest.mark.parametrize("ids", [[True], ["1"], [0], [-1], [1, 2, 3, 4]])
def test_api_accepts_only_bounded_strict_positive_product_ids(ids):
    with pytest.raises(ValidationError):
        ChatRequest(question="Thuế suất?", session_id="s", product_ids=ids)


async def test_selection_is_reloaded_each_turn_snapshotted_and_not_exposed_as_private_state():
    reader = SimpleNamespace(products=AsyncMock(side_effect=[[PRODUCT], [{**PRODUCT, "rate": "10.00"}]]))
    workflow = AsyncMock(return_value={"answer": "Sourced answer", "needs_expert": False,
                                      "_conversation_state": {"requests": []}})
    database = uow()
    service = ChatService(lambda: database, workflow, 4, reader)
    for rate in ("8.00", "10.00"):
        result = await service.ask("s", "Thuế suất mặt hàng này?", {}, 7, product_ids=[2])
        forwarded, trace = workflow.call_args.args
        assert forwarded["question"] == "Thuế suất mặt hàng này?"
        assert forwarded["selected_products"][0]["rate"] == rate
        assert "unexpected_secret" not in forwarded["selected_products"][0]
        saved = database.chat.save_exchange.call_args.args[2]["_conversation_state"]
        assert saved["product_selection"]["products"][0]["rate"] == rate
        assert saved["product_selection"]["explicit_selection"] is True
        assert any(event.node_name == "erp_product_selection" for event in trace.events)
        assert "_conversation_state" not in result
    assert reader.products.await_count == 2
    await service.ask("s", "Cảm ơn", {}, 7)
    assert "selected_products" not in workflow.call_args.args[0]
    assert reader.products.await_count == 2  # No sticky product applied to an unrelated request.


async def test_missing_or_deleted_selected_product_stops_before_workflow():
    workflow = AsyncMock()
    service = ChatService(lambda: uow(), workflow, 4, SimpleNamespace(products=AsyncMock(return_value=[])))
    with pytest.raises(InvalidInput):
        await service.ask("s", "Thuế mặt hàng này", {}, 7, product_ids=[999])
    workflow.assert_not_awaited()


async def test_unconfigured_erp_does_not_break_plain_chat():
    workflow = AsyncMock(return_value={"answer": "Hello"})
    service = ChatService(lambda: uow(), workflow, 4)
    await service.ask("s", "Chào cậu", {}, 7)
    workflow.assert_awaited_once()
    with pytest.raises(ServiceUnavailable):
        await service.product_catalog()
    with pytest.raises(ServiceUnavailable):
        await service.ask("s", "Thuế mặt hàng này", {}, 7, product_ids=[2])
    assert workflow.await_count == 1


def test_product_metadata_reaches_model_context_without_becoming_legal_sources_or_user_facts():
    state = {"question": "Thuế suất mặt hàng này?", "selected_products": [deepcopy(PRODUCT)],
             "company_context": {"business_type": "doanh nghiệp"}}
    text = product_context(state)
    assert "Trà xanh" in text and "TEA-1" in text and "không phải nguồn luật" in text
    assert "không dùng làm chứng cứ thuế suất" in text
    assert "Trà xanh" in format_request_company(state)
    assert "Trà xanh" in decision_state(state)["erp_product_context"]
    assert decision_state(state)["contexts"] == []
    assert state["question"] == "Thuế suất mặt hàng này?"


async def test_real_workflow_preserves_product_context_through_rewrite_generation_and_support():
    gateway = base_gateway()
    result = await run_tax_qa({**request(), "selected_products": [PRODUCT]},
                             deps(gateway, FakeRetrieval([retrieved("a", .9)])))
    assert result["status"] == "answered"
    for task in ("rewrite", "answer", "verify"):
        calls = [c for c in gateway.calls if c["task"] == task]
        assert calls and "Trà xanh" in calls[0]["user"]
        assert "không phải nguồn luật" in calls[0]["user"]


async def test_the_picker_catalog_holds_every_product_not_just_the_first_page():
    """The picker filters the catalog in the browser; product 101 (La Vie in the demo seed) must be in it."""
    rows = [{**deepcopy(PRODUCT), "id": i, "name": f"SP {i}"} for i in range(1, 231)]

    async def page(scope):
        after = scope.get("after_id", 0)
        return [r for r in rows if r["id"] > after][: scope["limit"]]

    reader = SimpleNamespace(products=AsyncMock(side_effect=page))
    catalog = await ChatService(lambda: uow(), AsyncMock(), 4, reader).product_catalog()
    assert [p["id"] for p in catalog["items"]] == list(range(1, 231))
    assert [c.args[0]["after_id"] for c in reader.products.await_args_list] == [0, 100, 200]
