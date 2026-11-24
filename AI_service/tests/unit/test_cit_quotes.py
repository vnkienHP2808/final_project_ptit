"""Allow-list quote reader (addendum Task 1): the calculator computes only when it understands every word.

A refusal (None / missing_inputs / needs_expert) is always acceptable; a wrong rate or amount never is.
"""

from decimal import Decimal

import pytest

from app.modules.calculators.domain.cit import evaluate_cit
from app.modules.calculators.domain.flags import read_flag
from app.modules.calculators.domain.quotes import QuoteAmount, read_amount
from tests.unit.cit_rule_fixtures import fact, rules
from tests.unit.test_cit_rules import base

REFUSED = ("missing_inputs", "needs_expert")


def exact(value: int) -> QuoteAmount:
    return QuoteAmount(Decimal(value), "exact", False, False)


def core(amount: QuoteAmount | None):
    """The reading without years/hypothetical (fix round 1 tests those separately)."""
    return None if amount is None else (amount.value, amount.bound, amount.approximate, amount.loss)


# ---------------------------------------------------------------- Review Focus 1: real chat quotes compute
@pytest.mark.parametrize(
    ("quote", "field", "value"),
    [
        ("Tổng doanh thu năm 2025 là 2,5 tỷ đồng", "revenue", 2_500_000_000),
        ("thu nhập tính thuế TNDN năm 2026 đã xác định là 500 triệu đồng", "taxable_income", 500_000_000),
        ("nếu thu nhập tính thuế là 800 triệu", "taxable_income", 800_000_000),
        ("500.000.000 đồng", "taxable_income", 500_000_000),
    ],
)
def test_real_chat_quotes_read(quote, field, value):
    assert core(read_amount(quote, field)) == core(exact(value))


def test_real_chat_quotes_compute_end_to_end():
    facts = [fact("revenue", "Tổng doanh thu năm 2025 là 2,5 tỷ đồng", "năm 2025"),
             fact("related_party", "không phải công ty con, không có quan hệ liên kết"),
             fact("incentive", "không thuộc diện ưu đãi"),
             fact("taxable_income", "thu nhập tính thuế TNDN năm 2026 đã xác định là 500 triệu đồng", "năm 2026")]
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.rate, result.amount) == ("computed", Decimal("0.15"), Decimal(75_000_000))


# ---------------------------------------------------------------- each vocabulary category accepted in place
@pytest.mark.parametrize(
    "quote",
    [
        "doanh thu của doanh nghiệp là 2 tỷ",            # field words
        "doanh thu của công ty là 2 tỷ",
        "doanh thu siêu thị 2 tỷ",
        "doanh thu cửa hàng bán lẻ đạt 2 tỷ",            # field words + verb
        "tổng doanh thu năm 2025 là 2 tỷ",               # period words
        "doanh thu kỳ 2025 là 2 tỷ",
        "doanh thu năm 2025 được 2 tỷ",                  # verbs / fillers
        "doanh thu đã xác định là 2 tỷ",
        "doanh thu có 2 tỷ",
        "nếu doanh thu là 2 tỷ",                         # hypothetical markers
        "giả sử doanh thu là 2 tỷ",
        "giả định doanh thu là 2 tỷ",
        "doanh thu 2 tỷ đồng",                           # currency
        "doanh thu 2 tỷ vnđ",
        "doanh thu 2 tỷ VND",
        "doanh thu 2.000.000.000 đ",
        "doanh thu 2 tỷ năm 2025",                       # năm <year> after the amount
        "Doanh thu năm 2025: 2 tỷ đồng.",                # separators
    ],
)
def test_vocabulary_category_accepted(quote):
    assert core(read_amount(quote, "revenue")) == core(exact(2_000_000_000))


@pytest.mark.parametrize(
    "quote",
    ["thu nhập tính thuế 500 triệu", "thu nhập tính thuế TNDN 500 triệu", "thu nhập tính thuế của công ty 500 triệu"],
)
def test_income_field_words_accepted(quote):
    assert core(read_amount(quote, "taxable_income")) == core(exact(500_000_000))


