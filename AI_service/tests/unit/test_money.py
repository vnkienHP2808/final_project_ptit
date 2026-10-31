from decimal import Decimal

import pytest

from app.shared.money import (
    ParsedAmount,
    amounts_in_text,
    format_rate,
    format_vnd,
    normalize_space,
    parse_vnd,
    rates_in_text,
    scan_amounts,
)

B = Decimal(10) ** 9
M = Decimal(10) ** 6


@pytest.mark.parametrize(
    ("quote", "value"),
    [
        ("Tổng doanh thu năm 2025 là 2,5 tỷ đồng", Decimal("2.5") * B),
        ("doanh thu 2,5 tỉ đồng", Decimal("2.5") * B),
        ("2.5 tỷ", Decimal("2.5") * B),
        ("2.500.000.000 đồng", Decimal(2_500_000_000)),
        ("1.200.000.000", Decimal(1_200_000_000)),
        ("thu nhập tính thuế 500 triệu đồng", 500 * M),
        ("2 tỷ 500 triệu", Decimal("2.5") * B),
        ("2.500 triệu", Decimal("2.5") * B),
        ("800 nghìn đồng", Decimal(800_000)),
        ("750 ngàn", Decimal(750_000)),
        ("1.234.567.890 đồng", Decimal(1_234_567_890)),
        ("3 tỷ đồng", 3 * B),
        ("lỗ 200 triệu", 200 * M),
    ],
)
def test_parse_vnd_reads_one_amount(quote, value):
    assert parse_vnd(quote).value == value


@pytest.mark.parametrize(
    "quote",
    [
        "năm 2025",                           # a year, not money
        "doanh thu tăng",                     # no number
        "1,200 tỷ",                           # comma + exactly three digits: ambiguous
        "doanh thu 2 tỷ, chi phí 1 tỷ",       # two amounts
        "2 tỷ rưỡi",                          # unknown word after the unit: not read surely
        "1.2.3 tỷ",                           # malformed grouping
        "3 tỷ 3 tỷ",                          # same unit twice: not added
        "",
    ],
)
def test_parse_vnd_refuses_to_guess(quote):
    assert parse_vnd(quote) is None


@pytest.mark.parametrize(
    ("quote", "approximate", "bound"),
    [
        ("khoảng 3 tỷ", True, "exact"),
        ("gần 3 tỷ", True, "exact"),
        ("xấp xỉ 3 tỷ", True, "exact"),
        ("dưới 3 tỷ", False, "upper"),
        ("không quá 3 tỷ", False, "upper"),
        ("tối đa 3 tỷ", False, "upper"),
        ("trên 50 tỷ", False, "lower"),
        ("hơn 50 tỷ", False, "lower"),
        ("ít nhất 50 tỷ", False, "lower_inclusive"),   # final review C3: inclusive lower bound
        ("tối thiểu 50 tỷ", False, "lower_inclusive"),
        ("từ 50 tỷ", False, "lower_inclusive"),
        ("từ trên 3 tỷ", False, "lower"),
        ("chừng 3 tỷ", True, "exact"),
        ("cỡ 3 tỷ", True, "exact"),
        ("độ 3 tỷ", True, "exact"),
        ("tầm 3 tỷ", True, "exact"),
        ("khoảng chừng 3 tỷ", True, "exact"),
        ("trên dưới 3 tỷ", True, "exact"),
        ("doanh thu khoảng năm 2025 là 3 tỷ", True, "exact"),  # qualifier in the window, not adjacent
    ],
)
def test_qualifiers(quote, approximate, bound):
    parsed = parse_vnd(quote)
    assert (parsed.approximate, parsed.bound) == (approximate, bound)


def test_amounts_in_text_and_rates():
    text = "Mức 15% vì doanh thu 2025 là 2,5 tỷ đồng; 500 triệu đồng x 15% = 75 triệu đồng."
    assert [a.value for a in amounts_in_text(text)] == [Decimal("2.5") * B, 500 * M, 75 * M]
    assert rates_in_text(text) == [Decimal("0.15"), Decimal("0.15")]
    assert rates_in_text("thuế suất 15,5 %") == [Decimal("0.155")]


def test_formatting_and_space():
    assert format_vnd(Decimal("75000000")) == "75.000.000 đồng"
    assert format_vnd(Decimal("0")) == "0 đồng"
    assert format_rate(Decimal("0.15")) == "15%"
    assert format_rate(Decimal("0.155")) == "15,5%"
    assert normalize_space("  a\n\tb   c ") == "a b c"
    assert isinstance(parse_vnd("3 tỷ"), ParsedAmount)


