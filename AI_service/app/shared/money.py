"""Deterministic reading and writing of Vietnamese money amounts and percentages (calculator spec 7).

The reader never guesses: anything it cannot read with certainty is None, and the caller asks the user again.
"""

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Literal

UNITS = {"tỷ": Decimal(10) ** 9, "tỉ": Decimal(10) ** 9, "triệu": Decimal(10) ** 6,
         "nghìn": Decimal(10) ** 3, "ngàn": Decimal(10) ** 3}
UNIT_RANK = {"tỷ": 3, "tỉ": 3, "triệu": 2, "nghìn": 1, "ngàn": 1}
APPROXIMATE = ("khoảng chừng", "trên dưới", "khoảng", "gần", "xấp xỉ", "tầm", "ước tính", "ước", "chừng", "cỡ",
               "độ")
UPPER = ("dưới", "không quá", "tối đa", "chưa đến", "chưa tới", "không vượt quá")
LOWER = ("trên", "hơn", "vượt")
LOWER_INCLUSIVE = ("ít nhất", "tối thiểu", "từ")
# Bound words that are never a plain preposition: anywhere in the window but not right before the number, the
# calculator cannot tell what they bound ("ít nhất cũng 2 tỷ"), so parse_vnd refuses.
STRONG_BOUND = ("ít nhất", "tối thiểu", "tối đa", "không quá", "không vượt quá", "chưa đến", "chưa tới")
_QUALIFIERS = sorted(((w, kind) for kind, words in (("approximate", APPROXIMATE), ("upper", UPPER),
                                                     ("lower", LOWER), ("lower_inclusive", LOWER_INCLUSIVE))
                      for w in words), key=lambda item: -len(item[0]))
_WINDOW = 30
_CLAUSE_BREAK = re.compile(r"[,;:()\n]|\.\s")
_NUMBER = r"\d[\d.,]*\d|\d"
_TOKEN = re.compile(
    rf"(?P<number>{_NUMBER})\s*(?P<unit>tỷ|tỉ|triệu|nghìn|ngàn)?(?P<tail>\s*(?:đồng|vnđ|vnd|đ)(?![\wà-ỹ]))?",
    re.IGNORECASE,
)
_PERCENT = re.compile(r"(?P<number>\d+(?:[.,]\d+)?)\s*%")
_GROUPED = re.compile(r"\d{1,3}(?:\.\d{3})+")
_MONEY_SUFFIX = re.compile(r"(?:tr|k|ng|tỏi|củ|m|b|ty)(?![\wà-ỹ])", re.IGNORECASE)
_CITATION_WORD = re.compile(r"(?<![\wà-ỹ])(?:điều|khoản|điểm|mục|phụ lục)\s*$", re.IGNORECASE)
_CLAUSE_LABEL = re.compile(r"\d{1,3}[^\W\d_km](?![\wà-ỹ])", re.IGNORECASE)  # "10a", "2b", "4đ"; k and m stay money
_WORD_AFTER = re.compile(r"\s*([\wà-ỹ]+)", re.IGNORECASE)
_CURRENCY_WORDS = {"đồng", "vnđ", "vnd", "đ"}
_SPOKEN_FRACTIONS = {"rưỡi", "mốt", "lẻ", "hai", "ba"}
# Words that may follow an amount the calculator reads (parse_vnd); anything else ("trở lên", "hơn", "mấy", "USD",
# "đô", "(khoảng)") makes the amount unreadable. scan_amounts (the answer check) does not apply this list.
_ALLOWED_AFTER = {"đồng", "vnđ", "vnd", "đ", "năm", "cho", "thì", "và", "là", "của", "trong", "từ", "tại", "theo"}
_END_PUNCT = ".,;:!?)"
_PERCENT_AFTER = re.compile(r"\s*\d+(?:[.,]\d+)?\s*%")
_FOREIGN_BEFORE = re.compile(r"(?:(?<![\wà-ỹ])(?:usd|eur|euro|đô|yên|nhân dân tệ|tệ)|[$€¥£])\s*$", re.IGNORECASE)
_POST_QUALIFIERS = ("trở lên", "đổ lại", "có lẻ", "lẻ", "mấy", "ngoài", "hơn", "chút", "chừng", "khoảng")
Bound = Literal["exact", "upper", "lower", "lower_inclusive"]


