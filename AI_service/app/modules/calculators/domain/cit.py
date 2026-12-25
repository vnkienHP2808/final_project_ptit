"""Pure CIT evaluation (calculator spec 8). No I/O: rules and facts come in, a CitResult goes out.

Warnings are deduplicated and returned in a fixed order: approximate_input, incentives_not_considered, loss_no_tax.

`current_year` (plan 2026-11-12-cit-calculator-chat-phase2) is the year the user spoke in. Given, relative years
("năm trước", "năm nay") and "per year" figures are read (app.shared.periods, quotes.read_amount); absent, the reading
is the strict one of the spec. A period naming a quarter or month is never a year, with or without it.
"""

from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.modules.calculators.domain.conditions import validate_conditions
from app.modules.calculators.domain.flags import read_flag
from app.modules.calculators.domain.quotes import Field, QuoteAmount, read_amount
from app.modules.calculators.domain.rules import (
    APPROXIMATE_INPUT,
    FORMULA,
    INCENTIVE_CLAIMED,
    INCENTIVES_NOT_CONSIDERED,
    LAYER_A_CODES,
    LOSS_NO_TAX,
    NEW_BUSINESS,
    NO_RULE_FOR_PERIOD,
    PROVISIONAL_PAYMENT,
    RATE_PREFIX,
    RELATED_PARTY_CONDITION,
    RELATED_PARTY_EXCLUSION,
    REQUIRED_KEYS,
    REVENUE_BASIS,
    STANDARD,
    TIER_PREFIX,
    RuleRow,
)
from app.shared.calculation import MISSING_ORDER, CalculationStep, CitFact, CitResult, UsedInput
from app.shared.money import format_rate, format_vnd
from app.shared.periods import period_year, undated

_APPROX_MARGIN = Decimal("0.10")
WARNING_ORDER = (APPROXIMATE_INPUT, INCENTIVES_NOT_CONSIDERED, LOSS_NO_TAX)


def _undated(period: str | None) -> bool:
    return period is None or not period.strip()


def _is_superseded(fact: CitFact) -> bool:
    """Chat's conversation_view marks a replaced fact with superseded_by; the calculator also honours superseded."""
    return bool(fact.get("superseded")) or bool(fact.get("superseded_by"))


def _basis(facts: list[CitFact], marked: frozenset[str] = frozenset()) -> str:
    """Hypothetical when a fact is by assertion, or its quote carries a marker ("nếu", "giả sử"): marked fact ids."""
    hypothetical = any(f["assertion"] == "hypothetical" or f["fact_id"] in marked for f in facts)
    return "hypothetical" if hypothetical else "reported"


def _reading(candidates: list[tuple[CitFact, QuoteAmount]] | None) -> tuple[CitFact, QuoteAmount] | None:
    """The single agreed reading, or None when there is none, one quote is unreadable, or the candidates disagree.

    The reading is approximate when any candidate is.
    """
    if not candidates:
        return None
    first = candidates[0][1]
    if any((p.value, p.bound, p.loss) != (first.value, first.bound, first.loss) for _, p in candidates):
        return None
    return candidates[0][0], replace(first, approximate=any(p.approximate for _, p in candidates))


def _valid_tiers(tiers: list[RuleRow]) -> bool:
    """Tiers cover (0, top max] without a gap: each revenue_min_exclusive is the previous tier's revenue_max."""
    previous: Decimal | None = None
    for tier in tiers:
        raw_max, raw_min = tier.conditions.get("revenue_max"), tier.conditions.get("revenue_min_exclusive")
        if raw_max is None:
            return False
        maximum = Decimal(str(raw_max))
        if previous is None and maximum <= 0:
            return False
        minimum = None if raw_min is None else Decimal(str(raw_min))
        if previous is None:
            if minimum not in (None, Decimal(0)):
                return False
        elif minimum != previous or maximum <= previous:
            return False
        previous = maximum
    return True


def _valid_rows(rows: dict[str, RuleRow]) -> bool:
    """Every row's conditions fit its key (a malformed row is a refusal, never an exception)."""
    try:
        for key, row in rows.items():
            validate_conditions(key, row.conditions)
    except (ValueError, TypeError, InvalidOperation):
        return False
    return True