@pytest.mark.parametrize(
    ("quote", "bound", "approximate"),
    [
        ("doanh thu khoảng 2 tỷ", "exact", True),
        ("doanh thu xấp xỉ 2 tỷ", "exact", True),
        ("doanh thu gần 2 tỷ", "exact", True),
        ("doanh thu tầm 2 tỷ", "exact", True),
        ("doanh thu khoảng chừng 2 tỷ", "exact", True),
        ("doanh thu không quá 2 tỷ", "upper", False),
        ("doanh thu tối đa 2 tỷ", "upper", False),
        ("doanh thu dưới 2 tỷ", "upper_exclusive", False),
        ("doanh thu trên 2 tỷ", "lower", False),
        ("doanh thu hơn 2 tỷ", "lower", False),
        ("doanh thu ít nhất 2 tỷ", "lower_inclusive", False),
        ("doanh thu tối thiểu 2 tỷ", "lower_inclusive", False),
    ],
)
def test_qualifier_right_before_the_amount(quote, bound, approximate):
    assert core(read_amount(quote, "revenue")) == core(QuoteAmount(Decimal(2_000_000_000), bound, approximate, False))


@pytest.mark.parametrize(
    "quote",
    [
        "khoảng doanh thu 2 tỷ",            # qualifier one word away
        "doanh thu dưới là 2 tỷ",
        "doanh thu trên năm 2025 là 2 tỷ",
        "doanh thu khoảng là 2 tỷ",
        "doanh thu 2 tỷ khoảng",            # qualifier after the amount
        "trên dưới 2 tỷ",                   # two qualifiers
        "khoảng tầm 2 tỷ",
        "không quá khoảng 2 tỷ",
    ],
)
def test_misplaced_or_double_qualifier_refused(quote):
    assert read_amount(quote, "revenue") is None


@pytest.mark.parametrize(
    "quote",
    ["doanh thu năm 2025 là 2 tỷ đồng nhé", "doanh thu 2 tỷ năm", "doanh thu 2 tỷ năm nay",
     "doanh thu 2 tỷ 2025 2026", "doanh thu 2 tỷ, kỳ 2025", "doanh thu 12 là 2 tỷ", "", "doanh thu"],
)
def test_unknown_word_or_trailing_token_refused(quote):
    assert read_amount(quote, "revenue") is None


# ---------------------------------------------------------------- loss
@pytest.mark.parametrize("quote", ["lỗ 200 triệu", "âm 200 triệu", "bị lỗ 200 triệu", "thu nhập tính thuế lỗ 200 triệu",
                                   "thu nhập tính thuế bị âm 200 triệu"])
def test_loss_right_before_the_amount(quote):
    assert core(read_amount(quote, "taxable_income")) == core(QuoteAmount(Decimal(200_000_000), "exact", False, True))


@pytest.mark.parametrize("quote", ["lỗ 200 triệu", "doanh thu âm 200 triệu"])
def test_loss_is_not_a_revenue_word(quote):
    assert read_amount(quote, "revenue") is None


@pytest.mark.parametrize("quote", ["lỗ là 200 triệu", "lỗ: 200 triệu", "lỗ - 200 triệu", "lỗ khoảng 200 triệu",
                                   "bị 200 triệu", "lỗ lỗ 200 triệu", "500 triệu, năm ngoái lỗ", "200 triệu lỗ"])
def test_loss_elsewhere_refused(quote):
    assert read_amount(quote, "taxable_income") is None


def test_loss_computes_zero_tax():
    result = evaluate_cit(base(income="lỗ 200 triệu"), 2026, rules())
    assert (result.status, result.amount, result.warnings) == ("computed", Decimal(0), ["loss_no_tax"])


def test_profit_then_last_year_loss_refused():
    result = evaluate_cit(base(income="500 triệu, năm ngoái lỗ"), 2026, rules())
    assert (result.status, result.amount, result.missing_fields) == ("missing_inputs", None, ["taxable_income"])


# ---------------------------------------------------------------- bounds through the calculator
def test_below_three_billion_is_upper_exclusive_and_fits_tier_15():
    expected = QuoteAmount(Decimal(3_000_000_000), "upper_exclusive", False, False)
    assert core(read_amount("dưới 3 tỷ", "revenue")) == core(expected)
    result = evaluate_cit(base(revenue="dưới 3 tỷ"), 2026, rules())
    assert (result.status, result.rate, result.amount) == ("computed", Decimal("0.15"), Decimal(75_000_000))
    assert result.steps[0].substituted.startswith("< ")


