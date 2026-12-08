"""Periods of the store-figures flow (specs 2026-12-07-business-data-design §3-4, 2026-12-08-store-figures-design).
Pure: no database, no model.

A small model reads a period into Period; this module checks that the user wrote its numbers, turns it into days and
finds the days over which two periods can be compared.
"""

import calendar
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.modules.tax_qa.domain.product_resolution import normalized
from app.shared.periods import normal, span_label

VN = timezone(timedelta(hours=7))
GAP_DAYS = 3  # a longer gap between the last invoice and the end of a period reads as data that stops there


# --------------------------------------------------------------------------- what the model reads

class Period(BaseModel):
    model_config = ConfigDict(extra="forbid")
    unit: Literal["day", "week", "month", "quarter", "year"]
    back: int | None = None  # 0 "này", 1 "trước", "hôm qua"
    count: int | None = None  # "7 ngày qua", "3 tháng gần đây"
    day: int | None = None
    month: int | None = None
    quarter: int | None = None
    year: int | None = None
    year_back: int | None = None  # "tháng 11 năm ngoái" 1, "năm nay" 0
    end_day: int | None = None  # the last one of a range
    end_month: int | None = None
    end_year: int | None = None


_WORD_NUMBERS = {"một": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "sáu": 6, "bảy": 7, "bẩy": 7, "tám": 8,
                 "chín": 9, "mười": 10, "mười một": 11, "mười hai": 12, "giêng": 1, "chạp": 12,
                 "i": 1, "ii": 2, "iii": 3, "iv": 4}
_WORDS = "|".join(sorted(_WORD_NUMBERS, key=len, reverse=True))
_WORD_NUMBER = re.compile(rf"(?<!\w)(?:tháng|quý|quí|ngày)\s+({_WORDS})(?!\w)"
                          rf"|(?<!\w)({_WORDS})\s+(?:tháng|ngày|tuần)(?!\w)")


def numbers_in(text: str) -> set[int]:
    """Numbers the text writes, in digits or in the words a period uses ("quý III", "6 tháng đầu năm")."""
    text = normal(text)
    found = {int(n) for n in re.findall(r"\d+", text) if len(n) <= 4}
    found |= {_WORD_NUMBERS[a or b] for a, b in _WORD_NUMBER.findall(text)}
    words = normalized(text)
    if "nua dau nam" in words or "nua nam dau" in words:
        found |= {6}
    if "nua cuoi nam" in words or "nua nam cuoi" in words:
        found |= {6}
    if re.search(r"\b(?:dau nam|nam dau|dau thang)\b", words):
        found |= {1}
    if "nua dau thang" in words:
        found |= {15}
    if "cuoi thang" in words:
        found |= {16, 28, 29, 30, 31}
    if re.search(r"\b(?:cuoi nam|nam cuoi)\b", words):
        found |= {12} | {13 - n for n in found if 1 <= n <= 12}
    return found


_RELATIVE = re.compile(r"\b(?:nay|hien tai|truoc|qua|ngoai|vua|roi|kia|gan day|gan nhat|tu dau)\b")
_THIS_YEAR = re.compile(r"\bnam nay\b")
_PAST_YEAR = re.compile(r"\bnam (?:ngoai|truoc|kia|roi|qua|vua)\b")
_NAMED = ("day", "month", "quarter", "end_day", "end_month")


def known_numbers(texts: Iterable[str], previous: dict | None) -> set[int]:
    """Numbers the user wrote in `texts`, or that the question they continue was read with."""
    known = set().union(*(numbers_in(t) for t in texts))
    for period in ((previous or {}).get("period") or {}, (previous or {}).get("compare_period") or {}):
        known |= {period[k] for k in (*_NAMED, "count", "year", "end_year") if period.get(k) is not None}
    return known | {2000 + n for n in known if 20 <= n <= 99}  # "11/26"


def checked(period: Period | None, texts: list[str], previous: dict | None) -> Period | None:
    """The period with only what the user wrote: `texts` are this question and the one it continues, `previous` its
    reading. Fields without words for them are dropped (a small model fills "back": 0 beside "month": 10). ValueError
    when a month, quarter or day nobody wrote is all there is, or when two readings of the period are left."""
    if period is None:
        return None
    now, words, all_words = numbers_in(texts[0]), normalized(texts[0]), normalized(" ".join(texts))
    known, before = known_numbers(texts, previous), (previous or {}).get("period") or {}
    year_words = _PAST_YEAR if period.year_back else _THIS_YEAR
    drop = {k for k in ("year", "end_year", "count") if getattr(period, k) not in known}
    drop |= set() if year_words.search(all_words) or before.get("year_back") == period.year_back else {"year_back"}
    drop |= set() if _RELATIVE.search(words) or before.get("back") == period.back else {"back"}
    period = period.model_copy(update=dict.fromkeys(drop))
    relative = period.count is not None or period.back is not None
    named = {getattr(period, k) for k in _NAMED} - {None}
    if named and not named <= known:
        if not relative:
            raise ValueError("a number nobody wrote")
        period = period.model_copy(update=dict.fromkeys(_NAMED))  # "tháng trước" that the model also worked out
    elif relative and (named or (period.unit == "year" and (period.year or period.year_back is not None))):
        if named and not (named & now) - {period.count}:
            raise ValueError("a period carried over and a new one")
        return period.model_copy(update={"count": None, "back": None})
    return period.model_copy(update={"back": None}) if period.count is not None else period


