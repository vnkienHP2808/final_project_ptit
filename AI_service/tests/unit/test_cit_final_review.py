"""Final whole-branch review: Vietnamese readings that gave a confident wrong number must now refuse.

A refusal (missing_inputs / needs_expert / None) is always acceptable; a wrong rate or amount never is.
"""

from dataclasses import replace
from decimal import Decimal

import pytest

from app.modules.calculators.domain.cit import evaluate_cit
from app.modules.calculators.domain.flags import read_flag
from tests.unit.cit_rule_fixtures import fact, rules
from tests.unit.test_cit_rules import base

REFUSED = ("missing_inputs", "needs_expert")


def revenue_case(quote: str):
    return evaluate_cit(base(revenue=quote), 2026, rules())


def income_case(quote: str, period: str | None = "năm 2026"):
    return evaluate_cit(base(income=quote, income_period=period), 2026, rules())


# ---------------------------------------------------------------- C1: loss detection
@pytest.mark.parametrize(
    "income",
    [
        "Doanh nghiệp lỗ, thu nhập tính thuế 500 triệu",
        "không bị lỗ, thu nhập tính thuế 500 triệu",
        "lỗ kế toán nhưng TNTT 500 triệu",
        "năm trước lỗ, năm nay thu nhập tính thuế 500 triệu",
        "thu nhập tính thuế 500 triệu, không lỗ",
        "500 triệu bị lỗ",
        "không lỗ 500 triệu",
        "chưa bị lỗ 500 triệu",
        "lỗ trước thuế là 200 triệu",  # words other than bị/là/khoảng/:/- between: unknown now
    ],
)
def test_loss_word_not_directly_before_the_amount_is_unknown(income):
    result = income_case(income)
    assert (result.status, result.amount) == ("missing_inputs", None)
    assert "taxable_income" in result.missing_fields


@pytest.mark.parametrize("income", ["lỗ 200 triệu", "âm 200 triệu", "bị lỗ 200 triệu"])
def test_loss_directly_before_the_amount_is_zero_tax(income):
    result = income_case(income)
    assert (result.status, result.amount) == ("computed", Decimal(0))
    assert "loss_no_tax" in result.warnings


# allow-list (addendum Task 1): the loss word must sit right before the amount (no "là", ":", "-", qualifier between)
# and nothing but currency/"năm <year>" may follow the amount, so these now refuse
@pytest.mark.parametrize("income", ["lỗ là 200 triệu", "lỗ: 200 triệu", "lỗ - 200 triệu", "lỗ khoảng 200 triệu",
                                    "500 triệu sau khi chuyển lỗ", "500 triệu sau khi bù lỗ các năm trước",
                                    "thu nhập tính thuế 500 triệu sau khi chuyển lỗ"])
def test_loss_with_gap_or_carry_forward_phrase_refuses(income):
    result = income_case(income)
    assert (result.status, result.amount, result.missing_fields) == ("missing_inputs", None, ["taxable_income"])


def test_one_loss_fact_among_agreeing_facts_is_not_ignored():
    facts = base(extra=[fact("taxable_income", "lỗ 500 triệu", "năm 2026")])  # base has 500 triệu (profit)
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.amount) == ("missing_inputs", None)


# ---------------------------------------------------------------- C2: related party flag
@pytest.mark.parametrize(
    "quote",
    [
        "không chỉ có công ty con",
        "không phải công ty con mà là công ty liên kết",
        "không có công ty con nào ngoài một công ty liên kết",
        "không có công ty mẹ mà có công ty con",
        "không phải là không có công ty con",
        "không ai nói là không có công ty con",
        "không có công ty con nhưng mẹ là tập đoàn",
        "không có công ty con, nhưng mẹ là tập đoàn",
        "không có quan hệ liên kết, trừ một công ty con nhỏ",
    ],
)
def test_related_party_is_never_read_as_false(quote):
    assert read_flag(fact("related_party", quote)) is not False
    result = evaluate_cit([f for f in base() if f["field"] != "related_party"] + [fact("related_party", quote)],
                          2026, rules())
    assert result.status in REFUSED and result.amount is None


# fix round 1 ruling 5: a related_party False needs a denied "liên kết"
@pytest.mark.parametrize("quote", ["không có liên kết", "không có công ty con, không có công ty mẹ, không có liên kết"])
def test_every_occurrence_negated_is_still_false(quote):
    assert read_flag(fact("related_party", quote)) is False


# allow-list (addendum Task 1): "hay" / "hoặc" are not flag words, so these are unclear now (never False)
@pytest.mark.parametrize("quote", ["không có công ty con hay công ty mẹ", "không có công ty con hoặc liên kết"])
def test_unknown_conjunction_is_unclear(quote):
    assert read_flag(fact("related_party", quote)) is None


# ---------------------------------------------------------------- C3: money qualifiers through the calculator
@pytest.mark.parametrize(
    "revenue",
    [
        "ít nhất 50 tỷ", "tối thiểu 50 tỷ", "từ 50 tỷ",
        "50 tỷ trở lên", "3 tỷ trở lên", "3 tỷ hơn", "3 tỷ mấy", "hơn 3 tỷ một chút", "3 tỷ ngoài", "3 tỷ có lẻ",
        "3 tỷ lẻ", "3 tỷ (khoảng)", "3 tỷ đổ lại", "3 tỷ, hơn chút",
        "chừng 3 tỷ", "cỡ 3 tỷ", "độ 3 tỷ", "khoảng chừng 3 tỷ", "tầm 3 tỷ", "trên dưới 3 tỷ",
        "khoảng năm 2025 là 3 tỷ", "ít nhất cũng 2 tỷ",
        "10 tỷ USD", "10 tỷ đô", "10 tỷ $", "10 tỷ EUR", "10 tỷ yên", "10 tỷ nhân dân tệ", "USD 10 tỷ",
    ],
)
def test_qualified_or_foreign_revenue_never_computes(revenue):
    result = revenue_case(revenue)
    assert result.status in REFUSED and result.amount is None
    assert "revenue" in result.missing_fields


