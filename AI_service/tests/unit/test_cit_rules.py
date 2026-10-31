from decimal import Decimal

import pytest

from app.modules.calculators.domain.cit import evaluate_cit, period_year
from app.modules.calculators.domain.flags import read_flag
from tests.unit.cit_rule_fixtures import fact, row_id, rules

NOT_RELATED = fact("related_party", "không phải công ty con, không có quan hệ liên kết")
NO_INCENTIVE = fact("incentive", "không thuộc diện ưu đãi")


def base(revenue="Tổng doanh thu năm 2025 là 2,5 tỷ đồng", income="thu nhập tính thuế 500 triệu đồng",
         income_period="năm 2026", extra=()):
    facts = [fact("revenue", revenue, "năm 2025"), NOT_RELATED, NO_INCENTIVE, *extra]
    if income is not None:
        facts.append(fact("taxable_income", income, income_period))
    return facts


def test_acceptance_case_15_percent():
    result = evaluate_cit(base(), 2026, rules())
    assert (result.status, result.rate, result.amount) == ("computed", Decimal("0.15"), Decimal(75_000_000))
    assert [s.label for s in result.steps] == ["Xác định thuế suất", "Điều kiện loại trừ", "Tính số thuế"]
    assert result.steps[-1].substituted == "500.000.000 đồng × 15%"
    assert result.steps[-1].result == "75.000.000 đồng"
    assert result.rule_ids == [row_id("cit.revenue_basis.prior_year"), row_id("cit.rate.tier_15"),
                               row_id("cit.exclusion.related_party"), row_id("cit.formula.taxable_income_times_rate")]
    assert result.warnings == []


@pytest.mark.parametrize(
    ("revenue", "rate"),
    [
        ("doanh thu năm 2025 là 3 tỷ đồng", "0.15"),                 # exactly the threshold
        ("doanh thu năm 2025 là 3.000.000.001 đồng", "0.17"),        # one đồng above
        ("doanh thu năm 2025 là 50 tỷ đồng", "0.17"),
        ("doanh thu năm 2025 là 50.000.000.001 đồng", "0.20"),
        ("doanh thu năm 2025 dưới 3 tỷ", "0.15"),
        ("doanh thu năm 2025 trên 50 tỷ", "0.20"),
    ],
)
def test_tiers(revenue, rate):
    assert evaluate_cit(base(revenue=revenue), 2026, rules()).rate == Decimal(rate)


def test_standard_rate_does_not_need_related_party():
    facts = [fact("revenue", "doanh thu năm 2025 là 60 tỷ", "năm 2025"),
             fact("taxable_income", "thu nhập tính thuế 1 tỷ", "năm 2026")]
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.amount) == ("computed", Decimal(200_000_000))
    assert "related_party" not in result.missing_fields


def test_odd_amount_rounds_half_up():
    result = evaluate_cit(base(revenue="doanh thu năm 2025 là 10 tỷ", income="1.234.567.890 đồng"), 2026, rules())
    assert result.amount == Decimal(209_876_541)  # 1.234.567.890 × 17% = 209.876.541,3


@pytest.mark.parametrize(
    ("facts", "missing"),
    [
        (base(income=None), ["taxable_income"]),
        ([fact("revenue", "doanh thu năm 2026 là 2 tỷ", "năm 2026"), NOT_RELATED,
          fact("taxable_income", "500 triệu", "năm 2026")], ["revenue"]),
        ([fact("revenue", "doanh thu năm 2025 là 2 tỷ", "năm 2025"),
          fact("taxable_income", "500 triệu", "năm 2026")], ["related_party"]),
        (base(revenue="doanh thu năm 2025 khoảng 3 tỷ"), ["revenue"]),
        (base(revenue="doanh thu năm 2025 trên 3 tỷ"), ["revenue"]),
        (base(income="hơn 500 triệu"), ["taxable_income"]),
        (base(income="2 tỷ rưỡi"), ["taxable_income"]),
    ],
)
def test_missing_inputs(facts, missing):
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.missing_fields, result.amount) == ("missing_inputs", missing, None)