def test_at_least_fifty_billion_straddles_and_refuses():
    result = evaluate_cit(base(revenue="ít nhất 50 tỷ"), 2026, rules())
    assert (result.status, result.rate, result.amount) == ("missing_inputs", None, None)
    assert result.missing_fields == ["revenue"]


# ---------------------------------------------------------------- Review Focus 2: re-review probes refuse
INCOME_PROBES = [
    "thu nhập tính thuế là 500 triệu, năm ngoái lỗ", "thu nhập tính thuế 500 triệu, năm trước bị lỗ",
    "TNTT 500 triệu, chẳng lỗ gì", "500 triệu, lỗ thì không", "thu nhập tính thuế 500 triệu, lỗ",
    "thu nhập tính thuế 500 triệu là lỗ", "chẳng lỗ 500 triệu", "chả bị lỗ 500 triệu", "không hề lỗ 500 triệu",
    "không phải lỗ 500 triệu", "đâu có lỗ 500 triệu", "hết lỗ 500 triệu", "thoát lỗ 500 triệu",
    "lỗ 200 triệu thì không", "lỗ 200 triệu? không", "Doanh nghiệp lỗ, thu nhập tính thuế 500 triệu",
    "không bị lỗ, thu nhập tính thuế 500 triệu", "lỗ kế toán nhưng TNTT 500 triệu", "lãi 500 triệu",
]
REVENUE_PROBES = [
    "doanh thu trên mức 50 tỷ", "vượt mốc 50 tỷ", "ít hơn 60 tỷ", "nhỏ hơn 60 tỷ", "thấp hơn 60 tỷ", "bé hơn 60 tỷ",
    "kém hơn 60 tỷ", "không hơn 60 tỷ", "chưa hơn 60 tỷ", "quá 50 tỷ", "ít ra cũng 50 tỷ", "50 tỷ là ít nhất",
    ">50 tỷ", "≥50 tỷ", "3 hay 60 tỷ", "1 đến 60 tỷ", "doanh thu không phải 3 tỷ", "3 tỷ, tính bằng USD",
    "doanh thu (USD) 3 tỷ", "trên\n3 tỷ", "hơn\n50 tỷ", "khoảng\n3 tỷ", "chắc 3 tỷ", "có lẽ 3 tỷ", "hình như 3 tỷ",
    "dự kiến 3 tỷ", "tạm tính 3 tỷ", "3 tỷ theo ước tính", "3 tỷ?", "3 tỷ, phải không", "ít nhất 50 tỷ",
    "trên dưới 3 tỷ", "chừng 3 tỷ", "3 tỷ trở lên", "10 tỷ USD",
]
RELATED_PROBES = [
    "không có công ty con. có công ty mẹ", "không có liên kết. Có công ty mẹ", "Không có công ty con! Có công ty mẹ",
    "không có công ty con. công ty mẹ thì có", "không chỉ có công ty con",
    "không phải công ty con mà là công ty liên kết", "không có công ty con nào ngoài một công ty liên kết",
    "không có công ty mẹ mà có công ty con", "không phải là không có công ty con",
]


@pytest.mark.parametrize("quote", INCOME_PROBES)
def test_income_probe_refuses(quote):
    result = evaluate_cit(base(income=quote), 2026, rules())
    assert result.status in REFUSED and result.amount is None
    assert "taxable_income" in result.missing_fields


@pytest.mark.parametrize("quote", REVENUE_PROBES)
def test_revenue_probe_refuses(quote):
    result = evaluate_cit(base(revenue=quote), 2026, rules())
    assert result.status in REFUSED and result.amount is None and result.rate is None
    assert "revenue" in result.missing_fields


@pytest.mark.parametrize("quote", RELATED_PROBES)
def test_related_party_probe_refuses(quote):
    assert read_flag(fact("related_party", quote)) is not False
    facts = [f for f in base() if f["field"] != "related_party"] + [fact("related_party", quote)]
    result = evaluate_cit(facts, 2026, rules())
    assert result.status in REFUSED and result.amount is None and result.rate is None


