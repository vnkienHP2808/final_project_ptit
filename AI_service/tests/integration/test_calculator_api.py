"""Reviewer API on calculator rules over HTTP against real ai_test PostgreSQL (calculator spec 9, 5.3)."""

import asyncio
from collections import Counter
from decimal import Decimal
from functools import partial

import httpx
import pytest
from sqlalchemy import select

import app.bootstrap as bootstrap
from app.auth import create_internal_token
from app.config import get_settings
from app.infrastructure.persistence.calculator_rule_repository import (
    SqlAlchemyCalculatorRulesUnitOfWork,
    SqlAlchemyRuleSnapshotSource,
)
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.models import CalculatorRuleAudit
from app.main import app
from app.modules.calculators.application.rules_admin import CalculatorRulesService
from app.modules.calculators.application.service import CitCalculator
from tests.integration.calculator_helpers import SOURCES, seed_cit_rules
from tests.unit.test_cit_rules import base

pytestmark = pytest.mark.integration
RULES = "/ai/calculators/rules"
STANDARD = "cit.rate.standard"


def headers(roles: list[str], user_id: str = "7") -> dict:
    token = create_internal_token(get_settings(), user_id=user_id, roles=roles)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def api(session_factory):
    async def test_session():
        async with session_factory() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[bootstrap.get_calculator_rules_service] = lambda: CalculatorRulesService(
        partial(SqlAlchemyCalculatorRulesUnitOfWork, session_factory))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers=headers(["TAX_REVIEWER"])) as http:
        yield http
    app.dependency_overrides.clear()


def assert_error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"code", "detail"} and body["code"] == code


def create_body(ids: dict, **changes) -> dict:
    _, path, quote = SOURCES[STANDARD]
    return {"rule_key": STANDARD, "value": "0.20", "unit": "rate",
            "conditions": {"revenue_min_exclusive": "50000000000"}, "period_from": 2026,
            "legal_document_id": ids["doc_113"], "structure_path": path, "source_quote": quote,
            "reason": "Kỳ 2026", **changes}


async def compute(session_factory, year=2026):
    """Revenue above every tier, so the standard rate row (the one the test flags) is the one used."""
    facts = base(revenue="Tổng doanh thu năm 2025 là 60 tỷ đồng")
    return await CitCalculator(SqlAlchemyRuleSnapshotSource(session_factory)).compute(facts, year)


async def test_auth_and_roles(api):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as anonymous:
        assert_error(await anonymous.get(RULES), 401, "missing_token")
    accountant = headers(["ACCOUNTANT"], "8")
    assert (await api.get(RULES, headers=accountant)).status_code == 200
    assert_error(await api.post(RULES, json={}, headers=accountant), 403, "role_forbidden")


async def test_reviewer_lifecycle(api, session_factory):
    ids = await seed_cit_rules(session_factory)
    old_id = ids[STANDARD]

    overlap = await api.post(RULES, json=create_body(ids))
    assert_error(overlap, 409, "rule_overlap")
    missing = await api.post(RULES, json=create_body(ids, source_quote="Thuế suất là 99%"))
    assert_error(missing, 422, "quote_not_found")
    bad = await api.post(RULES, json=create_body(ids, conditions={"revenue_max": "1"}))
    assert_error(bad, 422, "invalid_input")

    response = await api.post(RULES, json=create_body(ids, supersedes_rule_id=old_id))
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["validity"] == {"ok": True, "problems": []} and created["value"] == "0.200000"
    assert created["chunk_id"] == ids["chunk_113_Điều 10"] and created["document_number"] == "113/VBHN-VPQH"
    assert created["created_by"] == created["verified_by"] == 7

    listed = (await api.get(RULES, params={"period": 2026})).json()["items"]
    assert created["id"] in {item["id"] for item in listed} and old_id not in {item["id"] for item in listed}
    old = (await api.get(f"{RULES}/{old_id}")).json()
    assert old["period_to"] == 2025
    detail = (await api.get(f"{RULES}/{created['id']}")).json()
    assert SOURCES[STANDARD][2] in detail["chunk_content"] and [a["action"] for a in detail["audit"]] == ["create"]
    assert detail["audit"][0]["after"]["superseded"]["period_to"] == 2025

    confirmed = await api.post(f"{RULES}/{created['id']}/confirm",
                               json={"expected_updated_at": created["updated_at"], "reason": None})
    assert confirmed.status_code == 200, confirmed.text
    current = confirmed.json()

    # Review Focus 4: the advisory lock serialises two confirms that saw the same row
    racing = await asyncio.gather(*[
        api.post(f"{RULES}/{created['id']}/confirm", json={"expected_updated_at": current["updated_at"]})
        for _ in range(2)
    ])
    assert Counter(r.status_code for r in racing) == Counter({200: 1, 409: 1})
    [lost] = [r for r in racing if r.status_code == 409]
    assert_error(lost, 409, "stale_rule")
    [won] = [r for r in racing if r.status_code == 200]

    flagged = await api.post(f"{RULES}/{created['id']}/flag", json={"reason": "Luật sửa đổi"})
    assert flagged.status_code == 200 and flagged.json()["status"] == "needs_reverification"
    assert flagged.json()["validity"]["problems"] == ["rule_needs_reverification"]
    result = await compute(session_factory)
    assert result.status == "needs_expert" and "rule_needs_reverification" in result.expert_reasons

    reconfirmed = await api.post(f"{RULES}/{created['id']}/confirm",
                                 json={"expected_updated_at": flagged.json()["updated_at"], "reason": "Đã đối chiếu"})
    assert reconfirmed.status_code == 200 and reconfirmed.json()["status"] == "active"
    result = await compute(session_factory)
    assert (result.status, result.amount) == ("computed", Decimal(100_000_000))
    assert won.json()["updated_at"] != reconfirmed.json()["updated_at"]

    retired = await api.post(f"{RULES}/{created['id']}/retire", json={"reason": "Ngừng dùng"})
    assert retired.status_code == 200 and retired.json()["status"] == "retired"
    assert_error(await api.post(f"{RULES}/{created['id']}/retire", json={"reason": "Lần hai"}), 409, "invalid_state")
    assert_error(await api.post(f"{RULES}/{created['id']}/flag", json={"reason": "x"}), 409, "invalid_state")

    async with session_factory() as session:
        actions = list(await session.scalars(
            select(CalculatorRuleAudit.action).where(CalculatorRuleAudit.rule_id == created["id"])
            .order_by(CalculatorRuleAudit.created_at)))
    assert actions == ["create", "confirm", "confirm", "flag", "confirm", "retire"]


async def test_stale_confirm_and_missing_rule(api, session_factory):
    ids = await seed_cit_rules(session_factory)
    rule = (await api.get(f"{RULES}/{ids[STANDARD]}")).json()
    stale = await api.post(f"{RULES}/{ids[STANDARD]}/confirm",
                           json={"expected_updated_at": "2020-01-01T00:00:00+00:00"})
    assert_error(stale, 409, "stale_rule")
    assert (await api.post(f"{RULES}/{ids[STANDARD]}/confirm",
                           json={"expected_updated_at": rule["updated_at"]})).status_code == 200
    assert_error(await api.get(f"{RULES}/00000000-0000-0000-0000-000000000000"), 404, "not_found")
    assert_error(await api.get(RULES, params={"period": 1999}), 422, "invalid_input")
