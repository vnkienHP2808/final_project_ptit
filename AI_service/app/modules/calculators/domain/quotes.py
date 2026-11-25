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
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Literal

from app.shared.calculation import PERIOD_INPUTS
from app.shared.money import locate_vnd
from app.shared.periods import RELATIVE_YEARS, months_phrase, relative_year

# revenue and taxable_income set the rate and the amount; the four others make up the taxable income when the user
# gives it in parts (spec 2026-11-15 §10, 113/VBHN-VPQH Điều 7)
Field = Literal["revenue", "taxable_income", "cost", "other_income", "exempt_income", "loss_carried",
                "vat_input_other", "vat_carried", "pit_other", "employer_insurance"]
INCOME_PARTS = ("cost", "other_income", "exempt_income", "loss_carried")
# PERIOD_INPUTS (app.shared.calculation): the figures the "cần bổ sung" block of a period answer asks for (feedback
# 16/11: the user's answer was never read back): VAT input of services and other costs, VAT credit carried from the
# previous period, PIT withheld outside the payroll, the employer's social insurance (a CIT cost)
Bound = Literal["exact", "upper", "upper_exclusive", "lower", "lower_inclusive"]


def _phrases(text: str) -> frozenset[tuple[str, ...]]:
    return frozenset(tuple(p.split()) for p in text.split("|"))


# Add phrases only with a test (tests/unit/test_cit_quotes.py). Phrases are matched whole, longest first, so
# fragments ("giả", "định", "lẻ", "doanh" alone) are not words of the vocabulary.
SHARED_WORDS = _phrases("tổng|tính|thuế|tndn|của|doanh nghiệp|công ty|siêu thị|cửa hàng|bán lẻ")
FIELD_WORDS: dict[str, frozenset[tuple[str, ...]]] = {
    "revenue": _phrases("doanh thu|dt|chịu"),       # "doanh thu chịu thuế", "DT"; never "thu nhập"
    # never "doanh thu", never "chịu" ("thu nhập chịu thuế"), never "thu nhập" alone (accounting profit?)
    "taxable_income": _phrases("thu nhập tính thuế|tntt"),
    # never "giá vốn" or "lương" alone: one part of the costs is not the deductible costs
    "cost": _phrases("chi phí|cp|chi phí được trừ|các khoản chi được trừ|khoản chi được trừ|chi phí hợp lý|"
                     "chi phí hợp lệ|tổng chi phí|tổng chi phí được trừ"),
    "other_income": _phrases("thu nhập khác|các khoản thu nhập khác|khoản thu nhập khác"),
    "exempt_income": _phrases("thu nhập được miễn thuế|thu nhập miễn thuế|các khoản thu nhập được miễn thuế"),
    "loss_carried": _phrases("lỗ|khoản lỗ|các khoản lỗ|lỗ được kết chuyển|lỗ kết chuyển|lỗ chuyển sang|"
                             "được kết chuyển|kết chuyển|chuyển sang|từ|các năm trước|năm trước"),
    # period inputs: only the words that name the figure; the words that may describe it are DETAIL_WORDS
    "vat_input_other": _phrases("đầu vào|thuế đầu vào|đầu vào được khấu trừ"),
    "vat_carried": _phrases("chuyển sang|chuyển từ|kết chuyển|chuyển kỳ|chuyển kỳ trước|chuyển từ kỳ trước|"
                            "kỳ trước chuyển sang|còn được khấu trừ|chưa khấu trừ hết|chưa được khấu trừ hết"),
    "pit_other": _phrases("ngoài bảng lương|ngoài lương|ngoài tiền lương|ngoài bảng tính lương"),
    "employer_insurance": _phrases("bhxh|bhyt|bhtn|kpcđ|bảo hiểm|bảo hiểm xã hội|bảo hiểm y tế|bảo hiểm thất nghiệp|"
                                   "kinh phí công đoàn"),
}
# Words that may describe a period input but never name it alone ("tiền điện 5 triệu" is a cost, not its VAT).
DETAIL_WORDS: dict[str, frozenset[tuple[str, ...]]] = {
    "vat_input_other": _phrases(
        "gtgt|vat|giá trị gia tăng|được khấu trừ|khấu trừ|của|các|và|hóa đơn|mua|mua vào|dịch vụ|mua dịch vụ|"
        "chi phí|chi phí khác|khác|tiền|điện|nước|điện nước|thuê|thuê nhà|mặt bằng|thuê mặt bằng|vận chuyển|"
        "internet|viễn thông|quảng cáo|sửa chữa|trong|trong kỳ|kỳ này|ngoài|phiếu nhập|phiếu nhập hàng|nhập hàng|"
        "không qua|số|số thuế"),
    "vat_carried": _phrases(
        "gtgt|vat|giá trị gia tăng|thuế đầu vào|đầu vào|số|số thuế|còn|được|khấu trừ|kỳ trước|kỳ sau|kỳ này|từ|"
        "sang|của|tháng trước|quý trước|trước|chuyển"),
    "pit_other": _phrases(
        "tncn|thu nhập cá nhân|đã khấu trừ|khấu trừ|đã|của|các|khoản|khoản khác|trả|khi trả|cho|người lao động|"
        "nhân viên|cá nhân|và|tiền|thưởng|tiền thưởng|hoa hồng|thù lao|dịch vụ|trong kỳ|thu nhập|thu nhập khác"),
    "employer_insurance": _phrases(
        "doanh nghiệp đóng|phần doanh nghiệp|công ty đóng|đóng|phần|của|và|các|khoản|tiền|cho|người lao động|"
        "nhân viên|chi|chi phí|trích|phía|bên|xã hội|y tế|thất nghiệp|số|số tiền"),
}
# A taxable_income quote that uses SHARED_WORDS must name its field ("thu nhập tính thuế"/"TNTT"); one with only a
# number, a year, fillers or a loss/qualifier ("500 triệu", "năm 2026 là 500 triệu") is fine: the fact gives the field.
NAMED_FIELD_REQUIRED = frozenset({"taxable_income", *INCOME_PARTS, *PERIOD_INPUTS})
# "không có thu nhập khác", "không có số chuyển kỳ trước": read as 0
NONE_FIELDS = frozenset({*INCOME_PARTS, *PERIOD_INPUTS})
# "không có thu nhập khác", "chưa có lỗ": a part given as none (read_amount returns 0 for it)
NONE_WORDS = _phrases("không có|chưa có|không phát sinh|chưa phát sinh|không")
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
_BARE_ZERO = re.compile(r"(?<![\d.,])0\s*$")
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
    months: tuple[int, int] | None = None  # "quý 3", "tháng 7-9": read only when the caller allows months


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
    for size in (7, 6, 5, 4, 3, 2, 1):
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
                tax_year: int | None = None, months: bool = False) -> QuoteAmount | None:
    """The single amount of a user quote for that field, or None when any word of it is not understood.

    The amount is located with app.shared.money.locate_vnd, and its extra refusals are kept deliberately: they only
    ever turn a reading into a refusal. The years seen are returned for the caller to check against the period.
    `current_year` (and the `tax_year` asked) turn on the conversation reading of the module doc. `months` lets one
    quarter or run of months (app.shared.periods.months_phrase) stand in the quote; it is returned, never ignored.
    An income part given as none ("không có thu nhập khác") reads as 0.
    """
    text = unicodedata.normalize("NFC", quote or "").lower()
    if field in NONE_FIELDS:
        # a zero needs no unit: "chuyển từ kỳ trước: 0" is none (any other bare number still refuses)
        text = _BARE_ZERO.sub("0 đồng", text)
    span = None
    if months:
        found = months_phrase(text)
        if found is not None:
            span, year, start, end = found
            text = text[:start] + (f" năm {year} " if year else " ") + text[end:]
    try:
        amount = _read_amount(text, field, _Periods(current_year, tax_year))
        if amount is None and field in NONE_FIELDS:
            amount = _read_none(text, field, _Periods(current_year, tax_year))
    except _Refused:
        return None
    return amount if amount is None or span is None else replace(amount, months=span)