# ---------------------------------------------------------------- Review Focus 3: flags
@pytest.mark.parametrize(
    ("field", "quote"),
    [
        ("related_party", "không có công ty con ạ"),
        ("related_party", "không có công ty con đâu"),
        ("related_party", "không có công ty con hay công ty mẹ"),
        ("related_party", "hiện không có công ty con"),
        ("incentive", "không thuộc diện ưu đãi gì"),
        ("incentive", "chắc không được ưu đãi"),
        ("new_business", "hoạt động không dưới 12 tháng"),
    ],
)
def test_flag_with_unknown_word_is_never_false(field, quote):
    assert read_flag(fact(field, quote)) is not False


@pytest.mark.parametrize(
    ("field", "quote"),
    [
        # fix round 1 ruling 5: "không có công ty con, không có công ty mẹ" and "chưa từng là công ty con" now
        # read None (no denied "liên kết"); see test_related_party_without_denied_lien_ket_asks
        ("related_party", "không có công ty con và không có quan hệ liên kết"),
        ("related_party", "Công ty không có quan hệ liên kết."),
        ("incentive", "không được miễn thuế"),
        ("incentive", "doanh nghiệp không thuộc diện được hưởng ưu đãi thuế"),
        ("new_business", "không dưới 12 tháng"),
    ],
)
def test_flag_plain_no(field, quote):
    assert read_flag(fact(field, quote)) is False


@pytest.mark.parametrize(
    ("field", "quote"),
    [
        ("related_party", "là công ty con của tập đoàn ABC"),
        ("related_party", "không có công ty con, có công ty mẹ"),
        ("new_business", "mới thành lập"),
        ("new_business", "chưa đủ 12 tháng"),
        ("new_business", "dưới 12 tháng"),
    ],
)
def test_flag_true(field, quote):
    assert read_flag(fact(field, quote)) is True


@pytest.mark.parametrize(
    ("field", "quote"),
    [
        ("related_party", "không phải là không có công ty con"),  # unused negator
        ("related_party", "không, không có công ty con"),        # clause without the subject
        ("related_party", "không có công ty con?"),              # a question
        ("related_party", "không rõ công ty con"),
        ("related_party", "là công ty con không?"),
    ],
)
def test_flag_unclear_is_none(field, quote):
    assert read_flag(fact(field, quote)) is None


def test_unclear_related_party_fact_asks_again():
    facts = [f for f in base() if f["field"] != "related_party"] + [fact("related_party", "kinh doanh siêu thị")]
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.missing_fields, result.amount) == ("missing_inputs", ["related_party"], None)


@pytest.mark.parametrize(
    ("field", "quote", "reason"),
    [
        ("incentive", "chắc không được ưu đãi", "incentive_claimed"),
        ("incentive", "có được ưu đãi không?", "incentive_claimed"),
        ("new_business", "hoạt động không dưới 12 tháng", "new_business"),
    ],
)
def test_unclear_incentive_or_new_business_needs_expert(field, quote, reason):
    facts = [f for f in base() if f["field"] != field] + [fact(field, quote)]
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.amount) == ("needs_expert", None)
    assert reason in result.expert_reasons


def test_unrelated_incentive_fact_cannot_be_ruled_out():
    # addendum Task 2 ruling (a): an incentive fact that does not read False is never ignored
    facts = base(extra=[fact("incentive", "kinh doanh siêu thị")])
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, "incentive_claimed" in result.expert_reasons) == ("needs_expert", True)


# ================================================================ fix round 1
def income_case(quote: str, period: str | None = "năm 2026"):
    return evaluate_cit(base(income=quote, income_period=period), 2026, rules())


def revenue_case(quote: str, period: str = "năm 2025"):
    facts = [fact("revenue", quote, period)] + [f for f in base() if f["field"] != "revenue"]
    return evaluate_cit(facts, 2026, rules())


def assert_refused(result, field: str):
    assert result.status in REFUSED and result.amount is None
    assert field in result.missing_fields


# ---- C1: years in a quote must match the period
def test_reader_returns_the_years_it_saw():
    assert read_amount("doanh thu năm 2025 là 2 tỷ", "revenue").years == frozenset({2025})
    assert read_amount("doanh thu kỳ 2025 là 2 tỷ", "revenue").years == frozenset({2025})
    assert read_amount("doanh thu 2 tỷ năm 2025", "revenue").years == frozenset({2025})
    assert read_amount("doanh thu năm 2024 năm 2025 là 2 tỷ", "revenue").years == frozenset({2024, 2025})
    assert read_amount("doanh thu là 2 tỷ", "revenue").years == frozenset()


