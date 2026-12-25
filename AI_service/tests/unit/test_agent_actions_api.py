"""/ai/actions (spec 2026-11-21-agent-confirmed-actions §3.5): the owner reads and dismisses; claim and result are
Java's, and the store's refusals become 403/404/409."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.auth import create_internal_token
from app.bootstrap import get_agent_actions
from app.config import get_settings
from app.main import app
from app.modules.tax_qa.domain.actions import ActionNotFound, ActionRefused

ID = "55555555-5555-5555-5555-555555555555"
TOKEN = "66666666-6666-6666-6666-666666666666"
CARD = {"id": ID, "label": "A1", "kind": "set_product_tax_category", "title": "Đổi loại thuế sản phẩm Trà xanh",
        "changes": [{"field": "tax_category", "label": "Loại thuế GTGT", "before": "GTGT 8%", "after": "GTGT 10%"}],
        "evidence": [], "status": "proposed", "expires_at": "2026-11-21T09:30:00+00:00", "undo_until": None,
        "result_detail": None}
CLAIM = {"id": ID, "kind": "set_product_tax_category", "op": "apply", "target": {"product_id": 12},
         "before": {"tax_category_id": 3}, "after": {"tax_category_id": 4}, "claim_token": TOKEN}


@pytest.fixture
def store():
    fake = SimpleNamespace(card=AsyncMock(return_value=CARD), dismiss=AsyncMock(return_value={**CARD,
                           "status": "dismissed"}), claim=AsyncMock(return_value=CLAIM),
                           report=AsyncMock(return_value={**CARD, "status": "applied"}))
    app.dependency_overrides[get_agent_actions] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_agent_actions, None)


async def call(method, path, *roles, user="7", **kwargs):
    headers = {"Authorization": f"Bearer {create_internal_token(get_settings(), user, list(roles))}"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.request(method, path, headers=headers, **kwargs)


async def test_the_owner_reads_and_dismisses_a_card(store):
    reply = await call("GET", f"/ai/actions/{ID}", "SALES")
    assert reply.status_code == 200 and reply.json()["title"] == "Đổi loại thuế sản phẩm Trà xanh"
    store.card.assert_awaited_once_with(ID, 7)
    assert (await call("POST", f"/ai/actions/{ID}/dismiss", "SALES")).json()["status"] == "dismissed"


async def test_claim_passes_the_op_and_the_roles_and_result_the_token(store):
    reply = await call("POST", f"/ai/actions/{ID}/claim", "ACCOUNTANT", json={"op": "apply"})
    assert reply.status_code == 200 and reply.json()["claim_token"] == TOKEN
    store.claim.assert_awaited_once_with(ID, 7, ["ACCOUNTANT"], "apply")
    reply = await call("POST", f"/ai/actions/{ID}/result", "ACCOUNTANT",
                       json={"claim_token": TOKEN, "outcome": "applied", "detail": None})
    assert reply.json()["status"] == "applied"
    store.report.assert_awaited_once_with(ID, TOKEN, "applied", None)


@pytest.mark.parametrize(("error", "status", "code"), [
    (ActionNotFound(ID), 404, "not_found"),
    (ActionRefused("role_forbidden", "x"), 403, "role_forbidden"),
    (ActionRefused("expired", "x"), 409, "expired"),
    (ActionRefused("claim_mismatch", "x"), 409, "claim_mismatch"),
])
async def test_store_refusals_map_to_http(store, error, status, code):
    store.claim.side_effect = error
    reply = await call("POST", f"/ai/actions/{ID}/claim", "OWNER", json={"op": "apply"})
    assert reply.status_code == status and reply.json()["code"] == code


async def test_bad_bodies_are_422_and_a_service_token_cannot_claim(store):
    assert (await call("POST", f"/ai/actions/{ID}/claim", "OWNER", json={"op": "delete"})).status_code == 422
    assert (await call("POST", f"/ai/actions/{ID}/result", "OWNER",
                       json={"claim_token": TOKEN, "outcome": "done"})).status_code == 422
    reply = await call("POST", f"/ai/actions/{ID}/claim", "OWNER", user="ai-service", json={"op": "apply"})
    assert reply.status_code == 403
    store.claim.assert_not_awaited()