def _read_none(text: str, field: Field, periods: _Periods) -> QuoteAmount | None:
    """0 for an income part the quote says there is none of, every word understood; else None."""
    if "?" in text or locate_vnd(text) is not None:
        return None
    tokens = [t for t in _tokens(text, len(text), len(text)) or [] if t.kind != "amount"]
    vocabulary = SHARED_WORDS | FIELD_WORDS[field] | DETAIL_WORDS.get(field, frozenset()) | FILLER_WORDS
    years: set[int] = set()
    negated = named = False
    i = 0
    while i < len(tokens):
        if tokens[i].kind == "sep":
            i += 1
            continue
        year = _year_at(tokens, i)
        if year is not None:
            years.add(year)
            i += 2
            continue
        period = periods.at(tokens, i)
        if period is not None:
            years.update({period[1]} - {None})
            i += period[0]
            continue
        size = _phrase_at(tokens, i, NONE_WORDS) if not negated else 0
        if size:
            negated = True
            i += size
            continue
        size = _phrase_at(tokens, i, vocabulary)
        if not size:
            return None
        named |= tuple(t.text for t in tokens[i:i + size]) in FIELD_WORDS[field]
        i += size
    if not (negated and named):
        return None
    return QuoteAmount(Decimal(0), "exact", False, False, frozenset(years))


def _read_amount(text: str, field: Field, periods: _Periods) -> QuoteAmount | None:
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

    vocabulary = (SHARED_WORDS | FIELD_WORDS[field] | DETAIL_WORDS.get(field, frozenset()) | FILLER_WORDS
                  | HYPOTHETICAL_WORDS)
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
        shared |= phrase in SHARED_WORDS or phrase in DETAIL_WORDS.get(field, frozenset())
        i += size
        if (phrase in FIELD_WORDS[field] and i < len(before) and before[i].kind == "number"
                and _YEAR.fullmatch(before[i].text)):
            years.add(int(before[i].text))  # "DT 2026 14 tỷ": a year right after the field's name is its year
            i += 1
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