@dataclass(frozen=True)
class ParsedAmount:
    value: Decimal
    approximate: bool = False
    bound: Bound = "exact"
    text: str = ""


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _number(raw: str, has_unit: bool) -> Decimal | None:
    try:
        if "," in raw:
            if raw.count(",") > 1:
                return None
            whole, fraction = raw.split(",")
            if not fraction.isdigit() or len(fraction) == 3 or not has_unit:
                return None  # "1,200" may be English thousands; a decimal comma needs a unit ("2,5 tỷ")
            if "." in whole and not _GROUPED.fullmatch(whole):
                return None
            return Decimal(whole.replace(".", "") + "." + fraction)
        if "." in raw:
            if _GROUPED.fullmatch(raw):
                return Decimal(raw.replace(".", ""))
            if has_unit and re.fullmatch(r"\d+\.\d{1,2}", raw):
                return Decimal(raw)
            return None
        return Decimal(raw)
    except InvalidOperation:
        return None


def _window(prefix: str) -> str:
    """The last _WINDOW characters before the number, cut at the last clause break."""
    window = prefix[-_WINDOW:].lower()
    breaks = list(_CLAUSE_BREAK.finditer(window))
    return window[breaks[-1].end():] if breaks else window


def _qualifier_hits(window: str) -> list[tuple[str, str, bool]]:
    """(word, kind, right before the number) for each qualifier phrase in the window, longest phrase first."""
    taken = [False] * len(window)
    hits = []
    for word, kind in _QUALIFIERS:
        for m in re.finditer(rf"(?<![\wà-ỹ]){re.escape(word)}(?![\wà-ỹ])", window):
            if any(taken[m.start():m.end()]):
                continue
            taken[m.start():m.end()] = [True] * (m.end() - m.start())
            hits.append((word, kind, not window[m.end():].strip()))
    return hits


def _qualifier(prefix: str) -> tuple[bool, Bound]:
    """The phrase right before the number sets the bound; an approximate word anywhere in the window counts."""
    hits = _qualifier_hits(_window(prefix))
    approximate = any(kind == "approximate" for _, kind, _ in hits)
    for _, kind, adjacent in hits:
        if adjacent and kind != "approximate":
            return approximate, kind  # type: ignore[return-value]
    return approximate, "exact"


def scan_amounts(text: str) -> list[ParsedAmount] | None:
    """All money amounts; None when some money-looking token cannot be read with certainty."""
    spans = _scan(text)
    return None if spans is None else [amount for amount, _, _ in spans]


def amount_starts(text: str) -> list[tuple[Decimal, int]]:
    """Each amount's value with the place it starts at; empty when the text cannot be read with certainty."""
    return [(amount.value, start) for amount, start, _ in _scan(text) or []]


