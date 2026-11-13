"""Allow-list reading of a user's amount quote (calculator addendum, Task 1). No I/O.

The calculator computes from a quote only when it understands every word of it:
- app.shared.money.locate_vnd finds the single amount. Its own extra refusals ("2 tỷ rưỡi", "2 tỷ 500", a word it
  does not allow after the amount, a foreign currency) are kept on purpose: they can only turn a reading into a refusal;
- right before the amount there may be one qualifier, or (taxable income) one loss word, never both;
- every other word before the amount must be a phrase of that field's vocabulary; a 4-digit year counts only right
  after "năm"/"kỳ", and "năm"/"kỳ" only before a year; any other number refuses;
- after the amount only currency words and "năm <year>" may follow.
Anything else is None, and the caller asks the user again. The caller checks the years against the period.

Conversation reading (plan 2026-11-12-cit-calculator-chat-phase2), only when the caller passes `current_year`, the
year the user spoke in: a relative year ("năm nay", "năm ngoái", "năm trước") counts as the year
app.shared.periods resolves it to (an unanchored "năm trước" refuses), and one "per year" phrase ("năm" not before
a year, "hằng năm", "mỗi năm", ...) may stand before or after the amount without naming a year. Without
`current_year` the reading is the strict one above.
"""

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from app.shared.money import locate_vnd
from app.shared.periods import RELATIVE_YEARS, relative_year

Field = Literal["revenue", "taxable_income"]
Bound = Literal["exact", "upper", "upper_exclusive", "lower", "lower_inclusive"]


def _phrases(text: str) -> frozenset[tuple[str, ...]]:
    return frozenset(tuple(p.split()) for p in text.split("|"))


# Add phrases only with a test (tests/unit/test_cit_quotes.py). Phrases are matched whole, longest first, so
# fragments ("giả", "định", "lẻ", "doanh" alone) are not words of the vocabulary.
SHARED_WORDS = _phrases("tổng|tính|thuế|tndn|của|doanh nghiệp|công ty|siêu thị|cửa hàng|bán lẻ")
FIELD_WORDS: dict[str, frozenset[tuple[str, ...]]] = {
    "revenue": _phrases("doanh thu|chịu"),          # "doanh thu chịu thuế"; never "thu nhập"
    # never "doanh thu", never "chịu" ("thu nhập chịu thuế"), never "thu nhập" alone (accounting profit?)
    "taxable_income": _phrases("thu nhập tính thuế|tntt"),
}
# A taxable_income quote that uses SHARED_WORDS must name its field ("thu nhập tính thuế"/"TNTT"); one with only a
# number, a year, fillers or a loss/qualifier ("500 triệu", "năm 2026 là 500 triệu") is fine: the fact gives the field.
NAMED_FIELD_REQUIRED = frozenset({"taxable_income"})
FILLER_WORDS = _phrases("là|đạt|được|đạt được|đã|xác định|có")
HYPOTHETICAL_WORDS = _phrases("nếu|giả sử|giả định")
CURRENCY_WORDS = frozenset({"đồng", "vnđ", "vnd", "đ"})
PERIOD_WORDS = frozenset({"năm", "kỳ"})  # only right before a year
# Qualifiers, allowed only as the words right before the amount: (words, bound, approximate)
QUALIFIERS: tuple[tuple[tuple[str, ...], Bound, bool], ...] = (
    (("khoảng", "chừng"), "exact", True),
    (("xấp", "xỉ"), "exact", True),
    (("không", "quá"), "upper", False),
    (("tối", "đa"), "upper", False),
    (("ít", "nhất"), "lower_inclusive", False),
    (("tối", "thiểu"), "lower_inclusive", False),
    (("khoảng",), "exact", True),
    (("gần",), "exact", True),
    (("tầm",), "exact", True),
    (("dưới",), "upper_exclusive", False),
    (("trên",), "lower", False),
    (("hơn",), "lower", False),
)
LOSS_WORDS = frozenset({"lỗ", "âm"})  # taxable_income only, optionally after "bị", right before the amount
LOSS_PREFIX = "bị"
RELATIVE_PHRASES = _phrases("|".join(RELATIVE_YEARS))
ANNUAL_WORDS = _phrases("năm|hằng năm|hàng năm|mỗi năm|một năm|cả năm")

_TOKEN = re.compile(r"(?P<number>\d[\d.,]*\d|\d)|(?P<word>[^\W\d_]+)|(?P<sep>[,.;:()!\n\r])|(?P<other>\S)")
_YEAR = re.compile(r"(?:19|20)\d{2}")
# "2.500 tỷ": 2,5 nghìn tỷ or a mistyped 2,5 tỷ; the calculator refuses (app.shared.money is unchanged)
_AMBIGUOUS_TY = re.compile(r"(?<![\d.,])\d{1,3}\.\d{3}\s*(?:tỷ|ty)(?!\w)")


@dataclass(frozen=True)
class QuoteAmount:
    value: Decimal
    bound: Bound
    approximate: bool
    loss: bool
    years: frozenset[int] = frozenset()  # every "năm/kỳ <year>" of the quote
    hypothetical: bool = False                                  # "nếu", "giả sử", "giả định"


@dataclass(frozen=True)
class _Token:
    kind: str  # number | word | sep | other | amount
    text: str


def _tokens(text: str, start: int, end: int) -> list[_Token] | None:
    """Tokens with the amount span [start, end) as one "amount" token; None when a token straddles the span."""
    out: list[_Token] = []
    placed = False
    for m in _TOKEN.finditer(text):
        if m.end() <= start or m.start() >= end:
            if m.start() >= end and not placed:
                out.append(_Token("amount", text[start:end]))
                placed = True
            out.append(_Token(m.lastgroup or "other", m.group()))
        elif m.start() >= start and m.end() <= end:
            continue  # inside the amount
        else:
            return None
    if not placed:
        out.append(_Token("amount", text[start:end]))
    return out


