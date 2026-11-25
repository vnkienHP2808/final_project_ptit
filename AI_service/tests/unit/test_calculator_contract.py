from decimal import Decimal

import pytest

from app.modules.calculators.domain.conditions import validate_conditions
from app.modules.calculators.domain.rules import RuleRow
from app.shared.calculation import CitResult, LegalBasis

BASIS = LegalBasis("d", "113/VBHN-VPQH", "Điều 10", "c", "Thuế suất 15%")


def test_tier_conditions_validate():
    c = validate_conditions("cit.rate.tier_15", {"revenue_max": "3000000000", "revenue_period": "prior_year",
                                                 "not_for": ["related_party"]})
    assert c.revenue_max == Decimal(3_000_000_000)


@pytest.mark.parametrize(
    ("key", "raw"),
    [
        ("cit.rate.tier_15", {"revenue_maxx": 1}),                                  # typo key
        ("cit.rate.tier_15", {"revenue_period": "prior_year"}),                     # tier without max
        ("cit.rate.tier_17", {"revenue_min_exclusive": 5, "revenue_max": 3, "revenue_period": "prior_year"}),
        ("cit.rate.standard", {"revenue_max": 1, "revenue_period": "prior_year"}),  # standard takes only the bound
        ("cit.rate.standard", {}),                                                  # standard without its bound
        ("cit.rate.standard", {"revenue_min_exclusive": 5, "revenue_period": "prior_year"}),
        ("cit.formula.taxable_income_times_rate", {"revenue_min_exclusive": 5}),    # other keys take none
        ("cit.rate.tier_15", {"revenue_max": 1, "revenue_period": "current_year"}),
    ],
)
def test_bad_conditions_are_refused(key, raw):
    with pytest.raises(ValueError):
        validate_conditions(key, raw)


@pytest.mark.parametrize("extra", [{"not_for": []}, {}])
def test_tier_without_related_party_exclusion_is_refused(extra):
    with pytest.raises(ValueError):
        validate_conditions("cit.rate.tier_17", {"revenue_min_exclusive": "3000000000", "revenue_max": "50000000000",
                                                 "revenue_period": "prior_year", **extra})


def test_seed_tiers_pass_validation():
    from tests.unit.cit_rule_fixtures import rules

    tiers = [r for r in rules() if r.rule_key.startswith("cit.rate.tier_")]
    assert len(tiers) == 2
    for r in tiers:
        assert validate_conditions(r.rule_key, r.conditions).not_for == ["related_party"]


def test_standard_condition_is_the_lower_bound_only():
    c = validate_conditions("cit.rate.standard", {"revenue_min_exclusive": "50000000000"})
    assert c.revenue_min_exclusive == Decimal(50_000_000_000)


def test_standard_bound_is_not_checked_against_its_own_quote():
    from app.modules.calculators.application.rules_admin import check_value_against_quote

    c = validate_conditions("cit.rate.standard", {"revenue_min_exclusive": "50000000000"})
    check_value_against_quote("cit.rate.standard", Decimal("0.20"), "rate", c,
                              "Thuế suất thuế thu nhập doanh nghiệp là 20%")


def test_tier_15_stretched_to_50_is_refused_by_its_own_quote():
    from app.modules.calculators.application.rules_admin import check_value_against_quote

    c = validate_conditions("cit.rate.tier_15", {"revenue_max": "50000000000", "revenue_period": "prior_year",
                                                 "not_for": ["related_party"]})
    with pytest.raises(ValueError):
        check_value_against_quote("cit.rate.tier_15", Decimal("0.15"), "rate", c,
                                  "Thuế suất 15% áp dụng đối với doanh nghiệp có tổng doanh thu năm "
                                  "không quá 03 tỷ đồng")


def test_rule_row_covers_periods():
    row = RuleRow("r", "cit.rate.standard", Decimal("0.2"), "rate", {}, 2025, 2026, BASIS)
    assert [row.covers(y) for y in (2024, 2025, 2026, 2027)] == [False, True, True, False]
    assert RuleRow("r", "k", None, "none", {}, 2025, None, BASIS).covers(2099)


def test_result_defaults_are_independent():
    a, b = CitResult("computed"), CitResult("computed")
    a.warnings.append("x")
    assert b.warnings == []
