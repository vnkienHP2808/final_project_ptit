"""The parts of a taxable income the user gave for a period (spec 2026-11-15 §10, phase 2). Pure, no I/O.

A figure counts for the period asked (a year, a quarter or a run of months) only when every word of its quote is
understood (quotes.read_amount with months) and its months and year are the period's. The sum is made by the caller
(app.modules.tax_qa.domain.cit_income); this module only reads.
"""

from dataclasses import dataclass

from app.modules.calculators.domain.quotes import PERIOD_INPUTS, QuoteAmount, read_amount
from app.shared.calculation import INCOME_OPTIONAL as OPTIONAL
from app.shared.calculation import INCOME_PARTS as PARTS
from app.shared.calculation import CitFact
from app.shared.periods import months_phrase, normal, period_year, undated


@dataclass(frozen=True)
class _Span:
    year: int
    months: tuple[int, int]

    @property
    def annual(self) -> bool:
        return self.months == (1, 12)


def _months_of(fact: CitFact, amount: QuoteAmount | None) -> tuple[int, int] | None:
    if amount is not None and amount.months is not None:
        return amount.months
    found = months_phrase(normal(fact.get("period")))
    return found[0] if found else None


# figures said of an earlier period but counted in the one asked: the loss of a past year, the VAT credit of the
# previous month or quarter ("số còn được khấu trừ quý 2 chuyển sang")
CARRIED = ("loss_carried", "vat_carried")
# figures that, said with no period ("không có thu nhập khác"), are of the period being asked about
UNDATED_OF_SPAN = (*OPTIONAL, *PERIOD_INPUTS)


def _year_of(fact: CitFact, amount: QuoteAmount | None, span: _Span, current_year: int) -> int | None:
    if fact["field"] in CARRIED:
        return span.year  # "lỗ năm trước chuyển sang": the year is the loss's, not the period it is deducted in
    years = set(amount.years) if amount is not None else set()
    found = months_phrase(normal(fact.get("period")))
    if found and found[1]:
        years.add(found[1])
    elif not found:
        year = period_year(fact.get("period"), current_year, span.year)
        if year is not None:
            years.add(year)
        elif not undated(fact.get("period")):
            return None  # a period that names no readable year ("2025-2026")
    if len(years) > 1:
        return None
    return years.pop() if years else span.year  # undated: the period asked


def _matches(fact: CitFact, amount: QuoteAmount | None, span: _Span, current_year: int) -> bool:
    """The figure is of the span. An undated revenue or cost is a year's, never a quarter's; an undated other,
    exempt income or loss ("không có thu nhập khác") is said of the period being asked about."""
    months = _months_of(fact, amount)
    if fact["field"] == "vat_carried" or (months is None and fact["field"] in UNDATED_OF_SPAN
                                          and undated(fact.get("period"))):
        months = span.months
    return (months or (1, 12)) == span.months and _year_of(fact, amount, span, current_year) == span.year


def income_parts(facts: list[CitFact], span: _Span, current_year: int,
                 fields: tuple[str, ...] = PARTS) -> tuple[dict, list[str]]:
    """({field: (fact, amount)} of the parts the user gave for the span, fields whose figure is not understood).
    A fact that names the span but cannot be read, or two that disagree, leave the field unknown: asked again."""
    found: dict[str, tuple[CitFact, QuoteAmount]] = {}
    unclear: list[str] = []
    for field in fields:
        readings = []
        for f in facts:
            if f["field"] != field or f.get("superseded") or f.get("superseded_by") or f.get("source"):
                continue
            amount = read_amount(f["quote"], field, current_year, span.year, months=True)
            if amount is None:
                if _months_of(f, None) == span.months or (span.annual and undated(f.get("period"))):
                    unclear.append(field)
                continue
            if _matches(f, amount, span, current_year) and amount.bound == "exact":
                readings.append((f, amount))
        if len({(a.value, a.loss) for _, a in readings}) > 1:
            unclear.append(field)
        elif readings and field not in unclear:
            found[field] = readings[-1]
    return found, list(dict.fromkeys(unclear))




def read_income_parts(facts: list[CitFact], year: int, months: tuple[int, int],
                      current_year: int) -> tuple[dict[str, dict], list[str]]:
    """({field: {"fact_id", "value" (signed Decimal string), "approximate", "hypothetical"}}, unclear fields)."""
    found, unclear = income_parts(facts, _Span(year, months), current_year)
    return ({field: {"fact_id": f["fact_id"], "value": str(-a.value if a.loss else a.value),
                     "approximate": a.approximate, "hypothetical": a.hypothetical or f["assertion"] == "hypothetical"}
             for field, (f, a) in found.items()}, unclear)


def read_period_inputs(facts: list[CitFact], year: int, spans: list[tuple[int, int]],
                       current_year: int) -> tuple[dict[str, dict], list[str]]:
    """The period inputs (quotes.PERIOD_INPUTS) the user gave, read like the income parts. `spans` are the months
    a figure may be of, in order: the period asked, then the months the ERP has data for (a quarter with only
    September on the system: "thuế đầu vào dịch vụ tháng 9 là 20 triệu" is that month's). The first span a field
    is found or unclear for decides it."""
    found: dict[str, dict] = {}
    unclear: list[str] = []
    for months in dict.fromkeys(spans):
        parts, doubtful = income_parts(facts, _Span(year, months), current_year, PERIOD_INPUTS)
        for field in PERIOD_INPUTS:
            if field in found or field in unclear:
                continue
            if field in doubtful:
                unclear.append(field)
            elif field in parts:
                f, a = parts[field]
                found[field] = {"fact_id": f["fact_id"], "value": str(a.value), "approximate": a.approximate,
                                "hypothetical": a.hypothetical or f["assertion"] == "hypothetical",
                                "months": list(months)}
    return found, unclear
