"""Periods of the store-figures flow: the days asked, the numbers the user wrote, the days two periods can be compared
over (specs 2026-12-07-business-data-design §3-4, 2026-12-08-store-figures-design). Pure code."""

from datetime import UTC, date, datetime

import pytest

from app.modules.tax_qa.domain import business_periods
from app.modules.tax_qa.domain.business_catalog import FiguresQuestion, cleaned
from app.modules.tax_qa.domain.business_periods import Period, align, last_year_span, narrowed, previous_span, resolve

TODAY = date(2026, 12, 7)  # a Monday
FIRST = date(2026, 8, 1)  # the first invoice of the ERP


# --------------------------------------------------------------------------- the period asked

def span(today=TODAY, **fields):
    found = resolve(Period(**fields), today)
    return found and (found.first, found.last, found.label)


@pytest.mark.parametrize(("fields", "first", "last", "label"), [
    ({"unit": "month", "month": 11}, date(2026, 11, 1), date(2026, 11, 30), "tháng 11/2026"),
    ({"unit": "month", "month": 12}, date(2026, 12, 1), date(2026, 12, 31), "tháng 12/2026"),
    ({"unit": "month", "month": 11, "year_back": 1}, date(2025, 11, 1), date(2025, 11, 30), "tháng 11/2025"),
    ({"unit": "month", "month": 2, "year": 2028}, date(2028, 2, 1), date(2028, 2, 29), "tháng 2/2028"),
    ({"unit": "month", "back": 0}, date(2026, 12, 1), date(2026, 12, 31), "tháng 12/2026"),
    ({"unit": "month", "back": 12}, date(2025, 12, 1), date(2025, 12, 31), "tháng 12/2025"),
    ({"unit": "month", "month": 1, "end_month": 6}, date(2026, 1, 1), date(2026, 6, 30), "tháng 1–6/2026"),
    ({"unit": "month", "month": 11, "end_month": 1}, date(2026, 11, 1), date(2027, 1, 31), "tháng 11/2026–1/2027"),
    ({"unit": "month", "month": 11, "end_month": 1, "end_year": 2026}, date(2025, 11, 1), date(2026, 1, 31),
     "tháng 11/2025–1/2026"),
    ({"unit": "month", "month": 1, "year": 2025, "end_month": 3, "end_year": 2026}, date(2025, 1, 1),
     date(2026, 3, 31), "tháng 1/2025–3/2026"),
    ({"unit": "month", "count": 3}, date(2026, 10, 1), date(2026, 12, 31), "quý 4/2026"),
    ({"unit": "quarter", "quarter": 3}, date(2026, 7, 1), date(2026, 9, 30), "quý 3/2026"),
    ({"unit": "quarter", "back": 1}, date(2026, 7, 1), date(2026, 9, 30), "quý 3/2026"),
    ({"unit": "year", "year": 2025}, date(2025, 1, 1), date(2025, 12, 31), "năm 2025"),
    ({"unit": "year", "back": 0}, date(2026, 1, 1), date(2026, 12, 31), "năm 2026"),
    ({"unit": "year", "year_back": 1}, date(2025, 1, 1), date(2025, 12, 31), "năm 2025"),
    ({"unit": "week", "back": 0}, date(2026, 12, 7), date(2026, 12, 13), "tuần 07–13/12/2026"),
    ({"unit": "week", "back": 1}, date(2026, 11, 30), date(2026, 12, 6), "tuần 30/11–06/12/2026"),
    ({"unit": "day", "back": 0}, TODAY, TODAY, "ngày 07/12/2026"),
    ({"unit": "day", "back": 1}, date(2026, 12, 6), date(2026, 12, 6), "ngày 06/12/2026"),
    ({"unit": "day", "day": 14, "month": 11}, date(2026, 11, 14), date(2026, 11, 14), "ngày 14/11/2026"),
    ({"unit": "day", "day": 14}, date(2026, 11, 14), date(2026, 11, 14), "ngày 14/11/2026"),
    ({"unit": "day", "count": 7}, date(2026, 12, 1), TODAY, "giai đoạn 01–07/12/2026"),
    ({"unit": "day", "day": 1, "month": 11, "end_day": 14, "end_month": 11}, date(2026, 11, 1), date(2026, 11, 14),
     "giai đoạn 01–14/11/2026"),
    ({"unit": "day", "day": 1, "end_day": 14, "month": 11}, date(2026, 11, 1), date(2026, 11, 14),
     "giai đoạn 01–14/11/2026"),
    ({"unit": "day", "day": 20, "month": 12, "end_day": 5, "end_month": 1, "end_year": 2026},
     date(2025, 12, 20), date(2026, 1, 5), "giai đoạn 20/12/2025–05/01/2026"),
])
def test_periods(fields, first, last, label):
    assert span(**fields) == (first, last, label)


