from datetime import date
from decimal import Decimal
from types import SimpleNamespace as NS

import pytest

from app.infrastructure.persistence.calculator_rule_repository import layer_a_problems
from app.modules.calculators.application.service import CitCalculator
from app.shared.calculation import CalculatorUnavailable
from tests.unit.cit_rule_fixtures import rules
from tests.unit.test_cit_rules import base


class FakeSource:
    def __init__(self, rows=None, error=None):
        self.rows, self.error, self.calls = rows, error, []

    async def snapshot(self, tax_type, tax_year):
        self.calls.append((tax_type, tax_year))
        if self.error:
            raise self.error
        return self.rows


async def test_compute_uses_snapshot_rows():
    source = FakeSource(rules())
    result = await CitCalculator(source).compute(base(), 2026)
    assert (result.status, result.amount) == ("computed", Decimal(75_000_000))
    assert source.calls == [("CIT", 2026)]


async def test_source_error_becomes_unavailable():
    with pytest.raises(CalculatorUnavailable):
        await CitCalculator(FakeSource(error=RuntimeError("db down"))).compute(base(), 2026)


async def test_value_error_is_not_swallowed():
    with pytest.raises(ValueError):
        await CitCalculator(FakeSource(error=ValueError("bug"))).compute(base(), 2026)


def parts(rule_status="active", doc_status="active", active="v1", verified="v1", doc_to=None,
          chunk_status="active", chunk_to=None):
    return (NS(status=rule_status, verified_version_id=verified, verified_relation_ids=["r1"]),
            NS(status=doc_status, active_version_id=active, effective_to=doc_to),
            NS(status=chunk_status, effective_to=chunk_to))


@pytest.mark.parametrize(
    ("kwargs", "incoming", "expected"),
    [
        ({}, set(), ()),
        ({}, {"r1"}, ()),
        ({"rule_status": "needs_reverification"}, set(), ("rule_needs_reverification",)),
        ({"doc_status": "superseded"}, set(), ("source_version_changed",)),
        ({"active": "v2"}, set(), ("source_version_changed",)),
        ({"doc_to": date(2026, 6, 30)}, set(), ("source_not_effective",)),
        ({"doc_to": date(2026, 12, 31)}, set(), ("source_not_effective",)),
        ({"doc_to": date(2027, 1, 1)}, set(), ()),
        ({"chunk_status": "superseded"}, set(), ("source_not_effective",)),
        ({"chunk_to": date(2026, 3, 1)}, set(), ("source_not_effective",)),
        ({}, {"r1", "r2"}, ("source_relation_added",)),
        ({"rule_status": "needs_reverification", "active": "v2", "doc_to": date(2026, 1, 1)}, {"r9"},
         ("rule_needs_reverification", "source_version_changed", "source_not_effective", "source_relation_added")),
    ],
)
def test_layer_a_problems(kwargs, incoming, expected):
    rule, document, chunk = parts(**kwargs)
    assert layer_a_problems(rule, document, chunk, incoming, 2026) == expected
