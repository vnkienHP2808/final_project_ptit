"""Seed script and drift report against real ai_test PostgreSQL (CIT calculator Task 7)."""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select, update

from app.infrastructure.persistence.models import (
    CalculatorRule,
    CalculatorRuleAudit,
    LegalChunk,
    LegalDocument,
    LegalDocumentVersion,
)
from scripts.check_calculator_rules import drift
from scripts.seed_calculator_rules import seed
from tests.integration.calculator_helpers import seed_cit_rules

SEED = Path(__file__).resolve().parents[2] / "app" / "data" / "calculator_rules.cit.v1.json"
N = len(json.loads(SEED.read_text(encoding="utf-8"))["rules"])  # 7: the six of Task 7 + provisional payment


async def count(session_factory, model) -> int:
    async with session_factory() as session:
        return await session.scalar(select(func.count()).select_from(model))


def test_source_quotes_contain_the_numbers_they_encode() -> None:
    rules = {rule["rule_key"]: rule for rule in json.loads(SEED.read_text(encoding="utf-8"))["rules"]}
    assert "20%" in rules["cit.rate.standard"]["source_quote"]
    assert "15%" in rules["cit.rate.tier_15"]["source_quote"]
    assert "03 tỷ" in rules["cit.rate.tier_15"]["source_quote"]
    assert "17%" in rules["cit.rate.tier_17"]["source_quote"]
    assert "03 tỷ" in rules["cit.rate.tier_17"]["source_quote"]
    assert "50 tỷ" in rules["cit.rate.tier_17"]["source_quote"]
    assert "15%" in rules["cit.exclusion.related_party"]["source_quote"]
    assert "17%" in rules["cit.exclusion.related_party"]["source_quote"]


@pytest.mark.integration
async def test_seed_creates_then_skips(session_factory) -> None:
    await seed_cit_rules(session_factory, with_rules=False)
    report = await seed(session_factory, SEED)
    assert (report.exit_code, len(report.created), len(report.skipped)) == (0, N, 0)
    assert await count(session_factory, CalculatorRule) == N
    assert await count(session_factory, CalculatorRuleAudit) == N
    async with session_factory() as session:
        actors = list(await session.scalars(select(CalculatorRuleAudit.actor_roles)))
        reasons = set(await session.scalars(select(CalculatorRuleAudit.reason)))
    assert {tuple(roles) for roles in actors} == {("system:seed",)}
    assert reasons == {"seed calculator_rules.cit.v1.json"}

    again = await seed(session_factory, SEED)
    assert (again.exit_code, len(again.created), len(again.skipped)) == (0, 0, N)
    assert await count(session_factory, CalculatorRule) == N
    assert await count(session_factory, CalculatorRuleAudit) == N


@pytest.mark.integration
async def test_dry_run_writes_nothing(session_factory) -> None:
    await seed_cit_rules(session_factory, with_rules=False)
    report = await seed(session_factory, SEED, dry_run=True)
    assert (report.exit_code, len(report.created)) == (0, N)
    assert await count(session_factory, CalculatorRule) == 0
    assert await count(session_factory, CalculatorRuleAudit) == 0


@pytest.mark.integration
async def test_seed_stops_when_a_rule_was_changed_through_the_api(session_factory) -> None:
    await seed_cit_rules(session_factory, with_rules=False)
    await seed(session_factory, SEED)
    async with session_factory() as session:
        await session.execute(update(CalculatorRule).where(CalculatorRule.rule_key == "cit.rate.tier_15")
                              .values(value=Decimal("0.16")))
        await session.commit()
    report = await seed(session_factory, SEED)
    assert report.exit_code == 1
    assert "edit via the API" in report.message
    assert not report.created
    assert await count(session_factory, CalculatorRule) == N


@pytest.mark.integration
async def test_seed_writes_nothing_when_one_quote_is_absent(session_factory, tmp_path) -> None:
    await seed_cit_rules(session_factory, with_rules=False)
    data = json.loads(SEED.read_text(encoding="utf-8"))
    formula = next(r for r in data["rules"] if r["rule_key"] == "cit.formula.taxable_income_times_rate")
    formula["source_quote"] = "A sentence that is not in the chunk"
    path = tmp_path / "seed.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    report = await seed(session_factory, path)
    assert report.exit_code == 1
    assert "cit.formula.taxable_income_times_rate" in report.message
    assert await count(session_factory, CalculatorRule) == 0
    assert await count(session_factory, CalculatorRuleAudit) == 0


@pytest.mark.integration
async def test_seed_stops_when_the_document_is_missing(session_factory) -> None:
    ids = await seed_cit_rules(session_factory, with_rules=False)
    async with session_factory() as session:
        await session.execute(update(LegalDocument).where(LegalDocument.id == ids["doc_19"])
                              .values(status="withdrawn"))
        await session.commit()
    report = await seed(session_factory, SEED)
    assert report.exit_code == 1
    assert "19/VBHN-BTC" in report.message
    assert await count(session_factory, CalculatorRule) == 0