@pytest.mark.parametrize(
    "quote",
    [
        "doanh thu 500tr, chi phí 2 tỷ",   # glued unknown unit must not be skipped
        "chi phí 200k",
        "3tỏi",
        "doanh thu 500tr",
        "2b",
        "khoản 500tr",
        "hạng mục 200k",
        "chi tiết 300tr",
        "một phần 500tr",
        "doanh thu 2 tỷ, khoản 500tr",
        "2 tỷ 500",                         # trailing bare number after a unit amount
        "1 tỷ 500 đồng",
        ".5 tỷ",                            # number preceded by a dot or comma
        "doanh thu,5 tỷ",
        "-2 tỷ",                            # minus sign
    ],
)
def test_unreadable_tokens_are_never_dropped(quote):
    assert parse_vnd(quote) is None


@pytest.mark.parametrize(
    ("quote", "value"),
    [
        ("2tỷ", 2 * B),
        ("năm 2025 doanh thu 3 tỷ", 3 * B),
        ("doanh thu 3 tỷ, thuế suất 15%", 3 * B),
        ("3 tỷ 15%", 3 * B),
        ("lỗ 200 triệu", 200 * M),
    ],
)
def test_still_readable(quote, value):
    assert parse_vnd(quote).value == value


def test_scan_amounts_distinguishes_unreadable_from_none():
    assert scan_amounts("Doanh thu 1,200 tỷ") is None
    assert amounts_in_text("Doanh thu 1,200 tỷ") == []
    assert scan_amounts("không có số tiền") == []
    assert [a.value for a in scan_amounts("2 tỷ và 500 triệu")] == [2 * B, 500 * M]


def test_format_vnd_rounds_half_up():
    assert format_vnd(Decimal("1234.5")) == "1.235 đồng"
    assert format_vnd(Decimal("1234.4")) == "1.234 đồng"


def test_legal_citations_are_not_money_and_do_not_block():
    assert scan_amounts("Theo Điều 10a và điểm 2b, mức là 15%") == []
    assert scan_amounts("doanh thu 500tr") is None
    assert scan_amounts("200k") is None
    assert parse_vnd("doanh thu 2,5 tỷ theo Điều 10a").value == Decimal("2.5") * B


@pytest.mark.parametrize("text", ["khoản 500tr", "hạng mục 200k", "chi tiết 300tr", "một phần 500tr", "mục 200k"])
def test_citation_exemption_does_not_hide_money(text):
    assert scan_amounts(text) is None


# ---- final review C3: parse_vnd (calculator path) only reads an amount followed by an allowed word
@pytest.mark.parametrize(
    "quote",
    [
        "50 tỷ trở lên", "3 tỷ hơn", "3 tỷ mấy", "hơn 3 tỷ một chút", "3 tỷ ngoài", "3 tỷ có lẻ", "3 tỷ lẻ",
        "3 tỷ (khoảng)", "3 tỷ đổ lại", "3 tỷ, hơn chút", "3 tỷ đồng trở lên",
        "10 tỷ USD", "10 tỷ đô", "10 tỷ $", "10 tỷ EUR", "10 tỷ yên", "10 tỷ nhân dân tệ", "500 nghìn đô",
        "USD 10 tỷ", "$ 10 tỷ",
        "ít nhất cũng 2 tỷ", "tối đa thì 5 tỷ",  # a strong bound word in the window but not adjacent
    ],
)
def test_parse_vnd_refuses_qualified_or_foreign_amounts(quote):
    assert parse_vnd(quote) is None


@pytest.mark.parametrize(
    ("quote", "value"),
    [
        ("3 tỷ", 3 * B), ("3 tỷ.", 3 * B), ("3 tỷ đồng, năm ngoái", 3 * B), ("3 tỷ VNĐ", 3 * B),
        ("3 tỷ năm 2025", 3 * B), ("3 tỷ cho năm 2025", 3 * B), ("3 tỷ thì sao", 3 * B), ("3 tỷ và lãi", 3 * B),
        ("3 tỷ là doanh thu", 3 * B), ("3 tỷ của công ty", 3 * B), ("3 tỷ trong năm", 3 * B),
        ("3 tỷ từ bán hàng", 3 * B), ("3 tỷ tại Hà Nội", 3 * B), ("3 tỷ theo sổ sách", 3 * B),
        ("doanh thu từ bán hàng là 3 tỷ", 3 * B),  # "từ" far from the number is a preposition
    ],
)
def test_parse_vnd_reads_amounts_followed_by_allowed_words(quote, value):
    parsed = parse_vnd(quote)
    assert parsed is not None and parsed.value == value and parsed.bound == "exact"


def test_scan_amounts_keeps_trailing_words_for_the_answer_check():
    assert [a.value for a in scan_amounts("Số thuế là 75 triệu đồng trở lên")] == [75 * M]
