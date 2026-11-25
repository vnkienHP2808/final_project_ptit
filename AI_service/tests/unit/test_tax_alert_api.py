"""HTTP contract of the Luồng 2 alerts (spec 2026-11-19-tax-alert-scan §3.5): roles, validation, error codes."""

import httpx
import pytest

from app.auth import create_internal_token
from app.bootstrap import get_alert_store, get_tax_scan_deps
from app.config import Settings, get_settings
from app.main import app
from app.modules.tax_alert.application.ports import AlertNotFound, ScanDeps
from tests.unit.test_tax_alert_workflow import Gateway, Products, Sources, Store, alert

ID = "44444444-4444-4444-4444-444444444444"


class ListingStore(Store):
    async def list_alerts(self, status, severity, product_id, offset, limit):
        self.listed = (status, severity, product_id, offset, limit)
        return [self.alert], 1

    async def get_alert(self, alert_id):
        if self.alert is None:
            raise AlertNotFound(alert_id)
        return self.alert


@pytest.fixture
def store():
    fake = ListingStore(alert=alert(id=ID))
    deps = ScanDeps(Products([]), Sources(), fake, Gateway(lambda n: None), Settings(_env_file=None))
    app.dependency_overrides[get_alert_store] = lambda: fake
    app.dependency_overrides[get_tax_scan_deps] = lambda: deps
    yield fake
    app.dependency_overrides.pop(get_alert_store, None)
    app.dependency_overrides.pop(get_tax_scan_deps, None)


def token(*roles: str, sub: str = "7") -> str:
    return create_internal_token(get_settings(), sub, list(roles))


async def call(method: str, path: str, bearer: str | None = None, **kwargs) -> httpx.Response:
    headers = {"Authorization": f"Bearer {bearer}"} if bearer else {}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.request(method, path, headers=headers, **kwargs)


async def test_alerts_are_for_accountants_and_owners_only(store):
    assert (await call("GET", "/ai/alerts", token("CASHIER"))).status_code == 403
    response = await call("GET", "/ai/alerts?severity=high&page=2&size=10", token("ACCOUNTANT"))
    assert response.status_code == 200 and response.json()["total"] == 1
    assert store.listed == ("open", "high", None, 10, 10)


async def test_one_alert_and_an_unknown_one(store):
    assert (await call("GET", f"/ai/alerts/{ID}", token("OWNER"))).json()["id"] == ID
    store.alert = None
    response = await call("GET", f"/ai/alerts/{ID}", token("OWNER"))
    assert response.status_code == 404
    assert (await call("GET", "/ai/alerts/not-a-uuid", token("OWNER"))).status_code == 422


async def test_feedback_returns_what_java_applies(store):
    response = await call("POST", f"/ai/alerts/{ID}/feedback", token("ACCOUNTANT"), json={"action": "confirm"})
    assert response.status_code == 200
    assert response.json() == {"alert_id": ID, "status": "confirmed",
                               "apply": {"product_id": 9, "tax_category_id": 5}}
    assert store.resolved[3] == 7  # the accountant's users.id


@pytest.mark.parametrize("body", [{"action": "dismiss"}, {"action": "dismiss", "reason": "  "},
                                  {"action": "override"}, {"action": "approve"}])
async def test_feedback_needs_a_reason_to_dismiss_and_a_category_to_override(store, body):
    response = await call("POST", f"/ai/alerts/{ID}/feedback", token("ACCOUNTANT"), json=body)
    assert response.status_code == 422 and store.resolved is None


async def test_feedback_on_a_closed_alert_or_without_a_matching_category(store):
    store.alert = alert(id=ID, suggested_rate=8.0)
    response = await call("POST", f"/ai/alerts/{ID}/feedback", token("ACCOUNTANT"), json={"action": "confirm"})
    assert response.status_code == 422 and response.json()["code"] == "no_matching_tax_category"
    store.alert = alert(id=ID, status="dismissed")
    response = await call("POST", f"/ai/alerts/{ID}/feedback", token("ACCOUNTANT"),
                          json={"action": "dismiss", "reason": "đã đúng"})
    assert response.status_code == 409


async def test_the_form_check_answers_with_the_rule_layer(store):
    body = {"product": {"name": "SP", "category_id": 3, "tax_category_id": 1}}
    assert (await call("POST", "/ai/tax/check", token("CASHIER"), json=body)).status_code == 403
    response = await call("POST", "/ai/tax/check", token("ACCOUNTANT"), json=body)
    assert response.status_code == 200
    out = response.json()
    assert (out["verdict"], out["rule_code"], out["severity"], out["job_id"]) == ("mismatch", "unclassified",
                                                                                   "medium", None)