# "doanh thu 2025 2 tỷ" / "doanh thu 1999 là 2 tỷ" read since 22/11 (a year right after the field's name, see
# test_shorthand_field_names_and_a_year_after_them_read); the calculator still checks that year against the period.
@pytest.mark.parametrize("quote", ["tổng doanh thu của 2020 cửa hàng là 2 tỷ",
                                   "doanh thu 2 tỷ 2025", "doanh thu năm 2 tỷ",
                                   "doanh thu năm năm 2 tỷ", "doanh thu kỳ kỳ 2 tỷ", "doanh thu 2 tỷ, kỳ"])
def test_bare_year_or_lone_period_word_refused(quote):
    assert read_amount(quote, "revenue") is None


@pytest.mark.parametrize("quote", ["doanh thu năm 2024 là 2 tỷ", "doanh thu 2 tỷ năm 2024",
                                   "doanh thu năm 2024 năm 2025 là 2 tỷ", "doanh thu năm 2025 là 2 tỷ năm 2026"])
def test_revenue_year_not_the_period_refuses(quote):
    assert_refused(revenue_case(quote), "revenue")


@pytest.mark.parametrize(
    ("quote", "period"),
    [
        ("thu nhập tính thuế năm 2024 là 900 triệu", None),    # undated fact counts for the tax year: 2024 ≠ 2026
        ("thu nhập tính thuế năm 2025 là 500 triệu", "năm 2026"),
        ("lỗ 500 triệu năm 2025", "năm 2026"),
        ("năm 2025 lỗ 500 triệu", None),
        ("thu nhập tính thuế năm 2026 là 500 triệu năm 2025", None),
    ],
)
def test_income_year_not_the_tax_year_refuses(quote, period):
    assert_refused(income_case(quote, period), "taxable_income")


def test_matching_year_still_computes():
    assert revenue_case("doanh thu năm 2025 là 2,5 tỷ").amount == Decimal(75_000_000)
    assert income_case("thu nhập tính thuế năm 2026 là 500 triệu", None).amount == Decimal(75_000_000)


# ---- I2 / I3: per-field vocabularies
@pytest.mark.parametrize("quote", ["doanh thu 500 triệu", "tổng doanh thu tính thuế 500 triệu",
                                   "thu nhập chịu thuế 500 triệu"])
def test_income_quote_with_revenue_words_refuses(quote):
    assert read_amount(quote, "taxable_income") is None
    assert_refused(income_case(quote), "taxable_income")


@pytest.mark.parametrize("quote", ["thu nhập tính thuế năm 2025 là 2 tỷ", "thu nhập 2 tỷ", "thu nhập chịu thuế 2 tỷ"])
def test_revenue_quote_with_income_words_refuses(quote):
    assert read_amount(quote, "revenue") is None


def test_doanh_nghiep_stays_neutral_and_taxable_revenue_reads():
    assert read_amount("thu nhập tính thuế của doanh nghiệp là 500 triệu", "taxable_income").value == 500_000_000
    assert read_amount("doanh thu chịu thuế 2 tỷ", "revenue").value == 2_000_000_000


# ---- M6: multi-word vocabulary is matched as phrases
@pytest.mark.parametrize("quote", ["doanh thu giả 2 tỷ", "doanh thu sử 2 tỷ", "doanh thu định là 2 tỷ",
                                   "doanh thu xác là 2 tỷ", "doanh thu lẻ 3 tỷ", "doanh thu cửa 2 tỷ",
                                   "doanh thu siêu 2 tỷ", "doanh thu bán 2 tỷ", "doanh thu hàng 2 tỷ"])
def test_vocabulary_fragment_refused(quote):
    assert read_amount(quote, "revenue") is None


@pytest.mark.parametrize("quote", ["doanh thu đạt được 2 tỷ", "giả sử doanh thu là 2 tỷ",
                                   "doanh thu đã xác định là 2 tỷ", "doanh thu siêu thị 2 tỷ",
                                   "doanh thu cửa hàng bán lẻ 2 tỷ"])
def test_vocabulary_phrase_accepted(quote):
    assert read_amount(quote, "revenue").value == 2_000_000_000


