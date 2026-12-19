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
        ("Giao dịch ngày 30/06/2024", TODAY, date(2024, 6, 30), False),  # the day of the deal decides the law
        ("Quy định năm 2024", None, date(2024, 12, 31), False),  # the day of the period nearest the date asked
        ("Quy định năm 2028", None, date(2028, 1, 1), False),
        ("Quy định năm 2024 và quy định năm 2025", None, date(2025, 12, 31), False),
        ("Quy định năm 2025 và quy định năm 2026", None, TODAY, False),
        ("Giao dịch ngày 30/06/2024, quy định năm 2025", None, date(2024, 6, 30), False),
        ("Quy định năm 2024", date(2024, 6, 30), date(2024, 6, 30), False),
        ("Sổ quý III năm 2026", None, date(2026, 9, 30), False),
        ("Sổ quý IV năm 2026", None, TODAY, False),
        ("Sổ quý 3 năm 2026", date(2026, 9, 1), date(2026, 9, 1), False),
        ("Thuế tháng 13 năm 2026", None, TODAY, True),
        ("Ngày 31/02/2024", None, TODAY, True),
        ("So sánh ngày 01/01/2024 và 01/01/2025", None, date(2025, 1, 1), False),  # both days go to the agent
        ("Bán ngày 30/12/2030 và ngày 05/01/2031", None, date(2030, 12, 30), False),
        ("Bán ngày 30/12/2030 và ngày 05/01/2031", TODAY, TODAY, False),
        ("Ngày 31/02/2024 và ngày 01/03/2024", None, TODAY, True),
        ("Điều 50 Luật 38/2019/QH14", None, TODAY, False),
        ("Luật năm 2024 quy định thế nào?", None, TODAY, False),
        ("Văn bản ban hành năm 2024 quy định thế nào?", None, TODAY, False),
        ("Công ty được cấp đăng ký lần đầu hồi đầu năm 2025. Có được miễn không?", TODAY, TODAY, False),
        ("Doanh thu năm 2025 là 900 triệu. Năm 2026 có phải nộp thuế không?", TODAY, TODAY, False),
        ("Tôi nộp thừa thuế quý III năm 2026, giờ cần làm gì?", TODAY, TODAY, False),
    ],
)
def test_only_a_date_that_does_not_exist_is_asked_back(question, supplied, expected, confirm):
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
def test_a_day_the_supplied_date_does_not_fall_in_is_the_day_searched(question, supplied):
    assert resolve_question_date(question, supplied, date(2027, 1, 20)) == (date(2027, 1, 1), False)


@pytest.mark.parametrize("question, expected", [
    ("Thông tư này có hiệu lực từ 15/02/2026 rồi, hồ sơ cũ xử lý sao?", TODAY),
    ("Nghị định ban hành ngày 10/03/2025 nói gì về hóa đơn?", TODAY),
    ("Tới 01/08/2026 luật mới có hiệu lực thì kho hàng của tôi khai thế nào?", TODAY),
    ("Luật có hiệu lực từ 01/03/2027 thay đổi gì?", date(2027, 3, 1)),  # not in force yet: read from that day
    ("Hóa đơn lập ngày 05/02/2026, quy định có hiệu lực từ 01/06/2026 có áp dụng không?", date(2026, 2, 5)),
])
def test_the_day_a_law_took_effect_is_not_the_day_asked_about(question, expected):
    assert resolve_question_date(question, TODAY, TODAY) == (expected, False)
    assert resolve_question_date(question, None, TODAY) == (expected, False)
