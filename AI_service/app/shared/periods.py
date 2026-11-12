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