def _valid_standard(rows: dict[str, RuleRow], tiers: list[RuleRow]) -> bool:
    """The 20% row states its lower bound, and it is exactly the top tier's revenue_max (no hole, no overlap)."""
    bound = rows[STANDARD].conditions.get("revenue_min_exclusive")
    return bound is not None and Decimal(str(bound)) == Decimal(str(tiers[-1].conditions["revenue_max"]))


def _valid_rates(rows: dict[str, RuleRow]) -> bool:
    return all(r.value is not None and Decimal(0) < r.value < Decimal(1)
               for key, r in rows.items() if key.startswith(RATE_PREFIX))


def _flag(facts: list[CitFact], name: str) -> tuple[bool | None, list[CitFact], bool, bool]:
    """(agreed reading or None, facts behind it, whether any fact said True, whether any fact was unclear).

    A fact of the field that cannot be read makes the flag unknown (related_party: the user is asked again;
    incentive / new_business: expert), whether or not it mentions a keyword: only a False reading rules it out.
    """
    readings: list[tuple[CitFact, bool | None]] = []
    for f in facts:
        if f["field"] != name:
            continue
        explicit = f.get("value")
        reading = explicit if isinstance(explicit, bool) else read_flag(f)
        readings.append((f, reading))
    any_true = any(v is True for _, v in readings)
    unclear = any(v is None for _, v in readings)
    values = {v for _, v in readings}
    if len(values) != 1 or None in values:
        return None, [], any_true, unclear
    return values.pop(), [f for f, _ in readings], any_true, unclear


def _interval(parsed: QuoteAmount, thresholds: list[Decimal]) -> tuple[Decimal, bool, Decimal | None] | None:
    """(low, low_open, high) with high None for infinity; None when an approximate figure is too near a threshold."""
    value = parsed.value
    if parsed.approximate:
        if any(abs(value - t) < t * _APPROX_MARGIN for t in thresholds if t):
            return None
        return value, False, value
    if parsed.bound in ("upper", "upper_exclusive"):  # "dưới 3 tỷ" lies below 3 tỷ, so it fits "≤ 3 tỷ"
        return Decimal(0), True, value
    if parsed.bound == "lower":
        return value, True, None
    if parsed.bound == "lower_inclusive":  # "ít nhất 50 tỷ" includes 50 tỷ: closed at value
        return value, False, None
    return value, False, value


def _fits(interval: tuple[Decimal, bool, Decimal | None], minimum: Decimal | None, maximum: Decimal | None) -> bool:
    low, low_open, high = interval
    if minimum is not None and not (low >= minimum if low_open else low > minimum):
        return False
    return maximum is None or (high is not None and high <= maximum)


def evaluate_cit(facts: list[CitFact], tax_year: int, rules: list[RuleRow],
                 current_year: int | None = None) -> CitResult:
    result = _evaluate(facts, tax_year, rules, current_year)
    # the provisional-payment passage rides along whatever the status; a row with a layer-a problem is left out
    payment = next((r for r in rules if r.rule_key == PROVISIONAL_PAYMENT and r.covers(tax_year)
                    and not r.problems), None)
    return replace(result, provisional_basis=payment.basis) if payment is not None else result


