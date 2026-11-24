"""Resolve explicit question dates conservatively before searching a single-date corpus.

Explicit requested periods are not silently mapped to their first/last day. Dates supplied
as business facts (registration, prior revenue, a filing already missed) are not necessarily
the requested legal lookup date. Ambiguous language remains a prompt-level clarification.
Document identifiers (e.g. 38/2019/QH14) are not treated as transaction dates.
"""

import calendar
import re
from datetime import date

ISO_DAY = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
LOCAL_DAY = re.compile(r"\b(?:ngày\s+)?(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b", re.IGNORECASE)
# A day right after "từ"/"kể từ" starts a span, as a quarter or a year is one: a supplied date inside it agrees.
SPAN_START = re.compile(r"(?:kể\s+)?từ\s+(?:ngày\s+)?$", re.IGNORECASE)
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


def resolve_question_date(question: str, supplied: date | None, today: date) -> tuple[date, bool]:
    """Return (date, needs_confirmation); only one explicit calendar day can be inferred."""
    chosen = supplied or today
    days: set[date] = set()
    span_starts: set[date] = set()
    masked = question
    invalid = False
    for pattern, iso in ((ISO_DAY, True), (LOCAL_DAY, False)):
        for match in pattern.finditer(question):
            a, b, c = map(int, match.groups())
            try:
                day = date(a, b, c) if iso else date(c, b, a)
            except ValueError:
                invalid = True
            else:
                days.add(day)
                if SPAN_START.search(question[: match.start()]):
                    span_starts.add(day)
            masked = masked.replace(match.group(), " " * len(match.group()), 1)
    if invalid or len(days) > 1:
        return chosen, True
    if days:
        explicit = next(iter(days))
        if supplied is not None and explicit in span_starts and supplied >= explicit:
            pass  # "từ ngày 1/1/2027 …" opens a span the supplied date is in (AGENT_ACTIONS_20261122 act_03)
        elif supplied is not None and explicit != supplied:
            return chosen, True
        else:
            chosen = explicit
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
        if not start <= chosen <= end:
            return chosen, True
    return chosen, False
