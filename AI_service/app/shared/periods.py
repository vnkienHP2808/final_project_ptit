"""Tax years of the periods users write (plan 2026-11-12-cit-calculator-chat-phase2). Pure, no I/O.

A period is read as one calendar year or not at all:
- one explicit 4-digit year ("năm 2025", "2025");
- a relative year, only when the year the user spoke in is known: "năm nay" is that year, "năm ngoái" the one
  before. "năm trước" is the year before *now* or the year before *the year asked*; it is read only when those
  are the same year (the tax year asked is the current year), else refused;
- never a part of a year: a period naming a quarter or a month ("quý 3 năm 2026", "6 tháng đầu năm") is no year,
  so a quarterly figure is never taken for the whole year's.
"""

import re
import unicodedata

_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
_PART_OF_YEAR = re.compile(r"(?<!\w)(?:quý|quí|tháng)(?!\w)")
RELATIVE_YEARS = {"năm nay": 0, "năm ngoái": -1, "năm trước": -1}
ANCHORED = frozenset({"năm trước"})  # "the year before": of now, or of the year asked
# A period that says "per year" without naming one ("Doanh thu năm của doanh nghiệp khoảng 5 tỷ", live 12/11)
ANNUAL = frozenset({"", "năm", "hằng năm", "hàng năm", "mỗi năm", "một năm", "cả năm"})


def normal(text: str | None) -> str:
    return " ".join(unicodedata.normalize("NFC", text or "").lower().split())


def part_of_year(period: str | None) -> bool:
    return bool(_PART_OF_YEAR.search(normal(period)))


def relative_year(phrase: str, current_year: int | None, tax_year: int | None) -> int | None:
    """The year of a relative phrase, None when it is not one or cannot be anchored."""
    phrase = normal(phrase)
    if current_year is None or phrase not in RELATIVE_YEARS:
        return None
    if phrase in ANCHORED and tax_year != current_year:
        return None
    return current_year + RELATIVE_YEARS[phrase]


def period_year(period: str | None, current_year: int | None = None, tax_year: int | None = None) -> int | None:
    """The single calendar year a period names, else None (see module doc)."""
    text = normal(period)
    if part_of_year(text):
        return None
    years = set(_YEAR.findall(text))
    if years:
        return int(years.pop()) if len(years) == 1 else None
    return relative_year(text, current_year, tax_year)


def undated(period: str | None) -> bool:
    """No year and no part of a year: absent, blank or only "per year"."""
    return normal(period) in ANNUAL


# --- months of a year (spec 2026-11-15 §10, phase 2): a quarter or a run of months, for a provisional estimate.
# Allow-list: "quý 3", "quý III", "tháng 7", "tháng 7, 8, 9", "tháng 7 và 8", "tháng 7-9", "(từ) tháng 7 đến (tháng) 9",
# each optionally followed by "/2026" or "năm 2026". Anything else naming a quarter or a month is not read.
_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4}
_QUARTER = re.compile(r"(?<!\w)(?:quý|quí)\s+([1-4]|iv|iii|ii|i)(?!\w)")
_MONTHS = re.compile(r"(?<!\w)(?:từ\s+)?tháng\s+(\d{1,2})((?:\s*(?:,|và|-|–|đến|tới)\s*(?:tháng\s+)?\d{1,2}(?!\d))*)")
_MONTH_YEAR = re.compile(r"\s*(?:/\s*|năm\s+)((?:19|20)\d{2})(?!\d)")
_NUMBER = re.compile(r"\d{1,2}")


def months_phrase(text: str) -> tuple[tuple[int, int], int | None, int, int] | None:
    """((first month, last month), year written with it or None, start, end) of the first quarter or month run in
    an already normalised text; None when there is none or it is not a run of consecutive months."""
    quarter, months = _QUARTER.search(text), _MONTHS.search(text)
    found = min((m for m in (quarter, months) if m), key=lambda m: m.start(), default=None)
    if found is None:
        return None
    if found is quarter:
        q = int(found.group(1)) if found.group(1).isdigit() else _ROMAN[found.group(1)]
        span = (3 * q - 2, 3 * q)
    else:
        numbers = [int(found.group(1)), *map(int, _NUMBER.findall(found.group(2)))]
        ranged = len(numbers) == 2 and re.search(r"-|–|đến|tới", found.group(2))
        if not all(1 <= n <= 12 for n in numbers):
            return None
        if ranged:
            numbers = list(range(numbers[0], numbers[1] + 1)) if numbers[0] <= numbers[1] else []
        if not numbers or numbers != list(range(numbers[0], numbers[0] + len(numbers))):
            return None
        span = (numbers[0], numbers[-1])
    end = found.end()
    year = _MONTH_YEAR.match(text, end)
    if year:
        return span, int(year.group(1)), found.start(), year.end()
    return span, None, found.start(), end


def months_asked(text: str | None) -> tuple[tuple[int, int], int | None] | None:
    """The months and year (or None) a question asks about, when it names exactly one quarter or run of months."""
    text = normal(text)
    found = months_phrase(text)
    if found is None:
        return None
    other = months_phrase(text[found[3]:])
    if other is not None and other[0] != found[0]:
        return None  # two different spans ("quý 2 và quý 3"): not one period
    return found[0], found[1]


def span_label(months: tuple[int, int], year: int) -> str:
    first, last = months
    if (first, last) == (1, 12):
        return f"năm {year}"
    if first % 3 == 1 and last == first + 2:
        return f"quý {(first + 2) // 3}/{year}"
    if first == last:
        return f"tháng {first}/{year}"
    return f"tháng {first}–{last}/{year}"