def test_a_month_without_a_year_is_the_last_one_that_started():
    assert span(date(2027, 3, 5), unit="month", month=12)[0] == date(2026, 12, 1)
    assert span(date(2027, 3, 5), unit="month", month=3)[0] == date(2027, 3, 1)
    assert span(date(2027, 3, 5), unit="day", day=29, month=2)[0] == date(2024, 2, 29)


@pytest.mark.parametrize("fields", [
    {"unit": "day", "day": 31, "month": 2}, {"unit": "month", "month": 13}, {"unit": "week"}, {"unit": "year"},
    {"unit": "quarter", "quarter": 5}, {"unit": "day", "count": 0}, {"unit": "quarter", "count": 2},
    {"unit": "day", "day": 14, "month": 11, "year": 2026, "end_day": 1, "end_month": 11, "end_year": 2026},
])
def test_a_period_that_is_not_one_is_not_read(fields):
    assert span(**fields) is None


def test_a_compared_month_without_a_year_is_the_nearest_one():
    october = Period(unit="month", month=10)
    assert resolve(october, TODAY, near=date(2025, 11, 1)).first == date(2025, 10, 1)
    december = Period(unit="month", month=12)
    assert resolve(december, TODAY, near=date(2026, 1, 1)).first == date(2025, 12, 1)


def test_the_period_before_and_the_same_period_last_year():
    def of(**fields):
        found = resolve(Period(**fields), TODAY)
        return previous_span(found).label, last_year_span(found).label

    assert of(unit="month", month=11) == ("tháng 10/2026", "tháng 11/2025")
    assert of(unit="quarter", quarter=1) == ("quý 4/2025", "quý 1/2025")
    assert of(unit="year", back=0) == ("năm 2025", "năm 2025")
    assert of(unit="month", month=8, end_month=10) == ("tháng 5–7/2026", "tháng 8–10/2025")
    assert of(unit="week", back=1) == ("tuần 23–29/11/2026", "giai đoạn 30/11–06/12/2025")
    assert of(unit="day", back=0) == ("ngày 06/12/2026", "ngày 07/12/2025")
    assert of(unit="day", count=7)[0] == "giai đoạn 24–30/11/2026"
    leap = resolve(Period(unit="day", day=29, month=2, year=2028), date(2028, 3, 1))
    assert last_year_span(leap).first == date(2027, 2, 28)