# --------------------------------------------------------------------------- the period as days

@dataclass(frozen=True)
class Span:
    first: date
    last: date  # may be in the future: the period is still running
    kind: Literal["months", "week", "day", "days"]
    label: str


def vn_today() -> date:
    return datetime.now(VN).date()


def day_label(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def days_label(first: date, last: date) -> str:
    if first == last:
        return day_label(first)
    if (first.year, first.month) == (last.year, last.month):
        return f"{first:%d}–{day_label(last)}"
    return f"{first:%d/%m}–{day_label(last)}" if first.year == last.year else f"{day_label(first)}–{day_label(last)}"


def _add_months(first: date, months: int) -> date:
    index = first.year * 12 + first.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def _months(first: date, count: int) -> Span:
    last = _add_months(first, count) - timedelta(1)
    label = (span_label((first.month, last.month), first.year) if first.year == last.year
             else f"tháng {first.month}/{first.year}–{last.month}/{last.year}")
    return Span(first, last, "months", label)


def _days(first: date, last: date, kind: Literal["week", "day", "days"]) -> Span:
    if first > last:
        raise ValueError("a range that ends before it starts")
    name = {"week": "tuần", "day": "ngày", "days": "giai đoạn"}["day" if first == last else kind]
    return Span(first, last, kind, f"{name} {days_label(first, last)}")


def _recent(period: Period, today: date) -> Span | None:
    count = period.count
    if period.unit == "month" and 1 <= count <= 24:
        return _months(_add_months(today.replace(day=1), 1 - count), count)
    days = {"day": 1, "week": 7}.get(period.unit, 0) * count
    return _days(today - timedelta(days - 1), today, "days") if 1 <= days <= 366 else None


def _relative(period: Period, today: date) -> Span | None:
    back = period.back
    if not 0 <= back <= 366:
        return None
    if period.unit == "day":
        return _days(today - timedelta(back), today - timedelta(back), "day")
    if period.unit == "week":
        monday = today - timedelta(today.weekday() + 7 * back)
        return _days(monday, monday + timedelta(6), "week")
    size = {"month": 1, "quarter": 3, "year": 12}[period.unit]
    this = date(today.year, today.month - (today.month - 1) % size, 1)
    return _months(_add_months(this, -size * back), size)


def _in_year(period: Period) -> Callable[[int], Span] | None:
    """The named period as a function of the year it starts in, None when it does not name one."""
    if period.unit == "quarter" and period.quarter:
        if not 1 <= period.quarter <= 4:
            return None
        return lambda year: _months(date(year, 3 * period.quarter - 2, 1), 3)
    if period.unit == "month" and period.month:
        end = period.end_month or period.month
        if not (1 <= period.month <= 12 and 1 <= end <= 12):
            return None

        def months(year: int) -> Span:
            end_year = period.end_year or year + (end < period.month)  # "từ tháng 11 đến tháng 1"
            count = 12 * (end_year - year) + end - period.month + 1
            if count < 1:
                raise ValueError("a range that ends before it starts")
            return _months(date(year, period.month, 1), count)

        return months
    if period.unit == "day" and period.day and period.month:
        if period.end_day is None:
            return lambda year: _days(date(year, period.month, period.day), date(year, period.month, period.day), "day")
        end_month = period.end_month or period.month

        def days(year: int) -> Span:
            later = (end_month, period.end_day) < (period.month, period.day)  # "từ 20/12 đến 5/1"
            return _days(date(year, period.month, period.day),
                         date(period.end_year or year + later, end_month, period.end_day), "days")

        return days
    return None


def _try(make: Callable[[int], Span], year: int) -> Span | None:
    try:
        return make(year)
    except ValueError:  # 29/2 of an ordinary year, 31/2, a year out of range, a range that ends before it starts
        return None


def resolve(period: Period | None, today: date, near: date | None = None) -> Span | None:
    """The days of a period, None when it cannot be read. Without a year it is the last one that has started, or with
    `near` (the first day of the period it is compared with) the started one closest to it."""
    if period is None:
        return _months(today.replace(day=1), 1)
    if period.count is not None:
        return _recent(period, today)
    if period.back is not None:
        span = _relative(period, today)
        for _ in range(min(period.year_back or 0, 5) if span and period.unit != "year" else 0):  # "tháng này năm ngoái"
            span = last_year_span(span)
        return span
    year = period.year if period.year is not None else (
        today.year - period.year_back if period.year_back is not None else None)
    if period.unit == "year":
        end = period.end_year or year
        return _try(lambda y: _months(date(y, 1, 1), 12 * (end - y + 1)), year) if year and end >= year else None
    if period.unit == "day" and period.day and not period.month:  # "ngày 14": the last one
        months = [_add_months(today.replace(day=1), -n) for n in range(12)]
        dated = [period.model_copy(update={"month": m.month, "year": m.year}) for m in months]
        return next((s for p in dated if (s := resolve(p, today)) and s.first <= today), None)
    make = _in_year(period)
    if make is None:
        return None
    if year is None and period.end_year is not None:
        starts = [_try(make, y) for y in (period.end_year, period.end_year - 1)]
        return next((s for s in starts if s and s.last.year == period.end_year), None)
    if year is not None:
        return _try(make, year)
    if near is not None:
        found = [s for y in (near.year - 1, near.year, near.year + 1) if (s := _try(make, y)) and s.first <= today]
        return min(found, key=lambda s: abs((s.first - near).days), default=None)
    return next((s for y in range(today.year, today.year - 8, -1) if (s := _try(make, y)) and s.first <= today), None)


_HALF = re.compile(r"\bnua (?:(dau|cuoi) (thang|nam)|(thang|nam) (dau|cuoi))\b")


def narrowed(span: Span, question: str, which: int = 0) -> Span:
    """The half of a month or a year the question names, when the whole of it was read. `which`: 1 for the period
    compared with, whose half is the second one named."""
    words = re.sub(r"\b(?:6|sau) thang (dau|cuoi)(?: nam)?\b", r"nua \1 nam", normalized(question))
    halves = [(a or d, b or c) for a, b, c, d in _HALF.findall(words)]
    if which >= len(halves):
        return span
    part, unit = halves[which]
    if unit == "thang" and span == _months(span.first, 1):
        middle = span.first.replace(day=15)
        return _days(span.first, middle, "days") if part == "dau" else _days(middle + timedelta(1), span.last, "days")
    if unit == "nam" and span == _months(span.first, 12):
        return _months(span.first if part == "dau" else _add_months(span.first, 6), 6)
    return span


def one_step(by: str, span: Span) -> bool:
    """The period is one day, week or month, so a split by it is the figure itself."""
    return {"day": span.first == span.last, "week": span.last - timedelta(span.last.weekday()) <= span.first,
            "month": span.first.replace(day=1) == span.last.replace(day=1)}.get(by, False)


def previous_span(span: Span) -> Span:
    """The period of the same length right before."""
    if span.kind == "months":
        count = (span.last.year - span.first.year) * 12 + span.last.month - span.first.month + 1
        return _months(_add_months(span.first, -count), count)
    length = timedelta((span.last - span.first).days + 1)
    return _days(span.first - length, span.last - length, span.kind)


def last_year_span(span: Span) -> Span:
    if span.kind == "months":
        count = (span.last.year - span.first.year) * 12 + span.last.month - span.first.month + 1
        return _months(_add_months(span.first, -12), count)

    def year_before(day: date) -> date:
        return day.replace(year=day.year - 1, day=min(day.day, calendar.monthrange(day.year - 1, day.month)[1]))

    return _days(year_before(span.first), year_before(span.last), "day" if span.kind == "day" else "days")


# --------------------------------------------------------------------------- comparing two periods

@dataclass(frozen=True)
class Window:
    """The days of two periods that can be compared: whole when both are complete (`days` None), else the first `days`
    of each."""
    a: tuple[date, date]
    b: tuple[date, date]
    days: int | None
    all_of_a: bool  # the window holds everything there is of the first period
    b_stops: date | None  # the last day with data, when the second period's stops early


def covered(span: Span, last_day: date | None, today: date) -> date:
    """The last day of the period its figures stand for: today in a running one, the last day with data when that is
    more than GAP_DAYS before the end."""
    end = min(span.last, today)
    return last_day if last_day and (end - last_day).days > GAP_DAYS else end


def starts_late(span: Span, first_day: date | None) -> bool:
    return first_day is None or first_day > span.first + timedelta(GAP_DAYS)


def align(a: Span, last_a: date | None, b: Span, last_b: date | None, first_day: date | None, today: date,
          what: str = "hóa đơn") -> Window | str:
    """The window to compare (spec 2026-12-07 §4), or why there is none. `last_a`, `last_b` are the last days with data
    of the whole shop in each period, `first_day` its first one: a product nobody bought in the last week of a month is
    not data that stops."""
    if b.first > today:
        return "kỳ đó chưa tới"
    if starts_late(a, first_day) or starts_late(b, first_day):
        return f"hệ thống chỉ có {what} từ {day_label(first_day)}" if first_day else f"hệ thống chưa có {what}"
    end_a, end_b = covered(a, last_a, today), covered(b, last_b, today)
    days = None
    if (end_a, end_b) != (a.last, b.last):
        days = min((end_a - a.first).days, (end_b - b.first).days) + 1
        end_a, end_b = (min(s.first + timedelta(days - 1), s.last) for s in (a, b))
    return Window((a.first, end_a), (b.first, end_b), days, last_a is None or last_a <= end_a,
                  last_b if last_b and covered(b, last_b, today) < min(b.last, today) else None)
