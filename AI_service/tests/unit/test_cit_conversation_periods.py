"""Conversation reading of periods (plan 2026-11-12-cit-calculator-chat-phase2): relative years, "per year"
figures, quarters never read as a year, and the conditional tier rate. Without current_year nothing changes."""

from decimal import Decimal

import pytest

from app.modules.calculators.domain.cit import evaluate_cit
from app.modules.calculators.domain.quotes import read_amount
from app.shared.periods import part_of_year, period_year, undated
from tests.unit.cit_rule_fixtures import fact, rules
from tests.unit.test_cit_rules import NO_INCENTIVE, NOT_RELATED, base


# ---------------------------------------------------------------- app.shared.periods
@pytest.mark.parametrize("period, current, tax, year", [
    ("năm 2025", None, None, 2025), ("2025", None, None, 2025), ("Năm  2025", 2026, 2026, 2025),
    ("năm trước", 2026, 2026, 2025), ("Năm ngoái", 2026, 2026, 2025), ("năm nay", 2026, 2026, 2026),
    ("năm ngoái", 2026, 2027, 2025), ("năm nay", 2026, 2027, 2026),
    ("năm trước", 2026, 2027, None),   # the year before now (2025) or before 2027 (2026): not read
    ("năm trước", None, None, None), ("năm nay", None, None, None),
    ("quý 3 năm 2026", 2026, 2026, None), ("Quý 3", 2026, 2026, None), ("6 tháng đầu năm 2026", None, None, None),
    ("tháng 7 năm nay", 2026, 2026, None), ("năm 2025 và 2026", None, None, None), ("năm", 2026, 2026, None),
])
def test_period_year(period, current, tax, year):
    assert period_year(period, current, tax) == year


def test_undated_and_part_of_year():
    assert all(undated(p) for p in (None, "", "  ", "năm", "Hằng năm", "mỗi năm"))
    assert not any(undated(p) for p in ("năm 2025", "năm trước", "quý 3"))
    assert part_of_year("quý 3 (tháng 7, tháng 8, tháng 9)") and not part_of_year("năm 2026")


# ---------------------------------------------------------------- quotes.read_amount
LAST_YEAR = "Doanh thu năm trước của công ty là 30 tỷ đồng"   # accounting_multiturn turn 06, live 12/11
PER_YEAR = "Doanh thu năm của doanh nghiệp khoảng 5 tỷ"       # feedback turn 3, live 12/11


@pytest.mark.parametrize("quote", [LAST_YEAR, PER_YEAR, "doanh thu 2 tỷ năm nay", "doanh thu 5 tỷ mỗi năm"])
def test_strict_reading_is_unchanged_without_current_year(quote):
    assert read_amount(quote, "revenue") is None


def test_relative_year_is_read_in_conversation():
    amount = read_amount(LAST_YEAR, "revenue", 2026, 2026)
    assert (amount.value, amount.years) == (Decimal(30_000_000_000), frozenset({2025}))
    assert read_amount("doanh thu 2 tỷ năm nay", "revenue", 2026, 2027).years == frozenset({2026})
    assert read_amount("thu nhập tính thuế năm nay là 500 triệu", "taxable_income", 2026, 2026).years == {2026}


def test_unanchored_last_year_refuses():
    assert read_amount(LAST_YEAR, "revenue", 2026, 2027) is None


def test_per_year_figure_has_no_year():
    amount = read_amount(PER_YEAR, "revenue", 2026, 2026)
    assert (amount.value, amount.approximate, amount.years) == (Decimal(5_000_000_000), True, frozenset())
    assert read_amount("doanh thu mỗi năm 5 tỷ", "revenue", 2026, 2026).years == frozenset()


