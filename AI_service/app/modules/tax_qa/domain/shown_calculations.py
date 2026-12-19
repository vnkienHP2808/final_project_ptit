"""Amounts a statement computes in plain sight ("85 triệu − 62 triệu = 23 triệu"): code redoes the arithmetic.

A figure the model works out is accepted only when the statement shows the calculation, every operand is given (the
question, the cited quotes, or an earlier accepted result) and the result is right to the precision it is written in.
No brackets: the prompt asks for one simple step per equation. Pure, no I/O.
"""

import re
from decimal import Decimal, InvalidOperation

from app.shared.money import amount_starts

UNITS = {"tỷ": Decimal(10**9), "tỉ": Decimal(10**9), "triệu": Decimal(10**6), "nghìn": Decimal(1000),
         "ngàn": Decimal(1000), "đồng": Decimal(1), "vnd": Decimal(1), "đ": Decimal(1)}
_NUMBER = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"
_TERM = (rf"(?:{_NUMBER})\s*(?:%|(?:tỷ|tỉ|triệu|nghìn|ngàn)(?:\s+đồng)?|đồng|vnd|đ\b"
         r"|ngày|tháng|quý|năm|người|lần|cái|chiếc|sản phẩm)?")
_OPERATOR = r"(?:[+\-−–x×*/÷]|(?<=\s):|:(?=\d))"  # "Bậc 1: 15 triệu" is a label, "30 : 3" and "30:3" divide
# "50 triệu đồng tiền thuế thiếu × 20% = …": words may follow a figure, but then ":", "/", "-" and "–" are punctuation.
_WORDS = r"(?:\s+[^\W\d_]+){1,8}?"
EQUATION = re.compile(rf"(?P<left>{_TERM}(?:(?:\s*{_OPERATOR}|{_WORDS}\s*[+−×*÷]|{_WORDS}\s+x(?=\s))\s*{_TERM})+)"
                      rf"(?:{_WORDS})?\s*=\s*(?P<sign>[-−–]\s*)?(?P<right>{_TERM})",
                      re.IGNORECASE)
_PART = re.compile(rf"(?P<number>{_NUMBER})\s*(?P<unit>%|tỷ|tỉ|triệu|nghìn|ngàn|đồng|vnd|đ\b)?[^\d+\-−–×*:/÷]*",
                   re.IGNORECASE)
_SPLIT = re.compile(rf"\s*({_OPERATOR})\s*(?=\d)", re.IGNORECASE)
MONTHS_OF_A_YEAR = Decimal(12)


def _number(raw: str) -> Decimal:
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", raw):
        raw = raw.replace(".", "")
    return Decimal(raw.replace(",", "."))


def numbers_in(text: str) -> set[Decimal]:
    found = set()
    for raw in re.findall(_NUMBER, text):
        try:
            found.add(_number(raw).normalize())
        except InvalidOperation:
            continue
    return found


TABLE_UNIT = re.compile(r"\(\s*(tỷ|tỉ|triệu|nghìn|ngàn)(?:\s+đồng)?\s*\)"
                        r"|đơn vị(?: tính)?\s*:\s*(tỷ|tỉ|triệu|nghìn|ngàn)",
                        re.IGNORECASE)


def table_amounts(quote: str) -> set[Decimal]:
    """The figures of a table whose unit stands once in its heading: "(triệu đồng) | … | Đến 10" gives 10 million."""
    unit = TABLE_UNIT.search(quote) if "|" in quote else None
    if unit is None:
        return set()
    scales = {UNITS[(m[1] or m[2]).lower()] for m in TABLE_UNIT.finditer(quote)}
    return {n * scale for n in numbers_in(quote[unit.end():]) for scale in scales}


_SHORTHAND = ((re.compile(r"(\d)\s?tr(\d)(?![\w.,])", re.IGNORECASE), r"\1,\2 triệu"),  # "1tr5"
              (re.compile(r"(\d)\s?(?:tr|trieu)(?!\w)", re.IGNORECASE), r"\1 triệu"),
              (re.compile(r"(\d)\s?(?:ty|tỏi)(?!\w)", re.IGNORECASE), r"\1 tỷ"),
              (re.compile(r"(\d)\s?(?:k|nghin|ngan)(?!\w)", re.IGNORECASE), r"\1 nghìn"))


def spelled_out(question: str) -> str:
    """The user's money shorthand in full ("800tr" is 800 triệu), to compare with the amounts of an answer. The
    calculators still ask again for a figure written this way (app.shared.money)."""
    for pattern, full in _SHORTHAND:
        question = pattern.sub(full, question)
    return question


def _read(term: str) -> tuple[Decimal, str, Decimal] | None:
    """(number, unit, size of one step of its last written digit)"""
    match = _PART.match(term.strip())
    if not match:
        return None
    number, unit = _number(match["number"]), (match["unit"] or "").lower()
    return number, unit, Decimal(1).scaleb(number.as_tuple().exponent)


# Figures made up to explain a rule, in an example marked as such ("Ví dụ, giả sử …"): no source can hold them.
ASSUMED = re.compile(r"(?<!\w)giả sử(?!\w)", re.IGNORECASE)