def test_today_is_the_day_in_viet_nam(monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 30, 17, 30, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(business_periods, "datetime", Clock)
    assert business_periods.vn_today() == date(2026, 12, 1)  # 00:30 of 01/12 there, still 30/11 in UTC


# --------------------------------------------------------------------------- numbers the user wrote

def asked(period, compare_kind="none", compare_period=None):
    return FiguresQuestion(kind="figures", measures=["revenue"], by="none", order="highest", overdue=False,
                           period=period, compare=compare_kind, compare_period=compare_period)


def test_a_number_nobody_said_is_not_used():
    month = Period(unit="month", month=10)
    assert cleaned(asked(month), ["Doanh thu tháng trước nữa bao nhiêu?"], None) is None
    assert cleaned(asked(month), ["Doanh thu tháng 10 bao nhiêu?"], None).period == month
    named = asked(Period(unit="month", month=11), "named", Period(unit="month", month=9))
    assert cleaned(named, ["Doanh thu tháng 11 so với tháng 8"], None) is None


def test_a_year_nobody_said_is_dropped_so_code_finds_it():
    read = asked(Period(unit="month", month=12, year=2027))
    assert cleaned(read, ["doanh thu tháng 12"], None).period.year is None
    assert cleaned(read, ["doanh thu tháng 12/2027"], None).period.year == 2027
    assert cleaned(read, ["doanh thu 12/27"], None).period.year == 2027


def test_numbers_of_the_previous_question_may_be_carried():
    previous = {"kind": "figures", "period": {"unit": "month", "month": 11, "year": 2025}}
    read = asked(Period(unit="month", month=11, year_back=1))
    assert cleaned(read, ["Còn năm ngoái?"], previous).period.month == 11
    assert cleaned(read, ["Còn năm ngoái?"], None) is None


def days_of(text, previous=None, **fields):
    before = "Doanh thu tháng 11 bao nhiêu, so với cùng kì" if previous else ""
    read = cleaned(asked(Period(**fields)), [text, before], previous)
    found = read and resolve(read.period, TODAY)
    return found and found.label


def test_fields_a_weak_model_adds_do_not_move_the_period():
    # the real reading of "Còn tháng 10?" by gemini-2.5-flash-lite on 07/12: answered for this month
    november = {"kind": "figures", "period": {"unit": "month", "month": 11}}
    assert days_of("Còn tháng 10?", november, unit="month", back=0, count=1, month=10, year_back=0) == "tháng 10/2026"
    assert days_of("Doanh thu tháng này", unit="month", back=0, count=1, year_back=0) == "tháng 12/2026"
    assert days_of("Doanh thu 7 ngày qua", unit="day", back=0, count=7) == "giai đoạn 01–07/12/2026"
    assert days_of("Doanh thu tháng trước", unit="month", back=1, month=11) == "tháng 11/2026"
    assert days_of("Doanh thu năm 2025", unit="year", back=0, year=2025) == "năm 2025"
    assert days_of("Doanh thu năm ngoái", unit="year", back=1, year_back=0) == "năm 2025"


def test_this_year_is_used_only_when_the_user_says_it():
    january = date(2027, 1, 5)
    read = asked(Period(unit="month", month=11, year_back=0))
    assert resolve(cleaned(read, ["Doanh thu tháng 11"], None).period, january).label == "tháng 11/2026"
    assert resolve(cleaned(read, ["Doanh thu tháng 11 năm nay"], None).period, january).label == "tháng 11/2027"


def test_a_carried_month_and_a_new_relative_one_are_asked_about():
    november = {"kind": "figures", "period": {"unit": "month", "month": 11}}
    assert days_of("Còn tháng này?", november, unit="month", back=0, month=11) is None
    assert days_of("Còn tháng này?", november, unit="month", back=0) == "tháng 12/2026"
    assert days_of("Cho xem cùng kỳ", november, unit="month", back=0, month=11) == "tháng 11/2026"


def test_this_month_last_year():
    assert span(unit="month", back=0, year_back=1)[2] == "tháng 12/2025"
    assert span(unit="quarter", back=1, year_back=1)[2] == "quý 3/2025"


@pytest.mark.parametrize(("text", "fields"), [
    ("doanh thu 7 ngày đầu tháng 11", {"unit": "day", "day": 1, "month": 11, "end_day": 7}),
    ("doanh thu nửa đầu tháng 11", {"unit": "day", "day": 1, "month": 11, "end_day": 15}),
    ("doanh thu nửa cuối tháng 11", {"unit": "day", "day": 16, "month": 11, "end_day": 30}),
    ("doanh thu quý III", {"unit": "quarter", "quarter": 3}),
    ("doanh thu tháng mười một", {"unit": "month", "month": 11}),
    ("doanh thu quý tư", {"unit": "quarter", "quarter": 4}),
    ("doanh thu 6 tháng đầu năm", {"unit": "month", "month": 1, "end_month": 6}),
    ("doanh thu sáu tháng cuối năm", {"unit": "month", "month": 7, "end_month": 12}),
    ("doanh thu nửa đầu năm", {"unit": "month", "month": 1, "end_month": 6}),
    ("doanh thu ba tháng gần đây", {"unit": "month", "count": 3}),
])
def test_numbers_written_as_words(text, fields):
    assert cleaned(asked(Period(**fields)), [text], None) is not None


@pytest.mark.parametrize(("question", "period", "first", "last"), [
    ("Nửa đầu tháng 10 thu được bao nhiêu?", {"unit": "month", "month": 10}, (10, 1), (10, 15)),
    ("doanh thu nua cuoi thang truoc", {"unit": "month", "back": 1}, (11, 16), (11, 30)),
    ("Doanh thu nửa đầu năm nay", {"unit": "year", "back": 0}, (1, 1), (6, 30)),
    ("Doanh thu 6 tháng cuối năm", {"unit": "year", "back": 0}, (7, 1), (12, 31)),
    ("Doanh thu nửa đầu tháng 10", {"unit": "day", "day": 1, "month": 10, "end_day": 15}, (10, 1), (10, 15)),
    ("Doanh thu nửa đầu năm", {"unit": "month", "month": 1, "end_month": 6}, (1, 1), (6, 30)),
    ("Doanh thu tháng 10", {"unit": "month", "month": 10}, (10, 1), (10, 31)),
])
def test_half_of_a_month_or_year_read_as_the_whole_is_made_a_half(question, period, first, last):
    # gpt-6-luna, one run of two on 08/12: "Nửa đầu tháng 10" read as October
    span = narrowed(resolve(Period(**period), TODAY), question)
    assert (span.first, span.last) == (date(2026, *first), date(2026, *last))


def test_each_period_of_a_comparison_has_its_own_half():
    question, october = "nửa đầu tháng 10 so với nửa cuối tháng 10", resolve(Period(unit="month", month=10), TODAY)
    assert narrowed(october, question).last.day == 15 and narrowed(october, question, 1).first.day == 16
    assert narrowed(october, "nửa đầu tháng 11 so với tháng 10", 1) == october


# --------------------------------------------------------------------------- comparing two periods

def month(number, year=2026):
    return resolve(Period(unit="month", month=number, year=year), TODAY)


def days(*numbers):
    return tuple(date(2026, *n) for n in numbers)


def test_two_full_months_are_compared_whole():
    window = align(month(10), date(2026, 10, 31), month(9), date(2026, 9, 30), FIRST, TODAY)
    assert (window.a, window.b) == (days((10, 1), (10, 31)), days((9, 1), (9, 30)))
    assert window.days is None and window.all_of_a and window.b_stops is None


def test_data_that_stops_shortens_both_periods():
    # the real ERP: the last invoice of November is the 14th; against the whole of October it would read "-61%"
    window = align(month(11), date(2026, 11, 14), month(10), date(2026, 10, 31), FIRST, TODAY)
    assert (window.a, window.b) == (days((11, 1), (11, 14)), days((10, 1), (10, 14)))
    assert window.days == 14 and window.all_of_a
    other = align(month(10), date(2026, 10, 31), month(11), date(2026, 11, 14), FIRST, TODAY)
    assert other.days == 14 and not other.all_of_a and other.b_stops == date(2026, 11, 14)


def test_a_running_month_is_compared_over_the_days_so_far():
    window = align(month(12), TODAY, month(11), date(2026, 11, 30), FIRST, TODAY)
    assert window.days == 7 and window.b == days((11, 1), (11, 7))


def test_a_few_days_without_sales_at_the_end_are_not_missing_data():
    assert align(month(10), date(2026, 10, 28), month(9), date(2026, 9, 30), FIRST, TODAY).days is None
    assert align(month(10), date(2026, 10, 27), month(9), date(2026, 9, 30), FIRST, TODAY).days == 27


def test_why_two_periods_cannot_be_compared():
    november = month(11), date(2026, 11, 14)
    assert align(*november, month(11, 2025), None, FIRST, TODAY) == "hệ thống chỉ có hóa đơn từ 01/08/2026"
    assert align(*november, month(1, 2027), None, FIRST, TODAY) == "kỳ đó chưa tới"
    assert align(*november, month(10), None, None, TODAY, "phiếu nhập") == "hệ thống chưa có phiếu nhập"