def test_missing_income_still_reports_rate():
    assert evaluate_cit(base(income=None), 2026, rules()).rate == Decimal("0.15")


def test_conflicting_revenue_is_unknown_and_superseded_is_ignored():
    conflicting = base(extra=[fact("revenue", "doanh thu năm 2025 là 4 tỷ", "năm 2025")])
    assert evaluate_cit(conflicting, 2026, rules()).missing_fields == ["revenue"]
    replaced = base(extra=[fact("revenue", "doanh thu năm 2025 là 4 tỷ", "năm 2025", superseded=True)])
    assert evaluate_cit(replaced, 2026, rules()).rate == Decimal("0.15")


@pytest.mark.parametrize(
    ("extra", "reason"),
    [
        ([fact("related_party", "là công ty con của tập đoàn X")], "related_party_condition"),
        ([fact("incentive", "được hưởng ưu đãi thuế")], "incentive_claimed"),
        ([fact("new_business", "công ty mới thành lập năm 2025")], "new_business"),
    ],
)
def test_needs_expert(extra, reason):
    facts = [f for f in base() if f["field"] not in {e["field"] for e in extra}] + extra
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.rate, result.amount) == ("needs_expert", None, None)
    assert reason in result.expert_reasons


def test_layer_a_problem_blocks_the_number():
    result = evaluate_cit(base(), 2026, rules({"cit.rate.tier_15": ("source_version_changed",)}))
    assert (result.status, result.expert_reasons, result.amount) == ("needs_expert", ["source_version_changed"], None)


def test_no_rule_for_period():
    assert evaluate_cit(base(), 2024, rules()).expert_reasons == ["no_rule_for_period"]


def test_loss_hypothetical_approximate_and_incentive_warning():
    loss = evaluate_cit(base(income="lỗ 200 triệu"), 2026, rules())
    assert (loss.status, loss.amount, loss.warnings) == ("computed", Decimal(0), ["loss_no_tax"])
    negative = evaluate_cit(base(income="0 đồng"), 2026, rules())
    assert (negative.status, negative.amount, negative.warnings) == ("computed", Decimal(0), ["loss_no_tax"])
    hypo = evaluate_cit(
        [fact("revenue", "doanh thu năm 2025 là 2,5 tỷ", "năm 2025"), NOT_RELATED, NO_INCENTIVE,
         fact("taxable_income", "nếu thu nhập tính thuế là 800 triệu", "năm 2026", assertion="hypothetical")],
        2026, rules())
    assert (hypo.basis, hypo.amount) == ("hypothetical", Decimal(120_000_000))
    approx = evaluate_cit(base(income="khoảng 500 triệu"), 2026, rules())
    assert approx.warnings == ["approximate_input"]
    silent = evaluate_cit([f for f in base() if f["field"] != "incentive"], 2026, rules())
    assert silent.warnings == ["incentives_not_considered"]


@pytest.mark.parametrize(
    ("text", "year"),
    [("năm 2025", 2025), ("2026", 2026), (None, None), ("năm 2024 và 2025", None), ("kỳ này", None)],
)
def test_period_year(text, year):
    assert period_year(text) == year


@pytest.mark.parametrize(
    ("field", "quote", "value"),
    [
        ("related_party", "không phải công ty con, không có quan hệ liên kết", False),
        ("related_party", "là công ty con của công ty mẹ ở Singapore", True),
        ("related_party", "không phải công ty con nhưng có quan hệ liên kết với công ty B", None),
        ("related_party", "kinh doanh siêu thị", None),
        ("incentive", "không thuộc diện ưu đãi", False),
        ("new_business", "hoạt động chưa đủ 12 tháng", True),
    ],
)
def test_read_flag(field, quote, value):
    assert read_flag(fact(field, quote)) is value


def test_explicit_flag_value_wins():
    assert read_flag(fact("related_party", "là công ty con", value=False)) is False