def _scan(text: str) -> list[tuple[ParsedAmount, int, int]] | None:
    """scan_amounts with each amount's (start, end) in the text."""
    found: list[tuple[ParsedAmount, int, int]] = []
    matches = list(_TOKEN.finditer(text or ""))
    index = 0
    while index < len(matches):
        match = matches[index]
        unit = (match["unit"] or "").lower()
        raw = match["number"]
        grouped_money = bool(_GROUPED.fullmatch(raw)) and len(raw.replace(".", "")) >= 7
        if text[match.end():match.end() + 1] == "%":
            index += 1
            continue
        if not unit and not match["tail"] and not grouped_money:
            is_label = (_CITATION_WORD.search(text[:match.start()])
                        and _CLAUSE_LABEL.match(text, match.start("number")))
            if _MONEY_SUFFIX.match(text, match.end("number")) and not is_label:
                return None  # "500tr", "200k": money shorthand this reader does not interpret
            # any other glued letters ("Điều 10a", "điểm 2b") make it a label, not money
            index += 1  # a bare number such as a year
            continue
        before = text[match.start() - 1] if match.start() else ""
        if before in (".", ",", "-"):
            return None  # ".5 tỷ", "-2 tỷ": a fragment or a signed number
        number = _number(raw, bool(unit))
        if number is None:
            return None
        value = number * UNITS.get(unit, Decimal(1))
        end = match.end()
        # "2 tỷ 500 triệu": adjacent amounts with strictly decreasing units add up
        while unit and index + 1 < len(matches):
            nxt = matches[index + 1]
            nxt_unit = (nxt["unit"] or "").lower()
            if text[end:nxt.start()].strip() or not nxt_unit or UNIT_RANK[nxt_unit] >= UNIT_RANK[unit]:
                break
            part = _number(nxt["number"], True)
            if part is None:
                return None
            value += part * UNITS[nxt_unit]
            unit, end = nxt_unit, nxt.end()
            index += 1
        if unit and index + 1 < len(matches):
            nxt = matches[index + 1]
            if (not text[end:nxt.start()].strip() and not nxt["unit"]
                    and not text[nxt.end("number"):].lstrip().startswith("%")):
                return None  # "2 tỷ 500": a bare number right after an amount is not read
        if unit and not match["tail"]:
            after = _WORD_AFTER.match(text, end)
            if (after and after.start(1) == end + 1 and text[end:after.start(1)] == " "
                    and after.group(1).lower() not in _CURRENCY_WORDS
                    and after.group(1).lower() in _SPOKEN_FRACTIONS):
                return None  # "2 tỷ rưỡi": a spoken fraction this reader does not interpret
        approximate, bound = _qualifier(text[:match.start()])
        found.append((ParsedAmount(value, approximate, bound, text[match.start():end].strip()),
                      match.start(), end))
        index += 1
    return found


def parse_vnd(quote: str) -> ParsedAmount | None:
    """The single amount of a user's quote for the calculator, or None when it is not read with certainty.

    Beyond scan_amounts: the amount must be followed by the end of the text, punctuation that does not open a
    qualifier, a percentage, or a word of _ALLOWED_AFTER; it must not follow a foreign currency; and a strong bound
    word ("ít nhất", "tối đa") in the window must sit right before the number.
    """
    located = locate_vnd(quote)
    return located[0] if located is not None else None


def locate_vnd(quote: str) -> tuple[ParsedAmount, int, int] | None:
    """parse_vnd with the amount's (start, end) in the quote."""
    spans = _scan(quote)
    if not spans or len(spans) != 1:
        return None
    amount, start, end = spans[0]
    if _FOREIGN_BEFORE.search(quote[:start]):
        return None
    if any(word in STRONG_BOUND and not adjacent for word, _, adjacent in _qualifier_hits(_window(quote[:start]))):
        return None
    return spans[0] if _allowed_after(quote[end:]) else None


def _allowed_after(rest: str) -> bool:
    stripped = rest.lstrip()
    if not stripped or _PERCENT_AFTER.match(rest):
        return True
    if stripped[0] in _END_PUNCT:
        following = stripped[1:].lstrip().lower()
        return not any(re.match(rf"{re.escape(word)}(?![\wà-ỹ])", following)
                       for word in (*_POST_QUALIFIERS, *(w for w, _ in _QUALIFIERS)))
    word = _WORD_AFTER.match(stripped)
    return bool(word) and word.start(1) == 0 and word.group(1).lower() in _ALLOWED_AFTER


def amounts_in_text(text: str) -> list[ParsedAmount]:
    return scan_amounts(text) or []


def rates_in_text(text: str) -> list[Decimal]:
    return [Decimal(m["number"].replace(",", ".")) / 100 for m in _PERCENT.finditer(text or "")]


def format_vnd(value: Decimal) -> str:
    return f"{int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP)):,}".replace(",", ".") + " đồng"


def format_rate(rate: Decimal) -> str:
    percent = (rate * 100).normalize()
    text = format(percent, "f").rstrip("0").rstrip(".") if "." in format(percent, "f") else format(percent, "f")
    return text.replace(".", ",") + "%"