def _evaluate(facts: list[CitFact], tax_year: int, rules: list[RuleRow],
              current_year: int | None = None) -> CitResult:
    def year_of(period: str | None) -> int | None:
        return period_year(period, current_year, tax_year)

    def no_year(period: str | None) -> bool:
        return undated(period) if current_year is not None else _undated(period)

    usable = [f for f in facts if not _is_superseded(f)]
    rows = {r.rule_key: r for r in rules if r.covers(tax_year)}
    if not _valid_rows(rows):
        return CitResult("needs_expert", expert_reasons=[NO_RULE_FOR_PERIOD], basis=_basis(usable))
    tiers = sorted((r for k, r in rows.items() if k.startswith(TIER_PREFIX)),
                   key=lambda r: Decimal(str(r.conditions.get("revenue_max") or 0)))
    if (any(k not in rows for k in REQUIRED_KEYS) or not tiers or not _valid_tiers(tiers)
            or not _valid_standard(rows, tiers) or not _valid_rates(rows)):
        return CitResult("needs_expert", expert_reasons=[NO_RULE_FOR_PERIOD], basis=_basis(usable))

    missing: list[str] = []
    reasons: list[str] = []
    warnings: list[str] = []
    inputs: list[UsedInput] = []
    used_facts: list[CitFact] = []
    used_rows: list[RuleRow] = []

    def warn(code: str) -> None:
        if code not in warnings:
            warnings.append(code)
            warnings.sort(key=WARNING_ORDER.index)

    marked: set[str] = set()  # fact ids whose quote has a hypothetical marker

    def parsed(field: Field, accepts, year: int) -> list[tuple[CitFact, QuoteAmount]] | None:
        """Readings of the usable facts of that field whose period it accepts; None when one cannot be read
        ("500 triệu" then "à nhầm, 800tr": the correction is not understood, so the field is unknown)."""
        out = []
        for f in usable:
            if f["field"] == field and accepts(f["period"]):
                if f.get("amount") is not None:  # read by code (ERP invoices, a derived taxable income)
                    given = Decimal(f["amount"])
                    amount = QuoteAmount(abs(given), f.get("bound", "exact"), bool(f.get("approximate")), given < 0,
                                         frozenset({year}))
                else:
                    amount = read_amount(f["quote"], field, current_year, tax_year)
                # a year in the quote must be the period's year ("doanh thu năm 2024" is not the 2025 revenue)
                if amount is None or len(amount.years) > 1 or amount.years - {year}:
                    return None
                if amount.hypothetical:
                    marked.add(f["fact_id"])
                out.append((f, amount))
        return out

    # --- revenue -> rate row
    thresholds = [Decimal(str(t.conditions["revenue_max"])) for t in tiers]
    thresholds += [Decimal(str(t.conditions["revenue_min_exclusive"])) for t in tiers
                   if t.conditions.get("revenue_min_exclusive") is not None]
    standard_min = Decimal(str(rows[STANDARD].conditions["revenue_min_exclusive"]))
    revenue = _reading(parsed("revenue", lambda p: year_of(p) == tax_year - 1, tax_year - 1))
    rate_row: RuleRow | None = None
    revenue_amount: QuoteAmount | None = None
    tier_chosen = False
    if revenue is not None:
        revenue_fact, revenue_amount = revenue
        if revenue_amount.approximate:
            warn(APPROXIMATE_INPUT)
        interval = _interval(revenue_amount, thresholds)
        if interval is not None:
            for tier in tiers:
                raw_min = tier.conditions.get("revenue_min_exclusive")
                lo = None if raw_min is None else Decimal(str(raw_min))
                if _fits(interval, lo, Decimal(str(tier.conditions["revenue_max"]))):
                    rate_row, tier_chosen = tier, True
                    break
            else:
                if _fits(interval, standard_min, None):
                    rate_row = rows[STANDARD]
        if rate_row is not None:
            if revenue_amount.bound != "exact":
                warn(APPROXIMATE_INPUT)
            used_facts.append(revenue_fact)
            inputs.append(UsedInput(revenue_fact["fact_id"], "revenue", year_of(revenue_fact["period"]),
                                    revenue_amount.value, revenue_amount.approximate))
    if rate_row is None:
        missing.append("revenue")
    else:
        used_rows += [rows[REVENUE_BASIS], rate_row]

    # --- related party only matters for a tier
    exclusion_cited = False
    if tier_chosen:
        related, related_facts, _, _ = _flag(usable, "related_party")
        if related is True:
            reasons.append(RELATED_PARTY_CONDITION)
            used_rows.append(rows[RELATED_PARTY_EXCLUSION])
        elif related is None:
            missing.append("related_party")
        else:
            exclusion_cited = True
            used_rows.append(rows[RELATED_PARTY_EXCLUSION])
        if related is not None:
            used_facts += related_facts
            inputs += [UsedInput(f["fact_id"], "related_party", year_of(f["period"]), related)
                       for f in related_facts]

    # --- incentives and new business
    incentive, incentive_facts, incentive_true, incentive_unclear = _flag(usable, "incentive")
    if incentive_true or incentive_unclear:  # an unclear incentive cannot be ruled out
        reasons.append(INCENTIVE_CLAIMED)
    if incentive is not False:
        warn(INCENTIVES_NOT_CONSIDERED)
    if incentive is not None:
        used_facts += incentive_facts
    _, new_facts, new_true, new_unclear = _flag(usable, "new_business")
    if new_true or new_unclear:
        reasons.append(NEW_BUSINESS)
        used_facts += new_facts

    # --- taxable income
    income_value: Decimal | None = None
    # an undated fact counts for the tax year asked; an unreadable period ("năm ngoái", "2025-2026") never does
    income = _reading(parsed("taxable_income", lambda p: no_year(p) or year_of(p) == tax_year, tax_year))
    if income is not None:
        income_fact, income_amount = income
        # a loss is only read right before an exact amount ("lỗ 200 triệu"); it gives no tax
        if income_amount.bound == "exact":
            income_value = -income_amount.value if income_amount.loss else income_amount.value
            if income_amount.approximate:
                warn(APPROXIMATE_INPUT)
            used_facts.append(income_fact)
            inputs.append(UsedInput(income_fact["fact_id"], "taxable_income", year_of(income_fact["period"]),
                                    income_value, income_amount.approximate))
    if income_value is None:
        missing.append("taxable_income")
    elif rate_row is not None:
        used_rows.append(rows[FORMULA])

    # --- layer-a problems of every row actually used; once a rate is chosen, every tier's thresholds decided it
    problems = {code for row in used_rows for code in row.problems}
    if rate_row is not None:
        problems |= {code for tier in tiers for code in tier.problems}
    reasons = [c for c in LAYER_A_CODES if c in problems] + reasons
    ordered_missing = [m for m in MISSING_ORDER if m in missing]
    rate = rate_row.value if rate_row is not None and "related_party" not in missing else None
    # the tier's rate when the only thing it waits for is the related-party answer: shown as conditional
    conditional = rate_row.value if rate_row is not None and "related_party" in missing and not reasons else None
    legal = [row.basis for row in used_rows]
    rule_ids = [row.id for row in used_rows]  # stored answers keep the DB row ids (spec 4.1)
    basis = _basis(used_facts, frozenset(marked))

    if reasons:
        return CitResult("needs_expert", None, None, inputs, ordered_missing, reasons, basis, rule_ids, legal,
                         [], warnings)
    if ordered_missing:
        return CitResult("missing_inputs", rate, None, inputs, ordered_missing, [], basis, rule_ids, legal,
                         [], warnings, conditional)

    assert rate_row is not None and rate is not None and income_value is not None and revenue_amount is not None
    if income_value <= 0:
        amount = Decimal(0)
        warn(LOSS_NO_TAX)
    else:
        amount = (income_value * rate).quantize(Decimal(1), rounding=ROUND_HALF_UP)

    index = {row.rule_key: i for i, row in enumerate(used_rows)}
    signs = {"upper": "≤ ", "upper_exclusive": "< ", "lower": "> ", "lower_inclusive": "≥ "}
    shown = signs.get(revenue_amount.bound, "")
    steps = [CalculationStep("Xác định thuế suất", _rate_formula(rate_row, tiers),
                             shown + format_vnd(revenue_amount.value), format_rate(rate), index[rate_row.rule_key])]
    if exclusion_cited:
        steps.append(CalculationStep("Điều kiện loại trừ", "Không là công ty con/có quan hệ liên kết", "không",
                                     "không loại trừ", index[RELATED_PARTY_EXCLUSION]))
    substituted = ("lỗ (thu nhập tính thuế ≤ 0)" if income_value <= 0
                   else f"{format_vnd(income_value)} × {format_rate(rate)}")
    steps.append(CalculationStep("Tính số thuế", "Thu nhập tính thuế × thuế suất", substituted, format_vnd(amount),
                                 index[FORMULA]))
    return CitResult("computed", rate, amount, inputs, [], [], basis, rule_ids, legal, steps, warnings)


def _rate_formula(rate_row: RuleRow, tiers: list[RuleRow]) -> str:
    head = "Doanh thu kỳ trước liền kề"
    if rate_row.rule_key == STANDARD:
        return f"{head} > {format_vnd(Decimal(str(rate_row.conditions['revenue_min_exclusive'])))}"
    text = f"{head} ≤ {format_vnd(Decimal(str(rate_row.conditions['revenue_max'])))}"
    minimum = rate_row.conditions.get("revenue_min_exclusive")
    if minimum is not None:
        text = f"{head} > {format_vnd(Decimal(str(minimum)))} và ≤ " + text.split("≤ ")[1]
    return text