# ---- fix round 1
@pytest.mark.parametrize(
    ("field", "quote", "value"),
    [
        # allow-list (addendum Task 1): a negator in the clause and unknown words ("lớn", "X") -> unclear, not True
        ("related_party", "doanh nghiệp không lớn là công ty con của X", None),
        ("related_party", "không rõ có phải công ty con không", None),
        ("incentive", "không biết có được ưu đãi không", None),
        ("incentive", "có được ưu đãi không?", None),
        ("incentive", "chưa rõ ưu đãi", None),
        ("new_business", "hoạt động không dưới 12 tháng", None),  # allow-list: "hoạt động" is not a flag word
        # fix round 1 ruling 5: denying only "công ty con" does not rule out a liên kết relation -> ask
        ("related_party", "Không phải Công ty con", None),
        ("related_party", "chưa từng là công ty con", None),
        ("related_party", "Không phải Công ty con, không có liên kết", False),
        ("related_party", "chưa từng có quan hệ liên kết", False),
    ],
)
def test_read_flag_negation_is_local(field, quote, value):
    assert read_flag(fact(field, quote)) is value


def test_unreadable_keyword_fact_makes_flag_unknown():
    mixed = fact("related_party", "không phải công ty con nhưng có quan hệ liên kết với công ty B")
    facts = [f for f in base() if f["field"] != "related_party"] + [NOT_RELATED, mixed]
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.missing_fields, result.rate) == ("missing_inputs", ["related_party"], None)


def test_loss_word_must_precede_the_amount():
    # allow-list (addendum Task 1): nothing but currency/"năm <year>" may follow the amount, so a carry-forward
    # phrase after it is now a refusal
    carried = evaluate_cit(base(income="thu nhập tính thuế 500 triệu sau khi chuyển lỗ"), 2026, rules())
    assert (carried.status, carried.amount) == ("missing_inputs", None)
    loss = evaluate_cit(base(income="lỗ 200 triệu"), 2026, rules())
    assert (loss.amount, loss.warnings) == (Decimal(0), ["loss_no_tax"])
    assert loss.steps[-1].substituted == "lỗ (thu nhập tính thuế ≤ 0)"
    assert loss.steps[-1].result == "0 đồng"


def test_bounded_revenue_warns_and_zero_revenue_fits_lowest_tier():
    assert evaluate_cit(base(revenue="doanh thu năm 2025 dưới 3 tỷ"), 2026, rules()).warnings == ["approximate_input"]
    assert evaluate_cit(base(revenue="doanh thu năm 2025 là 0 đồng"), 2026, rules()).rate == Decimal("0.15")


def test_standard_only_above_largest_max():
    # "trên 3 tỷ" straddles tier_17 and standard: still missing
    assert evaluate_cit(base(revenue="doanh thu năm 2025 trên 3 tỷ"), 2026, rules()).missing_fields == ["revenue"]


def test_any_true_incentive_or_new_business_needs_expert():
    facts = base(extra=[fact("incentive", "được miễn thuế 2 năm")])
    result = evaluate_cit(facts, 2026, rules())
    assert result.status == "needs_expert" and "incentive_claimed" in result.expert_reasons
    facts = base(extra=[fact("new_business", "không phải mới thành lập"), fact("new_business", "mới thành lập")])
    assert "new_business" in evaluate_cit(facts, 2026, rules()).expert_reasons


def test_related_party_expert_cites_exclusion_row():
    facts = [f for f in base() if f["field"] != "related_party"] + [fact("related_party", "là công ty con")]
    result = evaluate_cit(facts, 2026, rules())
    assert row_id("cit.exclusion.related_party") in result.rule_ids
    assert len(result.legal_basis) == len(result.rule_ids)


# ---- fix round 2
@pytest.mark.parametrize(
    ("field", "quote"),
    [
        ("related_party", "không thuộc diện có quan hệ liên kết"),
        ("related_party", "không có bất kỳ quan hệ liên kết nào"),
        ("incentive", "doanh nghiệp không thuộc diện được hưởng ưu đãi thuế"),
        ("new_business", "không phải mới thành lập"),
    ],
)
def test_read_flag_plain_no_answers(field, quote):
    assert read_flag(fact(field, quote)) is False


