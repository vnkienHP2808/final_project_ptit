"""Quarters and runs of months in a question or a quote (spec 2026-11-15 §10, phase 2)."""

import pytest

from app.shared.periods import months_asked, months_phrase, normal, span_label


@pytest.mark.parametrize("text, expected", [
    ("Thuế TNDN quý 3 phải nộp bao nhiêu?", ((7, 9), None)),
    ("thuế quý III năm 2026", ((7, 9), 2026)),
    ("tháng 7, 8, 9 phải nộp bao nhiêu", ((7, 9), None)),
    ("tháng 7 và 8/2026", ((7, 8), 2026)),
    ("từ tháng 7 đến tháng 9", ((7, 9), None)),
    ("tháng 7-9", ((7, 9), None)),
    ("tháng 10", ((10, 10), None)),
    ("quý 3 năm 2026 và quý 3 năm 2025", ((7, 9), 2026)),  # the same months twice is still one span
])
def test_one_quarter_or_run_of_months_is_read(text, expected):
    assert months_asked(text) == expected


@pytest.mark.parametrize("text", ["tháng 7 và 9", "quý 2 và quý 3", "tháng 13", "tháng 9 đến tháng 7",
                                  "6 tháng đầu năm", "thuế năm 2026"])
def test_anything_else_is_not_a_span(text):
    assert months_asked(text) is None


def test_the_phrase_position_is_returned_for_the_quote_reader():
    text = normal("chi phí quý 3/2026 là 300 triệu")
    span, year, start, end = months_phrase(text)
    assert (span, year, text[start:end]) == ((7, 9), 2026, "quý 3/2026")


def test_labels():
    assert [span_label(s, 2026) for s in [(1, 12), (7, 9), (10, 10), (7, 8)]] == [
        "năm 2026", "quý 3/2026", "tháng 10/2026", "tháng 7–8/2026"]


# --------------------------------------------------------------------------- the parts of the taxable income

from decimal import Decimal  # noqa: E402

from app.modules.calculators.domain.quotes import read_amount  # noqa: E402


@pytest.mark.parametrize("quote, field, value, months", [
    ("Chi phí được trừ quý 3 là 300 triệu đồng", "cost", 300_000_000, (7, 9)),
    ("tổng chi phí tháng 7, 8, 9 khoảng 1,2 tỷ", "cost", 1_200_000_000, (7, 9)),
    ("doanh thu quý III/2026 là 820 triệu", "revenue", 820_000_000, (7, 9)),
    ("thu nhập khác 20 triệu", "other_income", 20_000_000, None),
    ("lỗ năm trước chuyển sang 100 triệu", "loss_carried", 100_000_000, None),
    ("thu nhập được miễn thuế là 0 đồng", "exempt_income", 0, None),
    ("không có thu nhập khác", "other_income", 0, None),
    ("chưa có lỗ được kết chuyển", "loss_carried", 0, None),
    ("chi phí năm 2026 là 9 tỷ", "cost", 9_000_000_000, None),
])
def test_income_parts_are_read_with_their_months(quote, field, value, months):
    amount = read_amount(quote, field, 2026, 2026, months=True)
    assert amount is not None and amount.value == Decimal(value) and amount.months == months


@pytest.mark.parametrize("quote, field", [
    ("giá vốn quý 3 là 300 triệu", "cost"),          # one part of the costs, not the deductible costs
    ("lương nhân viên 200 triệu", "cost"),
    ("thu nhập 20 triệu", "other_income"),           # not said to be other income
    ("không có", "other_income"),                    # names nothing
    ("chi phí tháng 7 và 9 là 300 triệu", "cost"),   # not a run of months
    ("có thu nhập khác không?", "other_income"),
])
def test_anything_not_fully_understood_is_refused(quote, field):
    assert read_amount(quote, field, 2026, 2026, months=True) is None


def test_months_are_refused_unless_the_caller_allows_them():
    assert read_amount("doanh thu quý 3 là 820 triệu", "revenue", 2026, 2026) is None
