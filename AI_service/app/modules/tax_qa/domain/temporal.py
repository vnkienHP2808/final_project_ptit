"""Resolve explicit question dates before searching a single-date corpus.

A day or a period the question asks about decides the date searched; the agent is told it came from the question and
says so in the answer (agent.date_line). Only a date that does not exist is asked back (17/12: a bare "Cần xác nhận
ngày áp dụng" was the whole answer whenever a question named another day). Dates supplied as business facts
(registration, prior revenue, a filing already missed) and the day a law took effect are not the lookup date.
Document identifiers (e.g. 38/2019/QH14) are not treated as transaction dates.
"""

import calendar
import re
from datetime import date

ISO_DAY = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
LOCAL_DAY = re.compile(r"\b(?:ngày\s+)?(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b", re.IGNORECASE)
# A day right after "từ"/"kể từ" starts a span, as a quarter or a year is one: a supplied date inside it agrees.
SPAN_START = re.compile(r"(?:kể\s+)?từ\s+(?:ngày\s+)?$", re.IGNORECASE)
# The day a law took effect or was issued: "có hiệu lực từ 01/07/2026", "tới 01/07/2026 luật mới có hiệu lực".
LAW_DAY_BEFORE = re.compile(r"(?:hiệu lực|thi hành|ban hành|công bố)(?:\s+(?:thi hành|kể|từ|vào|ngày))*\s*$",
                            re.IGNORECASE)
LAW_DAY_AFTER = re.compile(r"\s*(?:(?!đang\b|còn\b|vẫn\b|hết\b)[^\s,.;?!]+\s+){0,4}?(?:có hiệu lực|được thi hành)",
                           re.IGNORECASE)
PERIOD = re.compile(
    r"\bquý\s+(IV|III|II|I|[1-4])\s+(?:năm\s+)?(20\d{2})\b"
    r"|\btháng\s+(\d{1,2})\s+(?:năm\s+|/)(20\d{2})\b"
    r"|\bnăm\s+(20\d{2})\b",
    re.IGNORECASE,
)


def requested_period(text: str, start: int) -> bool:
    prefix = re.split(r"[.!?;]\s+|\n+", text[:start])[-1].strip()
    if re.search(r"chưa nộp|nộp thừa|được cấp|thành lập|đăng ký|doanh thu|hoạt động đủ", prefix, re.IGNORECASE):
        return False
    return not prefix or bool(
        re.search(r"(?:quy định|thuế suất|tra cứu|áp dụng|sổ|thuế|tại|vào|trong)\s*$", prefix, re.IGNORECASE)
    )


def question_days(question: str) -> list[date]:
    """The valid calendar days the question names, in order."""
    days = set()
    for pattern, iso in ((ISO_DAY, True), (LOCAL_DAY, False)):
        for match in pattern.finditer(question):
            a, b, c = map(int, match.groups())
            try:
                days.add(date(a, b, c) if iso else date(c, b, a))
            except ValueError:
                continue
    return sorted(days)


def resolve_question_date(question: str, supplied: date | None, today: date) -> tuple[date, bool]:
    """Return (date, needs_confirmation). Several days in one question are what it asks about (a comparison, steps of
    one deal): the search takes the supplied date, else the named day nearest today, and the agent is told every day
    (agent.date_line). One named day is the day searched; a period not holding the date gives its nearest day."""
    chosen = supplied or today
    days: set[date] = set()
    span_starts: set[date] = set()
    masked = question
    for pattern, iso in ((ISO_DAY, True), (LOCAL_DAY, False)):
        for match in pattern.finditer(question):
            a, b, c = map(int, match.groups())
            try:
                day = date(a, b, c) if iso else date(c, b, a)
            except ValueError:
                return chosen, True
            masked = masked.replace(match.group(), " " * len(match.group()), 1)
            before = question[: match.start()]
            if day <= chosen and (LAW_DAY_BEFORE.search(before) or LAW_DAY_AFTER.match(question, match.end())):
                continue  # in force already: the law of the date asked holds it
            days.add(day)
            if SPAN_START.search(before):
                span_starts.add(day)
    periods = []
    for match in PERIOD.finditer(masked):
        quarter, q_year, month, m_year, year = match.groups()
        if not requested_period(masked, match.start()):
            continue
        if year and re.search(
            r"(?:luật|nghị định|thông tư|văn bản|ban hành|sửa đổi|hợp nhất)\s*$",
            masked[max(0, match.start() - 35) : match.start()],
            re.IGNORECASE,
        ):
            continue
        if quarter:
            q = {"i": 1, "ii": 2, "iii": 3, "iv": 4}.get(quarter.lower()) or int(quarter)
            start = date(int(q_year), q * 3 - 2, 1)
            end = date(int(q_year), q * 3, calendar.monthrange(int(q_year), q * 3)[1])
        elif month:
            if not 1 <= int(month) <= 12:
                return chosen, True
            start = date(int(m_year), int(month), 1)
            end = date(int(m_year), int(month), calendar.monthrange(int(m_year), int(month))[1])
        else:
            start, end = date(int(year), 1, 1), date(int(year), 12, 31)
        periods.append((start, end))
    if len(days) > 1:
        return supplied or min(max(today, min(days)), max(days)), False
    if days:
        explicit = next(iter(days))
        if supplied is not None and explicit in span_starts and supplied >= explicit:
            return supplied, False  # "từ ngày 1/1/2027 …" opens a span the date is in (AGENT_ACTIONS_20261122 act_03)
        return explicit, False
    nearest = [min(max(chosen, start), end) for start, end in periods]
    return min(nearest, key=lambda day: abs(day - chosen), default=chosen), False
