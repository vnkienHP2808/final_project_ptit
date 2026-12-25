"""In-memory CIT rule rows mirroring app/data/calculator_rules.cit.v1.json, for pure unit tests."""

import json
from decimal import Decimal
from pathlib import Path

from app.modules.calculators.domain.rules import RuleRow
from app.shared.calculation import CitFact, LegalBasis

SEED = Path(__file__).resolve().parents[2] / "app" / "data" / "calculator_rules.cit.v1.json"
FALLBACK = [
    {"rule_key": "cit.rate.standard", "value": "0.20", "unit": "rate",
     "conditions": {"revenue_min_exclusive": "50000000000"}},
    {"rule_key": "cit.rate.tier_15", "value": "0.15", "unit": "rate",
     "conditions": {"revenue_max": "3000000000", "revenue_period": "prior_year", "not_for": ["related_party"]}},
    {"rule_key": "cit.rate.tier_17", "value": "0.17", "unit": "rate",
     "conditions": {"revenue_min_exclusive": "3000000000", "revenue_max": "50000000000",
                    "revenue_period": "prior_year", "not_for": ["related_party"]}},
    {"rule_key": "cit.revenue_basis.prior_year", "value": None, "unit": "none", "conditions": {}},
    {"rule_key": "cit.exclusion.related_party", "value": None, "unit": "none", "conditions": {}},
    {"rule_key": "cit.formula.taxable_income_times_rate", "value": None, "unit": "none", "conditions": {}},
]


def _specs() -> list[dict]:
    if SEED.exists():  # Task 7 adds the seed file; until then the fallback mirrors it
        return json.loads(SEED.read_text(encoding="utf-8"))["rules"]
    return FALLBACK


def row_id(rule_key: str) -> str:
    """The fixture's RuleRow.id of a key; distinct from the key so tests see that rule_ids carry ids (spec 4.1)."""
    return "row:" + rule_key


def rules(problems: dict[str, tuple[str, ...]] | None = None, period_from: int = 2025) -> list[RuleRow]:
    problems = problems or {}
    return [
        RuleRow(
            id=row_id(spec["rule_key"]), rule_key=spec["rule_key"],
            value=Decimal(spec["value"]) if spec["value"] is not None else None, unit=spec["unit"],
            conditions=spec["conditions"], period_from=period_from, period_to=None,
            basis=LegalBasis("doc", spec.get("document_number", "113/VBHN-VPQH"),
                             spec.get("structure_path", "Điều 10"), "chunk-" + spec["rule_key"],
                             spec.get("source_quote", "quote")),
            problems=problems.get(spec["rule_key"], ()),
        )
        for spec in _specs()
    ]


_counter = iter(range(1, 10_000))


def fact(field, quote, period=None, assertion="reported", fact_id=None, superseded=False, **extra) -> CitFact:
    item: CitFact = {"fact_id": fact_id or f"F{next(_counter)}", "field": field, "period": period,
                     "assertion": assertion, "quote": quote, "superseded": superseded}
    item.update(extra)
    return item