# ---- M7: hypothetical marker
@pytest.mark.parametrize(("quote", "hypothetical"), [("nếu doanh thu là 2 tỷ", True), ("giả sử doanh thu 2 tỷ", True),
                                                     ("giả định doanh thu 2 tỷ", True), ("doanh thu 2 tỷ", False)])
def test_reader_reports_hypothetical_marker(quote, hypothetical):
    assert read_amount(quote, "revenue").hypothetical is hypothetical


def test_marker_makes_basis_hypothetical_even_when_reported():
    result = income_case("nếu thu nhập tính thuế là 800 triệu")  # assertion "reported"
    assert (result.status, result.amount, result.basis) == ("computed", Decimal(120_000_000), "hypothetical")
    assert income_case("thu nhập tính thuế là 800 triệu").basis == "reported"


# ---- I4: False only for [neutral]* negator [connector]* keyword [neutral | nào]*
@pytest.mark.parametrize(
    ("field", "quote"),
    [
        ("related_party", "có phải là không có công ty mẹ"),
        ("related_party", "có không có công ty mẹ"),
        ("related_party", "không có liên kết có"),
        ("related_party", "không có liên kết là có"),
        ("related_party", "từng không có công ty mẹ"),
        ("related_party", "từng không có quan hệ liên kết"),
        ("related_party", "không có không có quan hệ liên kết"),
        ("incentive", "từng không được ưu đãi"),
        ("new_business", "từng không mới thành lập"),
    ],
)
def test_connector_outside_the_gap_is_never_false(field, quote):
    assert read_flag(fact(field, quote)) is not False


@pytest.mark.parametrize(
    ("field", "quote"),
    [
        ("related_party", "công ty không có quan hệ liên kết"),
        ("related_party", "không có bất kỳ quan hệ liên kết nào"),
        ("related_party", "chưa từng có quan hệ liên kết"),
        ("incentive", "doanh nghiệp không thuộc diện được hưởng ưu đãi thuế"),
        ("incentive", "chưa từng được ưu đãi"),
        ("new_business", "không phải mới thành lập"),
    ],
)
def test_shape_no_answers_still_false(field, quote):
    assert read_flag(fact(field, quote)) is False


# ---- I5: related_party False needs a denied "liên kết"
@pytest.mark.parametrize("quote", ["không phải công ty con", "không có công ty con", "không phải công ty mẹ",
                                   "không có công ty mẹ", "chưa từng là công ty con",
                                   "không có công ty con, không có công ty mẹ"])
def test_related_party_without_denied_lien_ket_asks(quote):
    assert read_flag(fact("related_party", quote)) is None
    facts = [f for f in base() if f["field"] != "related_party"] + [fact("related_party", quote)]
    assert evaluate_cit(facts, 2026, rules()).missing_fields == ["related_party"]


@pytest.mark.parametrize("quote", ["không phải công ty con, không có quan hệ liên kết", "không có liên kết",
                                   "không có công ty con, không có công ty mẹ, không có liên kết"])
def test_related_party_with_denied_lien_ket_is_false(quote):
    assert read_flag(fact("related_party", quote)) is False


def test_related_party_lien_ket_denied_but_parent_affirmed_is_not_false():
    assert read_flag(fact("related_party", "không có liên kết, có công ty mẹ")) is True


def test_period_word_after_the_amount_is_only_nam():
    assert read_amount("doanh thu 2 tỷ, kỳ 2025", "revenue") is None
    assert read_amount("doanh thu 2 tỷ, năm 2025", "revenue").years == frozenset({2025})


@pytest.mark.parametrize("quote", ["thu nhập tính thuế (500 triệu)", "(500 triệu)", "doanh thu (2 tỷ đồng)"])
def test_amount_in_parentheses_refused(quote):
    # accounting writes a negative as "(500 triệu)": never read it as a profit
    assert read_amount(quote, "taxable_income") is None
    assert read_amount(quote.replace("thu nhập tính thuế", "doanh thu"), "revenue") is None


def test_negated_negative_subject_is_not_false():
    assert read_flag(fact("new_business", "không chưa đủ 12 tháng")) is None


# ---- fix round 1, controller ruling: an income quote names "thu nhập tính thuế"/"TNTT", or is a bare number
@pytest.mark.parametrize("quote", ["thu nhập 500 triệu", "thu nhập TNDN 500 triệu", "thu nhập của công ty 500 triệu",
                                   "thu nhập tính 500 triệu", "tính thuế 500 triệu", "của công ty là 500 triệu",
                                   "TNDN 500 triệu", "tổng 500 triệu", "doanh nghiệp lỗ 500 triệu"])