@pytest.mark.parametrize(
    ("field", "quote"),
    [
        # allow-list (addendum Task 1): only connectors may stand between the negator and the subject phrase
        ("related_party", "Công ty không phải là doanh nghiệp có quan hệ liên kết"),
        ("new_business", "không phải doanh nghiệp mới thành lập"),
    ],
)
def test_read_flag_noun_between_negator_and_subject_is_unclear(field, quote):
    assert read_flag(fact(field, quote)) is None


@pytest.mark.parametrize(
    ("income", "amount", "missing"),
    [
        # final review C1: only bị/là/khoảng/":"/"-" may stand between the loss word and the amount; refusing is safe
        ("lỗ trước thuế là 200 triệu", None, ["taxable_income"]),
        ("lỗ 200 triệu", Decimal(0), None),
        # allow-list (addendum Task 1): words after the amount -> refusal
        ("500 triệu sau khi chuyển lỗ", None, ["taxable_income"]),
        ("500 triệu sau khi bù lỗ các năm trước", None, ["taxable_income"]),
        ("200 triệu đồng bị lỗ", None, ["taxable_income"]),
    ],
)
def test_loss_word_position(income, amount, missing):
    result = evaluate_cit(base(income=income), 2026, rules())
    assert result.amount == amount
    if missing:
        assert (result.status, result.missing_fields) == ("missing_inputs", missing)
    if amount == 0:
        assert result.warnings == ["loss_no_tax"]


def test_warnings_come_in_canonical_order():
    facts = [fact("revenue", "doanh thu năm 2025 là 2 tỷ", "năm 2025"), NOT_RELATED,
             fact("taxable_income", "khoảng 500 triệu", "năm 2026")]
    result = evaluate_cit(facts, 2026, rules())
    assert result.warnings == ["approximate_input", "incentives_not_considered"]


# ---- addendum Task 2: explicit lower bound of the standard rate
def _edited(drop=(), conditions=None):
    """The fixture rules without the dropped keys and with replaced conditions ({rule_key: conditions})."""
    from dataclasses import replace

    conditions = conditions or {}
    return [replace(r, conditions=conditions.get(r.rule_key, r.conditions)) for r in rules() if r.rule_key not in drop]


def _revenue_facts(text):
    return base(revenue=f"doanh thu năm 2025 là {text}")


TIER_17_40 = {"cit.rate.tier_17": {"revenue_min_exclusive": "3000000000", "revenue_max": "40000000000",
                                   "revenue_period": "prior_year", "not_for": ["related_party"]}}


@pytest.mark.parametrize("amount", ["10 tỷ", "50 tỷ", "60 tỷ", "2 tỷ"])
def test_top_tier_retired_is_no_rule_for_period(amount):
    result = evaluate_cit(_revenue_facts(amount), 2026, _edited(drop=("cit.rate.tier_17",)))
    assert (result.status, result.expert_reasons, result.amount) == ("needs_expert", ["no_rule_for_period"], None)


@pytest.mark.parametrize("amount", ["45 tỷ", "2 tỷ", "60 tỷ"])
def test_top_tier_lowered_is_no_rule_for_period(amount):
    result = evaluate_cit(_revenue_facts(amount), 2026, _edited(conditions=TIER_17_40))
    assert (result.status, result.expert_reasons, result.amount) == ("needs_expert", ["no_rule_for_period"], None)


def test_standard_without_its_bound_is_no_rule_for_period():
    result = evaluate_cit(_revenue_facts("60 tỷ"), 2026, _edited(conditions={"cit.rate.standard": {}}))
    assert result.expert_reasons == ["no_rule_for_period"]


def test_standard_bound_equal_to_top_tier_still_computes():
    result = evaluate_cit(_revenue_facts("60 tỷ"), 2026, rules())
    assert (result.status, result.rate) == ("computed", Decimal("0.20"))