@pytest.mark.parametrize("income", ["500 triệu USD", "500 nghìn đô", "500 triệu trở lên", "500 triệu mấy"])
def test_qualified_or_foreign_income_never_computes(income):
    result = income_case(income)
    assert result.amount is None and "taxable_income" in result.missing_fields


def test_at_least_above_top_threshold_still_gives_standard():
    result = revenue_case("ít nhất 60 tỷ")
    assert (result.status, result.rate) == ("computed", Decimal("0.20"))
    assert result.steps[0].substituted.startswith("≥ ")


# ---------------------------------------------------------------- I1: tier gaps
def _without(key: str):
    return [r for r in rules() if r.rule_key != key]


def test_missing_lowest_tier_is_a_gap():
    result = evaluate_cit(base(revenue="doanh thu năm 2025 là 10 tỷ"), 2026, _without("cit.rate.tier_15"))
    assert (result.status, result.expert_reasons) == ("needs_expert", ["no_rule_for_period"])


def test_non_contiguous_tiers_are_a_gap():
    rows = [replace(r, conditions={**r.conditions, "revenue_min_exclusive": "4000000000"})
            if r.rule_key == "cit.rate.tier_17" else r for r in rules()]
    result = evaluate_cit(base(revenue="doanh thu năm 2025 là 10 tỷ"), 2026, rows)
    assert (result.status, result.expert_reasons) == ("needs_expert", ["no_rule_for_period"])


@pytest.mark.parametrize("revenue", ["doanh thu năm 2025 là 60 tỷ", "doanh thu năm 2025 là 2 tỷ"])
def test_problems_of_any_tier_count_when_a_rate_is_chosen(revenue):
    result = evaluate_cit(base(revenue=revenue), 2026, rules({"cit.rate.tier_17": ("source_version_changed",)}))
    assert (result.status, result.amount) == ("needs_expert", None)
    assert "source_version_changed" in result.expert_reasons


# ---------------------------------------------------------------- I2: null rate value
def test_rate_row_without_value_refuses_instead_of_asserting():
    rows = [replace(r, value=None) if r.rule_key == "cit.rate.tier_15" else r for r in rules()]
    result = evaluate_cit(base(), 2026, rows)
    assert (result.status, result.expert_reasons) == ("needs_expert", ["no_rule_for_period"])


# ---------------------------------------------------------------- I3: superseded_by
def test_superseded_by_counts_as_superseded():
    replaced = base(extra=[fact("revenue", "doanh thu năm 2025 là 40 tỷ", "năm 2025", superseded_by="F-new")])
    result = evaluate_cit(replaced, 2026, rules())
    assert (result.status, result.rate) == ("computed", Decimal("0.15"))
    replaced_income = base(income="thu nhập tính thuế 800 triệu",
                           extra=[fact("taxable_income", "500 triệu", "năm 2026", superseded_by="F9")])
    assert evaluate_cit(replaced_income, 2026, rules()).amount == Decimal(120_000_000)


# ---------------------------------------------------------------- I4: undated taxable income
@pytest.mark.parametrize("period", ["năm ngoái", "2025-2026", "năm 2025 và 2026", "kỳ này"])
def test_unreadable_income_period_is_not_used(period):
    result = income_case("thu nhập tính thuế 500 triệu", period)
    assert (result.status, result.missing_fields) == ("missing_inputs", ["taxable_income"])


@pytest.mark.parametrize("period", [None, "", "   "])
def test_undated_income_is_used(period):
    assert income_case("thu nhập tính thuế 500 triệu", period).amount == Decimal(75_000_000)


# ---------------------------------------------------------------- I5: one unreadable quote makes the field unknown
def test_unparsed_correction_makes_income_unknown():
    facts = base(income="500 triệu", extra=[fact("taxable_income", "à nhầm, 800tr", "năm 2026")])
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.missing_fields, result.amount) == ("missing_inputs", ["taxable_income"], None)


def test_unparsed_revenue_makes_revenue_unknown():
    facts = base(extra=[fact("revenue", "à không, doanh thu 4 tỷ rưỡi", "năm 2025")])
    assert evaluate_cit(facts, 2026, rules()).missing_fields == ["revenue"]


# ---------------------------------------------------------------- I6: rule_ids carry RuleRow.id
def test_rule_ids_are_row_ids_not_keys():
    rows = [replace(r, id=f"row-{i}") for i, r in enumerate(rules())]
    by_key = {r.rule_key: r.id for r in rows}
    result = evaluate_cit(base(), 2026, rows)
    assert result.status == "computed"
    assert result.rule_ids == [by_key["cit.revenue_basis.prior_year"], by_key["cit.rate.tier_15"],
                               by_key["cit.exclusion.related_party"], by_key["cit.formula.taxable_income_times_rate"]]