def test_income_quote_without_the_field_phrase_refuses(quote):
    assert read_amount(quote, "taxable_income") is None


@pytest.mark.parametrize("quote", ["TNTT 500 triệu", "TNTT năm 2026 là 500 triệu",
                                   "thu nhập tính thuế của công ty 500 triệu",
                                   "500 triệu", "500.000.000 đồng", "năm 2026 là 500 triệu", "lỗ 500 triệu",
                                   "nếu là 500 triệu", "khoảng 500 triệu"])
def test_income_quote_with_the_field_phrase_or_bare_number_reads(quote):
    assert read_amount(quote, "taxable_income").value == 500_000_000


# ---- addendum final fix wave: "2.500 tỷ" is ambiguous (2,5 nghìn tỷ or a mistyped 2,5 tỷ)
def test_thousands_dot_before_ty_is_refused_but_other_forms_read():
    from app.modules.calculators.domain.quotes import read_amount

    assert read_amount("doanh thu năm 2025 là 2.500 tỷ", "revenue") is None
    assert read_amount("doanh thu năm 2025 là 12.500 tỷ đồng", "revenue") is None
    assert read_amount("doanh thu năm 2025 là 2.500 triệu", "revenue").value == 2_500_000_000
    assert read_amount("doanh thu năm 2025 là 2.500.000.000 đồng", "revenue").value == 2_500_000_000
    assert read_amount("doanh thu năm 2025 là 2,5 tỷ", "revenue").value == 2_500_000_000


def test_period_inputs_need_the_words_that_name_them():
    """feedback 16/11: the figures of the "cần bổ sung" block; a word describing the figure never names it alone."""
    def value(quote, field):
        found = read_amount(quote, field, 2026, 2026, months=True)
        return None if found is None else found.value

    assert value("thuế GTGT đầu vào của tiền điện, nước, thuê mặt bằng quý 3 là 20 triệu",
                 "vat_input_other") == Decimal(20_000_000)
    assert value("tiền điện 5 triệu", "vat_input_other") is None
    assert value("số thuế GTGT còn được khấu trừ kỳ trước chuyển sang là 5 triệu", "vat_carried") == Decimal(5_000_000)
    assert value("không có số chuyển kỳ trước", "vat_carried") == Decimal(0)
    assert value("thuế TNCN đã khấu trừ ngoài bảng lương 3 triệu", "pit_other") == Decimal(3_000_000)
    assert value("thuế TNCN 3 triệu", "pit_other") is None
    assert value("BHXH, BHYT, BHTN doanh nghiệp đóng quý 3 là 86 triệu", "employer_insurance") == Decimal(86_000_000)
    assert value("doanh nghiệp đóng 86 triệu", "employer_insurance") is None


@pytest.mark.parametrize(("quote", "field", "value", "years"), [
    # CIT_TWO_TURN_20261122: accountants' shorthand; the year right after the field's name is its year
    ("DT 2026 14 tỷ", "revenue", 14_000_000_000, {2026}),
    ("doanh thu 2025 10 tỷ", "revenue", 10_000_000_000, {2025}),
    ("DT năm 2026 là 14 tỷ", "revenue", 14_000_000_000, {2026}),
    ("doanh thu 1999 là 2 tỷ", "revenue", 2_000_000_000, {1999}),
    ("CP 12 tỷ", "cost", 12_000_000_000, set()),
])
def test_shorthand_field_names_and_a_year_after_them_read(quote, field, value, years):
    amount = read_amount(quote, field)
    assert core(amount) == core(exact(value)) and amount.years == frozenset(years)


@pytest.mark.parametrize(("quote", "field"), [
    ("2026 14 tỷ", "revenue"),        # a bare number before the amount still refuses
    ("DT 2026 14 tỷ", "cost"),        # DT names the revenue, not the costs
    ("CP 2026 14 tỷ", "revenue"),
    ("doanh thu 1500 14 tỷ", "revenue"),  # not a year
])
def test_shorthand_still_refuses_what_it_does_not_name(quote, field):
    assert read_amount(quote, field) is None
