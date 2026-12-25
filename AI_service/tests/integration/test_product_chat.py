"""Real ERP SELECT + isolated AI chat storage + fake workflow, zero paid calls."""

from functools import partial
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select

from app.auth import create_internal_token
from app.bootstrap import get_chat_service, get_idempotency_store
from app.config import get_settings
from app.infrastructure.erp.reader import ERPDataTool, get_erp_engine
from app.infrastructure.persistence.chat_uow import SqlAlchemyChatUnitOfWork
from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore
from app.infrastructure.persistence.models import ChatMessage
from app.main import app
from app.modules.tax_qa.application.service import ChatService
from tests.conftest import add_idempotency_key

pytestmark = pytest.mark.integration


async def test_selected_erp_product_survives_http_to_workflow_and_snapshot_storage(session_factory):
    settings = get_settings()
    if not settings.erp_read_database_url:
        pytest.skip("Local ERP reader has not been provisioned")
    reader = ERPDataTool()
    calls = []

    async def workflow(request, trace):
        calls.append(request)
        product = request["selected_products"][0]
        assert product["id"] > 0 and product["variants"][0]["sku"]
        return {"answer": "Synthetic workflow reply; no model called.", "citations": [], "confidence": 0,
                "needs_expert": False, "status": "answered", "intent": "tax_question", "trace_id": trace.trace_id}

    service = ChatService(partial(SqlAlchemyChatUnitOfWork, session_factory), workflow, 4, reader)
    app.dependency_overrides[get_chat_service] = lambda: service
    app.dependency_overrides[get_idempotency_store] = lambda: SqlAlchemyIdempotencyStore(session_factory)
    try:
        token = create_internal_token(settings, user_id="771")
        headers = {"Authorization": "Bearer " + token}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            event_hooks={"request": [add_idempotency_key]},
        ) as client:
            assert (await client.get("/ai/chat/products")).status_code == 401
            catalog = await client.get("/ai/chat/products", headers=headers)
            assert catalog.status_code == 200
            product = catalog.json()["items"][0]
            question = "Thuế suất mặt hàng này là bao nhiêu?"
            response = await client.post("/ai/chat", headers=headers, json={
                "session_id": "product-test-" + uuid4().hex, "question": question, "product_ids": [product["id"]]})
            assert response.status_code == 200
            result = response.json()
            assert calls[0]["question"] == question and calls[0]["selected_products"][0]["id"] == product["id"]
            assert "_conversation_state" not in result
            natural = await client.post("/ai/chat", headers=headers, json={
                "session_id": "product-natural-" + uuid4().hex,
                "question": "Trà xanh bên anh bán thì thuế GTGT bao nhiêu?"})
            assert natural.status_code == 200 and natural.json()["product_resolution"]["matched_by"] == "name"
            assert calls[-1]["selected_products"][0]["name"] == "Tra xanh"
            async with session_factory() as db:
                message = await db.get(ChatMessage, result["message_id"])
                snapshot = message.conversation_state["product_selection"]
                assert snapshot["products"][0]["id"] == product["id"] and snapshot["explicit_selection"]
                user_question = await db.scalar(select(ChatMessage.content).where(
                    ChatMessage.session_id == result["session_id"], ChatMessage.role == "user"))
                assert user_question == question
            bad = await client.post("/ai/chat", headers=headers, json={
                "session_id": "product-test-" + uuid4().hex, "question": question, "product_ids": [999999999]})
            assert bad.status_code == 422 and len(calls) == 2
    finally:
        app.dependency_overrides.pop(get_chat_service, None)
        app.dependency_overrides.pop(get_idempotency_store, None)
        await get_erp_engine().dispose()