# ---- addendum Task 2 rulings: unreadable incentive / new_business facts, connector phrases
@pytest.mark.parametrize("quote", ["không đủ 12 tháng", "hoạt động được 6 tháng", "công ty rất lớn"])
def test_unreadable_new_business_fact_needs_expert(quote):
    result = evaluate_cit(base(extra=[fact("new_business", quote)]), 2026, rules())
    assert (result.status, result.amount) == ("needs_expert", None)
    assert "new_business" in result.expert_reasons


@pytest.mark.parametrize("quote", ["khoảng 2 năm nay", "đang xin"])
def test_unreadable_incentive_fact_needs_expert(quote):
    facts = [f for f in base() if f["field"] != "incentive"] + [fact("incentive", quote)]
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, "incentive_claimed" in result.expert_reasons) == ("needs_expert", True)


def test_new_business_plain_no_still_computes():
    result = evaluate_cit(base(extra=[fact("new_business", "không phải mới thành lập")]), 2026, rules())
    assert (result.status, result.amount) == ("computed", Decimal(75_000_000))


@pytest.mark.parametrize(
    "quote",
    [
        "không có bất liên kết",
        "không có kỳ liên kết",
        "không có bất kỳ quan hệ liên kết nào nào",
        "không có quan hệ liên kết nào nào",
    ],
)
def test_broken_connector_phrase_or_repeated_trailing_is_unclear(quote):
    assert read_flag(fact("related_party", quote)) is None


def test_whole_connector_phrases_still_read_false():
    assert read_flag(fact("related_party", "không có bất kỳ quan hệ liên kết nào")) is False
    assert read_flag(fact("incentive", "không thuộc diện được hưởng ưu đãi")) is False


# ---- addendum final fix wave: every row is validated at compute time
def _with(key, conditions):
    from dataclasses import replace

    return [replace(r, conditions=conditions) if r.rule_key == key else r for r in rules()]


BAD_ROWS = [
    ("cit.rate.standard", {"revenue_min_exclusive": "50000000000", "revenue_max": "60000000000"}),
    ("cit.rate.standard", {"revenue_min_exclusive": "nhiều"}),
    ("cit.rate.tier_15", {"revenue_max": "0", "revenue_period": "prior_year", "not_for": ["related_party"]}),
    ("cit.rate.tier_15", {"revenue_max": "-1", "revenue_period": "prior_year", "not_for": ["related_party"]}),
    ("cit.rate.tier_15", {"revenue_max": "abc", "revenue_period": "prior_year", "not_for": ["related_party"]}),
    ("cit.formula.taxable_income_times_rate", {"revenue_max": "1"}),
]


@pytest.mark.parametrize(("key", "conditions"), BAD_ROWS)
def test_malformed_rule_row_is_no_rule_for_period(key, conditions):
    result = evaluate_cit(base(), 2026, _with(key, conditions))
    assert (result.status, result.expert_reasons, result.amount) == ("needs_expert", ["no_rule_for_period"], None)


def test_first_tier_with_zero_max_is_refused_by_the_guard_alone():
    """tier_15 (0, 0] and tier_17 (0, 50 tỷ]: contiguity holds, so only the first-tier guard can refuse."""
    edited = _edited(conditions={
        "cit.rate.tier_15": {"revenue_max": "0", "revenue_period": "prior_year", "not_for": ["related_party"]},
        "cit.rate.tier_17": {"revenue_min_exclusive": "0", "revenue_max": "50000000000",
                             "revenue_period": "prior_year", "not_for": ["related_party"]},
    })
    result = evaluate_cit(_revenue_facts("2 tỷ"), 2026, edited)
    assert (result.status, result.expert_reasons, result.amount) == ("needs_expert", ["no_rule_for_period"], None)


@pytest.mark.parametrize("not_for", [[], None])
def test_tier_without_related_party_exclusion_is_no_rule_for_period(not_for):
    conditions = {"revenue_max": "3000000000", "revenue_period": "prior_year"}
    if not_for is not None:
        conditions["not_for"] = not_for
    result = evaluate_cit(base(), 2026, _with("cit.rate.tier_15", conditions))
    assert (result.status, result.expert_reasons, result.amount) == ("needs_expert", ["no_rule_for_period"], None)