_CLAUSE_END = re.compile(r"(?<!\w)thì(?!\w)|:(?=\s)|[.?!](?=\s|$)", re.IGNORECASE)
_SEGMENT = re.compile(r"[,;](?=\s)")
# Not a made-up figure but a level of the law or an outcome, which needs a source or a calculation.
_LEVEL = re.compile(r"(?<!\w)(?:từ|trên|dưới|quá|vượt|đến|tối thiểu|tối đa|ít nhất|ngưỡng|mức)\s*$", re.IGNORECASE)
_OUTCOME = re.compile(r"%|(?<!\w)(?:phải nộp|bị phạt|tiền phạt|mức phạt|được hoàn|được miễn|được giảm|được trừ"
                      r"|tổng cộng|còn lại)(?!\w)", re.IGNORECASE)


def assumed_amounts(text: str) -> set:
    """The figures an example sets out between "giả sử" and its "thì", for a rule explained without arithmetic."""
    example = ASSUMED.search(text)
    if example is None:
        return set()
    ends = [m.start() for m in (_CLAUSE_END.search(text, example.end()), EQUATION.search(text, example.end())) if m]
    clause, found = text[example.end():min(ends, default=len(text))], set()
    for value, start in amount_starts(clause):
        segment = _SEGMENT.split(clause[:start])[-1]
        if not _LEVEL.search(segment) and not _OUTCOME.search(segment):
            found.add(value)
    return found


_ZERO_TERM = re.compile(r"\s*[+\-−–]\s*0\s*(?:tỷ|tỉ|triệu|nghìn|ngàn)?\s*(?:đồng|vnd)(?!\w)", re.IGNORECASE)


def without_zero_terms(text: str) -> str:
    """"A − 0 đồng − B = C" without its "− 0 đồng": a term that changes nothing needs no source. Only inside an
    equation, so a zero stated as a result ("phải nộp 0 đồng") still has to be shown."""
    return EQUATION.sub(lambda m: _ZERO_TERM.sub("", m["left"]) + m[0][len(m["left"]):], text)


def computed_amounts(text: str, given: set, sources: str) -> set:
    """The right-hand amounts of the correct equations in `text`. `given`: money values already known, `sources`: the
    question and the cited quotes, where a rate, a count or a figure of a table ("Đến 10 … 5") may stand."""
    known, written, results, parts = set(given), numbers_in(sources), set(), []
    example = ASSUMED.search(text)
    for match in EQUATION.finditer(text):
        pieces = _SPLIT.split(match["left"])
        terms, operators = [_read(p) for p in pieces[0::2]], pieces[1::2]
        right = _read(match["right"])
        if right is None or right[1] == "%" or any(t is None for t in terms):
            continue
        scale = UNITS.get(right[1], Decimal(1))
        money_written = any(t[1] in UNITS for t in terms)
        values, grounded, slices = [], True, set()
        for index, (number, unit, _) in enumerate(terms):
            beside = {operators[i] for i in (index - 1, index) if 0 <= i < len(operators)}
            if unit == "%":
                value, ok = number / 100, number == 100 or number.normalize() in written  # 100%: all of it
            elif unit in UNITS:
                value = number * UNITS[unit]
                ok = value in known or number.normalize() in written
                if not ok and index + 1 < len(terms) and operators[index] in "x×*X" and terms[index + 1][1] == "%":
                    # the slice of an amount in one band of a progressive scale: 14,1 − 10 = 4,1 triệu × 10%
                    ok = any(a - value in known for a in known if a > value)
                    slices |= {value} if ok else set()
                if not ok and example and match.start() > example.start():
                    ok = True  # kept only with a right result; a rate beside it still needs its source
                    slices.add(value)
            elif not money_written and beside <= set("+-−–"):
                value = number * scale  # "85 − 62 − 30 = −7 triệu": the unit is written once, at the end
                ok = value in known or number.normalize() in written
            else:
                value, ok = number, number.normalize() in written or number == MONTHS_OF_A_YEAR
            grounded = grounded and ok
            values.append(value)
        if not grounded:
            continue
        total = _evaluate(values, operators)
        stated = right[0] * scale * (-1 if match["sign"] else 1)
        if total is not None and abs(total - stated) <= right[2] * scale / 2:
            results |= {abs(stated)} | slices
            known |= {abs(stated)} | slices
            parts.append(stated)
    if len(parts) > 1 and all(p > 0 for p in parts):
        results.add(sum(parts))  # "… = 1 triệu; … = 2 triệu; tổng cộng 3 triệu": code adds them up itself
    return results


def _evaluate(values: list[Decimal], operators: list[str]) -> Decimal | None:
    """Multiplication and division first, then left to right."""
    sums, signs = [values[0]], []
    for operator, value in zip(operators, values[1:], strict=True):
        if operator in "x×*X":
            sums[-1] *= value
        elif operator in ":/÷":
            if not value:
                return None
            sums[-1] /= value
        else:
            signs.append(1 if operator == "+" else -1)
            sums.append(value)
    return sums[0] + sum(sign * value for sign, value in zip(signs, sums[1:], strict=True))