@pytest.mark.integration
async def test_seed_matches_by_exact_structure_path(session_factory) -> None:
    ids = await seed_cit_rules(session_factory, with_rules=False)
    async with session_factory() as session:
        chunk = await session.get(LegalChunk, ids["chunk_113_Điều 10"])
        session.add(LegalChunk(
            document_id=chunk.document_id, document_version_id=chunk.document_version_id,
            structure_path="Điều 10 > Khoản 1–4", content=chunk.content, token_count=30, level="khoan",
            status="active"))
        await session.commit()
    report = await seed(session_factory, SEED)
    assert (report.exit_code, len(report.created)) == (0, N)


@pytest.mark.integration
async def test_drift_is_empty_after_seed_and_lists_rules_when_the_version_changes(session_factory) -> None:
    ids = await seed_cit_rules(session_factory, with_rules=False)
    await seed(session_factory, SEED)
    assert await drift(session_factory, 2026) == []

    async with session_factory() as session:
        version = LegalDocumentVersion(document_id=ids["doc_113"], version_no=2, minio_key="test/113/2",
                                       review_status="published")
        session.add(version)
        await session.flush()
        await session.execute(update(LegalDocument).where(LegalDocument.id == ids["doc_113"])
                              .values(active_version_id=version.id))
        await session.commit()
    rows = await drift(session_factory, 2026)
    by_key = {row["rule_key"]: row for row in rows}
    assert "cit.rate.tier_15" in by_key
    assert "cit.exclusion.related_party" not in by_key
    assert by_key["cit.rate.tier_15"]["problems"] == ["source_version_changed"]
    assert set(by_key["cit.rate.tier_15"]) == {"rule_key", "period_from", "status", "problems"}
    assert await count(session_factory, CalculatorRuleAudit) == N


@pytest.mark.integration
async def test_seed_stops_on_overlap_with_a_stored_rule_of_another_period(session_factory) -> None:
    ids = await seed_cit_rules(session_factory, with_rules=False)
    async with session_factory() as session:
        session.add(CalculatorRule(
            rule_key="cit.rate.standard", value=Decimal("0.22"), unit="rate", conditions={}, period_from=2020,
            legal_document_id=ids["doc_113"], verified_version_id=ids["version_113"], verified_relation_ids=[],
            structure_path="Điều 10", chunk_id=ids["chunk_113_Điều 10"], source_quote="x", status="active"))
        await session.commit()
    report = await seed(session_factory, SEED)
    assert report.exit_code == 1
    assert "rule_overlap" in report.message
    assert await count(session_factory, CalculatorRule) == 1
    assert await count(session_factory, CalculatorRuleAudit) == 0


@pytest.mark.integration
async def test_seed_stops_on_a_duplicate_spec_in_the_file(session_factory, tmp_path) -> None:
    await seed_cit_rules(session_factory, with_rules=False)
    data = json.loads(SEED.read_text(encoding="utf-8"))
    data["rules"].append(data["rules"][0])
    path = tmp_path / "seed.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    report = await seed(session_factory, path)
    assert report.exit_code == 1
    assert await count(session_factory, CalculatorRule) == 0


@pytest.mark.integration
async def test_dry_run_with_a_stop_exits_1_and_writes_nothing(session_factory, tmp_path) -> None:
    await seed_cit_rules(session_factory, with_rules=False)
    data = json.loads(SEED.read_text(encoding="utf-8"))
    data["rules"][0]["unit"] = "percent"
    path = tmp_path / "seed.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    report = await seed(session_factory, path, dry_run=True)
    assert report.exit_code == 1
    assert "unit" in report.message
    assert await count(session_factory, CalculatorRule) == 0


@pytest.mark.integration
async def test_a_failing_create_reports_the_partial_run(session_factory, monkeypatch) -> None:
    from app.modules.calculators.application.rules_admin import CalculatorRulesService
    from app.shared.errors import Conflict

    await seed_cit_rules(session_factory, with_rules=False)
    original = CalculatorRulesService.create
    calls = []

    async def flaky(self, actor, payload):
        calls.append(payload.rule_key)
        if len(calls) == 3:
            raise Conflict("boom", code="rule_overlap")
        return await original(self, actor, payload)

    monkeypatch.setattr(CalculatorRulesService, "create", flaky)
    report = await seed(session_factory, SEED)
    assert report.exit_code == 1
    assert "cit.rate.tier_17 rule_overlap: boom" in report.message
    assert "partial: 2 created" in report.message
    assert len(report.created) == 2
    assert await count(session_factory, CalculatorRule) == 2


@pytest.mark.integration
@pytest.mark.parametrize(
    ("index", "changes"),
    [
        (1, {"value": "0.16"}),                                                  # 16% is not in the tier quote
        (2, {"conditions": {"revenue_min_exclusive": "3000000000", "revenue_max": "60000000000",
                            "revenue_period": "prior_year", "not_for": ["related_party"]}}),
        (3, {"value": "0.20"}),                                                  # a none-unit key with a value
        (5, {"unit": "rate"}),                                                   # a non-rate key with unit rate
    ],
)
async def test_seed_dry_pass_checks_value_unit_and_thresholds(session_factory, tmp_path, index, changes) -> None:
    await seed_cit_rules(session_factory, with_rules=False)
    data = json.loads(SEED.read_text(encoding="utf-8"))
    data["rules"][index].update(changes)
    path = tmp_path / "seed.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    report = await seed(session_factory, path)
    assert report.exit_code == 1
    assert data["rules"][index]["rule_key"] in report.message and "invalid_input" in report.message
    assert await count(session_factory, CalculatorRule) == 0