def _year_at(tokens: list[_Token], i: int, words: frozenset[str] = PERIOD_WORDS) -> int | None:
    """The year of "<period word> <year>" starting at i, else None."""
    if (tokens[i].kind == "word" and tokens[i].text in words and i + 1 < len(tokens)
            and tokens[i + 1].kind == "number" and _YEAR.fullmatch(tokens[i + 1].text)):
        return int(tokens[i + 1].text)
    return None


def _phrase_at(tokens: list[_Token], i: int, vocabulary: frozenset[tuple[str, ...]]) -> int:
    """Length of the longest vocabulary phrase of word tokens starting at i, 0 when none."""
    for size in (4, 3, 2, 1):
        words = tokens[i:i + size]
        if len(words) == size and all(t.kind == "word" for t in words) and tuple(t.text for t in words) in vocabulary:
            return size
    return 0


class _Periods:
    """Conversation reading of relative years and one "per year" phrase; inert without current_year."""

    def __init__(self, current_year: int | None, tax_year: int | None) -> None:
        self.current_year, self.tax_year, self.annual_seen = current_year, tax_year, False

    def at(self, tokens: list[_Token], i: int) -> tuple[int, int | None] | None:
        """(tokens used, year or None) of a relative year or a "per year" phrase at i; None when there is none.
        Raises _Refused for an unanchored relative year or a second "per year" phrase ("năm năm" is "five years")."""
        if self.current_year is None:
            return None
        size = _phrase_at(tokens, i, RELATIVE_PHRASES)
        if size:
            year = relative_year(" ".join(t.text for t in tokens[i:i + size]), self.current_year, self.tax_year)
            if year is None:
                raise _Refused
            return size, year
        size = _phrase_at(tokens, i, ANNUAL_WORDS)
        if size and _year_at(tokens, i + size - 1) is None:
            if self.annual_seen:
                raise _Refused
            self.annual_seen = True
            return size, None
        return None


class _Refused(Exception):
    pass


def read_amount(quote: str, field: Field, current_year: int | None = None,
                tax_year: int | None = None) -> QuoteAmount | None:
    """The single amount of a user quote for that field, or None when any word of it is not understood.

    The amount is located with app.shared.money.locate_vnd, and its extra refusals are kept deliberately: they only
    ever turn a reading into a refusal. The years seen are returned for the caller to check against the period.
    `current_year` (and the `tax_year` asked) turn on the conversation reading of the module doc.
    """
    try:
        return _read_amount(quote, field, _Periods(current_year, tax_year))
    except _Refused:
        return None


def _read_amount(quote: str, field: Field, periods: _Periods) -> QuoteAmount | None:
    text = unicodedata.normalize("NFC", quote or "").lower()
    if "?" in text:
        return None  # a question is not an answer
    located = locate_vnd(text)
    if located is None:
        return None
    parsed, start, end = located
    if _AMBIGUOUS_TY.search(text[start:end]):
        return None
    tokens = _tokens(text, start, end)
    if tokens is None:
        return None
    at = next(i for i, t in enumerate(tokens) if t.kind == "amount")
    if at and tokens[at - 1].text == "(":
        return None  # accounting writes a negative as "(500 triệu)"
    before, after = tokens[:at], tokens[at + 1:]

    # the words right before the amount: one qualifier, or (taxable income) a loss word, never both
    bound: Bound = "exact"
    approximate = loss = False
    for words, kind, approx in QUALIFIERS:
        if len(before) >= len(words) and tuple(t.text for t in before[-len(words):]) == words:
            bound, approximate = kind, approx
            before = before[:-len(words)]
            break
    else:
        if field == "taxable_income" and before and before[-1].text in LOSS_WORDS:
            loss = True
            before = before[:-1]
            if before and before[-1].text == LOSS_PREFIX:
                before = before[:-1]

    vocabulary = SHARED_WORDS | FIELD_WORDS[field] | FILLER_WORDS | HYPOTHETICAL_WORDS
    years: set[int] = set()
    hypothetical = named = shared = False
    i = 0
    while i < len(before):
        if before[i].kind == "sep":
            i += 1
            continue
        year = _year_at(before, i)
        if year is not None:
            years.add(year)
            i += 2
            continue
        period = periods.at(before, i)
        if period is not None:
            years.update({period[1]} - {None})
            i += period[0]
            continue
        size = _phrase_at(before, i, vocabulary)
        if not size:
            return None  # an unknown word or fragment, a stray qualifier or loss word, a symbol, a bare number
        phrase = tuple(t.text for t in before[i:i + size])
        hypothetical |= phrase in HYPOTHETICAL_WORDS
        named |= phrase in FIELD_WORDS[field]
        shared |= phrase in SHARED_WORDS
        i += size
    if field in NAMED_FIELD_REQUIRED and shared and not named:
        return None  # "thu nhập của công ty", "tính thuế 500 triệu": not said to be the taxable income
    i = 0
    while i < len(after):
        token = after[i]
        year = _year_at(after, i, frozenset({"năm"}))  # after the amount only "năm <year>"
        period = periods.at(after, i) if year is None else None
        if year is not None:
            years.add(year)
            i += 2
        elif period is not None:
            years.update({period[1]} - {None})
            i += period[0]
        elif token.kind == "sep" or (token.kind == "word" and token.text in CURRENCY_WORDS):
            i += 1
        else:
            return None
    return QuoteAmount(parsed.value, bound, approximate, loss, frozenset(years), hypothetical)
