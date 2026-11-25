from datetime import date

import pytest

from app.graphs.tax_qa.temporal import resolve_question_date

TODAY = date(2026, 10, 21)


@pytest.mark.parametrize(
    ("question", "supplied", "expected", "confirm"),
    [
        ("Thuế suất là gì?", None, TODAY, False),
        ("Giao dịch ngày 30/06/2024", None, date(2024, 6, 30), False),
        ("Giao dịch ngày 2024-06-30", None, date(2024, 6, 30), False),
        ("Giao dịch ngày 30/06/2024", TODAY, TODAY, True),
        ("Quy định năm 2024", None, TODAY, True),
        ("Quy định năm 2024", date(2024, 6, 30), date(2024, 6, 30), False),
        ("Sổ quý III năm 2026", None, TODAY, True),
        ("Sổ quý IV năm 2026", None, TODAY, False),
        ("Sổ quý 3 năm 2026", date(2026, 9, 1), date(2026, 9, 1), False),
        ("Thuế tháng 13 năm 2026", None, TODAY, True),
        ("Ngày 31/02/2024", None, TODAY, True),
        ("So sánh ngày 01/01/2024 và 01/01/2025", None, TODAY, True),
        ("Điều 50 Luật 38/2019/QH14", None, TODAY, False),
        ("Luật năm 2024 quy định thế nào?", None, TODAY, False),
        ("Văn bản ban hành năm 2024 quy định thế nào?", None, TODAY, False),
        ("Công ty được cấp đăng ký lần đầu hồi đầu năm 2025. Có được miễn không?", TODAY, TODAY, False),
        ("Doanh thu năm 2025 là 900 triệu. Năm 2026 có phải nộp thuế không?", TODAY, TODAY, False),
        ("Tôi nộp thừa thuế quý III năm 2026, giờ cần làm gì?", TODAY, TODAY, False),
    ],
)
def test_date_resolution_never_silently_uses_a_conflicting_period(question, supplied, expected, confirm):
    assert resolve_question_date(question, supplied, TODAY) == (expected, confirm)


@pytest.mark.parametrize("question", [
    "Từ ngày 1/1/2027 hết giảm thuế GTGT. Đổi sản phẩm này sang thuế 10% giúp tôi.",  # AGENT_ACTIONS_20261122 act_03
    "Kể từ 01/01/2027 thuế suất là bao nhiêu?",
    "Áp dụng từ ngày 2027-01-01 thì kê khai thế nào?",
])
def test_a_day_that_starts_a_span_holding_the_supplied_date_needs_no_confirmation(question):
    assert resolve_question_date(question, date(2027, 1, 15), date(2027, 1, 20)) == (date(2027, 1, 15), False)


@pytest.mark.parametrize("question, supplied", [
    ("Từ ngày 1/1/2027 hết giảm thuế, áp dụng thế nào?", date(2026, 11, 22)),  # the span starts after the date
    ("Ngày 1/1/2027 thuế suất là bao nhiêu?", date(2027, 1, 15)),               # one day, not a span
])
def test_a_day_the_supplied_date_does_not_fall_in_is_still_confirmed(question, supplied):
    assert resolve_question_date(question, supplied, date(2027, 1, 20)) == (supplied, True)