@pytest.mark.parametrize("quote", [
    "doanh thu năm năm 2 tỷ",                 # "năm năm" is also "five years"
    "doanh thu hằng năm 2 tỷ mỗi năm",        # two "per year" phrases
    "năm nay doanh thu tăng lên 55 tỷ",       # live 12/11: "tăng lên" is not understood
    "doanh thu quý 3 là 2 tỷ",                # a quarter is not a word of the vocabulary
    "doanh thu năm trước nữa là 2 tỷ",
    "doanh thu 5 tỷ mỗi năm",                 # app.shared.money.locate_vnd's own refusal of "mỗi" is kept
])
def test_conversation_reading_still_refuses(quote):
    assert read_amount(quote, "revenue", 2026, 2026) is None


# ---------------------------------------------------------------- evaluate_cit
def chat(facts, tax_year=2026, current_year=2026):
    return evaluate_cit(facts, tax_year, rules(), current_year)


def test_last_years_revenue_gives_the_rate_in_conversation():
    facts = [fact("revenue", LAST_YEAR, "năm trước"), NOT_RELATED, NO_INCENTIVE,
             fact("taxable_income", "thu nhập tính thuế năm nay là 1 tỷ", "năm nay")]
    result = chat(facts)
    assert (result.status, result.rate, result.amount) == ("computed", Decimal("0.17"), Decimal(170_000_000))
    assert result.inputs[0].period == 2025
    # without current_year (the API) the same facts are not read
    assert evaluate_cit(facts, 2026, rules()).missing_fields == ["taxable_income", "revenue"]


def test_this_years_hypothetical_revenue_is_not_the_prior_years():
    facts = [fact("revenue", LAST_YEAR, "năm trước"),
             fact("revenue", "năm nay doanh thu tăng lên 55 tỷ", "năm nay", "hypothetical"), NOT_RELATED, NO_INCENTIVE]
    result = chat(facts)
    assert (result.status, result.rate, result.missing_fields) == ("missing_inputs", Decimal("0.17"),
                                                                   ["taxable_income"])


def test_last_year_asked_about_another_year_refuses():
    facts = [fact("revenue", LAST_YEAR, "năm trước"), NOT_RELATED, NO_INCENTIVE,
             fact("taxable_income", "thu nhập tính thuế 1 tỷ", "năm 2027")]
    assert chat(facts, tax_year=2027).missing_fields == ["revenue"]


def test_undated_revenue_is_never_the_prior_years():
    result = chat([fact("revenue", PER_YEAR, "năm"), NOT_RELATED, NO_INCENTIVE])
    assert result.missing_fields == ["taxable_income", "revenue"] and result.rate is None


def test_per_year_income_counts_for_the_year_asked_only_in_conversation():
    facts = base(income="thu nhập tính thuế năm 500 triệu", income_period="năm")
    assert chat(facts).amount == Decimal(75_000_000)
    assert evaluate_cit(facts, 2026, rules()).missing_fields == ["taxable_income"]


@pytest.mark.parametrize("current_year", [None, 2026])
@pytest.mark.parametrize("period", ["quý 3 năm 2026", "quý 3", "6 tháng đầu năm 2026"])
def test_a_quarters_income_is_never_the_years(period, current_year):
    result = evaluate_cit(base(income="thu nhập tính thuế 200 triệu", income_period=period), 2026, rules(),
                          current_year)
    assert (result.status, result.amount, result.missing_fields) == ("missing_inputs", None, ["taxable_income"])


def test_tier_rate_is_conditional_while_related_party_is_unknown():
    facts = [f for f in base() if f["field"] != "related_party"]
    result = chat(facts)
    assert (result.status, result.rate, result.conditional_rate) == ("missing_inputs", None, Decimal("0.15"))
    assert result.missing_fields == ["related_party"]


def test_no_conditional_rate_when_known_or_not_a_tier():
    assert chat(base()).conditional_rate is None
    big = [fact("revenue", "Tổng doanh thu năm 2025 là 60 tỷ đồng", "năm 2025"), NO_INCENTIVE]
    result = chat(big)
    assert (result.rate, result.conditional_rate) == (Decimal("0.20"), None)
    expert = [f for f in base() if f["field"] != "related_party"] + [fact("incentive", "có ưu đãi thuế")]
    assert chat(expert).conditional_rate is None
