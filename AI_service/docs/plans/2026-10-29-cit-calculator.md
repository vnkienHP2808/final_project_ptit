# CIT Calculator (bản gọn) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A deterministic, LLM-free CIT (TNDN) calculator: rates and thresholds live in a `calculator_rules` table with verbatim legal citations, every computation re-checks that its legal source is still in force, reviewers maintain the rules through an API, and a 20-case evaluation set proves the arithmetic.

**Architecture:** The shared contract (`app/shared/calculation.py`, `app/shared/money.py`) is the only thing the chat module (owned by a parallel session) imports. `app/modules/calculators/` holds a pure domain (`evaluate_cit`, flag reader, conditions schema), an application layer (`CitCalculator`, rule admin use cases) behind ports, and an API router. Persistence is one repository/unit of work in `app/infrastructure/persistence/calculator_rule_repository.py`; migration 0009 adds two tables.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2 async + asyncpg, Alembic, PostgreSQL 16 (`ai_test` for integration tests), pydantic v2, pytest + pytest-asyncio, `decimal.Decimal`.

**Spec:** `AI_service/docs/specs/2026-10-29-cit-calculator-design.md` (approved 29/10/2026, bản gọn). Read it before your task.

## Global Constraints

- Work only inside `C:\Đồ_án\final_project_ptit\AI_service`. Never edit `../backend`, `../frontend`, `../db`.
- Never edit files owned by the parallel session: `app/modules/tax_qa/**`, `app/infrastructure/llm/gateway.py`, `app/modules/tax_qa/domain/{task_context,conversation_memory}.py`, tests `test_owed_requests, test_cancel_requests, test_cit_amount_fields, test_llm_gateway, test_request_units, test_case_resolution, test_conversation_memory, test_unit_support, test_latency_optimization, test_task_context`, docs `OPEN_REQUESTS_20261028.md`, `CIT_AMOUNT_FIELDS_20261028.md`.
- Do NOT commit, stage, stash, branch or push. Leave untracked files.
- No paid model calls. `tests/eval/*` runners and `scripts/eval_cit_llm_baseline.py` are never run.
- No alembic and no writes against the real `ai` database (port 5433, db `ai`). Integration tests use `ai_test` only, one pytest process at a time, never in the background.
- No re-chunk, no corpus re-ingest. No hardcoded tax rate, threshold or answer in code: values come from `calculator_rules` (seeded from `app/data/calculator_rules.cit.v1.json`).
- Money is `Decimal` only (never float). Amounts round `ROUND_HALF_UP` to 1 đồng.
- Error bodies `{"code","detail"}` via `app/shared/errors.py` (`InvalidInput` 422, `NotFound` 404, `Conflict` 409). Codes exact: `quote_not_found` (422 on create, 409 on confirm), `quote_ambiguous` (409), `rule_overlap` (409), `stale_rule` (409), `invalid_state` (409), `invalid_input` (422).
- Policies: reads `require_policy("legal_read")`, writes `require_policy("legal_write")`.
- `app/modules/calculators` and `app/modules/tax_qa` never import each other (existing `tests/unit/test_architecture.py`). Files under `domain/`, `application/`, and named `service.py`/`ports.py` import no I/O (`sqlalchemy`, `fastapi`, `app.infrastructure`, `app.bootstrap`, `app.entrypoints`).
- Never put `.env`, passwords, connection URLs or keys into code, logs, docs.
- Commands: `.\.venv\Scripts\python.exe -m pytest ...`, `.\.venv\Scripts\python.exe -m ruff check ...` from `AI_service`.

## Review Focus

1. A rate written as text the parser half-understands ("2 tỷ rưỡi", "2,5 tỉ đồng", "2.500 triệu") — expected: either the exact value or `None`, never a wrong number. Task 1 pins "2,5 tỉ", "2.500 triệu" (= 2.5e9) and "2 tỷ rưỡi" (None).
2. A fact whose `period` names two years ("năm 2024 và 2025") — expected: the period is unreadable, the fact is not used. Task 3 pins it.
3. A source document replaced under option B (status stays `active`, only `effective_to` set) — expected: `source_not_effective`, no number. Task 5 pins it with a real `replaces` publish through the legal admin service.
4. Two reviewers confirming the same rule at once — expected: one succeeds, the other gets 409 `stale_rule`. Task 6 pins it with `expected_updated_at`.
5. Seed rerun after a reviewer changed a row through the API — expected: seed stops with a message, writes nothing. Task 7 pins it.

---

## File map

| File | Task | Responsibility |
|---|---|---|
| `app/shared/money.py` | 1 | VND/percent parsing and formatting |
| `app/shared/calculation.py` | 2 | Contract types and `CitCalculatorPort` |
| `app/modules/calculators/__init__.py`, `domain/__init__.py`, `application/__init__.py` | 2 | package markers |
| `app/modules/calculators/domain/rules.py` | 2 | `RuleRow`, rule keys, reason codes |
| `app/modules/calculators/domain/conditions.py` | 2 | `CitConditions` schema |
| `app/modules/calculators/domain/flags.py` | 3 | yes/no reading of flag facts |
| `app/modules/calculators/domain/cit.py` | 3 | `evaluate_cit` |
| `app/infrastructure/persistence/models.py` | 4 | `CalculatorRule`, `CalculatorRuleAudit` |
| `migrations/versions/0009_cit_calculator.py` | 4 | two tables |
| `app/modules/calculators/application/ports.py` | 5 | repository / unit of work protocols |
| `app/modules/calculators/application/service.py` | 5 | `CitCalculator` |
| `app/infrastructure/persistence/calculator_rule_repository.py` | 5, 6 | snapshot loader with layer-a problems; admin UoW |
| `app/modules/calculators/application/rules_admin.py` | 6 | create / confirm / retire / flag / list / detail |
| `app/modules/calculators/api.py`, `app/entrypoints/schemas.py`, `app/bootstrap.py`, `app/main.py` | 6 | HTTP |
| `app/data/calculator_rules.cit.v1.json`, `scripts/seed_calculator_rules.py`, `scripts/check_calculator_rules.py` | 7 | seed and drift report |
| `tests/eval/cit_calculator_cases.v1.json`, `tests/unit/test_cit_eval_cases.py`, `scripts/eval_cit_llm_baseline.py` | 8 | evaluation |
| docs | 9 | integration doc, schema doc, sync notes, report |

---

### Task 1: Money and percent parsing (`app/shared/money.py`)

**Files:**
- Create: `app/shared/money.py`
- Test: `tests/unit/test_money.py`

**Interfaces:**
- Produces:
  - `ParsedAmount(value: Decimal, approximate: bool = False, bound: Literal["exact","upper","lower"] = "exact", text: str = "")` (frozen dataclass)
  - `parse_vnd(quote: str) -> ParsedAmount | None`: exactly one money amount in the quote, else `None`
  - `amounts_in_text(text: str) -> list[ParsedAmount]`: every money amount, in order
  - `rates_in_text(text: str) -> list[Decimal]`: `"15%"` → `Decimal("0.15")`, `"15,5 %"` → `Decimal("0.155")`
  - `format_vnd(value: Decimal) -> str`: `Decimal("75000000")` → `"75.000.000 đồng"`
  - `format_rate(rate: Decimal) -> str`: `Decimal("0.15")` → `"15%"`, `Decimal("0.155")` → `"15,5%"`
  - `normalize_space(text: str) -> str`: collapse every whitespace run to one space and strip

- [ ] **Step 1: Write the failing tests**

```python
from decimal import Decimal

import pytest

from app.shared.money import (
    ParsedAmount, amounts_in_text, format_rate, format_vnd, normalize_space, parse_vnd, rates_in_text,
)

B = Decimal(10) ** 9
M = Decimal(10) ** 6


@pytest.mark.parametrize(
    ("quote", "value"),
    [
        ("Tổng doanh thu năm 2025 là 2,5 tỷ đồng", Decimal("2.5") * B),
        ("doanh thu 2,5 tỉ đồng", Decimal("2.5") * B),
        ("2.5 tỷ", Decimal("2.5") * B),
        ("2.500.000.000 đồng", Decimal(2_500_000_000)),
        ("1.200.000.000", Decimal(1_200_000_000)),
        ("thu nhập tính thuế 500 triệu đồng", 500 * M),
        ("2 tỷ 500 triệu", Decimal("2.5") * B),
        ("2.500 triệu", Decimal("2.5") * B),
        ("800 nghìn đồng", Decimal(800_000)),
        ("750 ngàn", Decimal(750_000)),
        ("1.234.567.890 đồng", Decimal(1_234_567_890)),
        ("3 tỷ đồng", 3 * B),
        ("lỗ 200 triệu", 200 * M),
    ],
)
def test_parse_vnd_reads_one_amount(quote, value):
    assert parse_vnd(quote).value == value


@pytest.mark.parametrize(
    "quote",
    [
        "năm 2025",                           # a year, not money
        "doanh thu tăng",                     # no number
        "1,200 tỷ",                           # comma + exactly three digits: ambiguous
        "doanh thu 2 tỷ, chi phí 1 tỷ",       # two amounts
        "2 tỷ rưỡi",                          # unknown word after the unit: not read surely
        "1.2.3 tỷ",                           # malformed grouping
        "",
    ],
)
def test_parse_vnd_refuses_to_guess(quote):
    assert parse_vnd(quote) is None


@pytest.mark.parametrize(
    ("quote", "approximate", "bound"),
    [
        ("khoảng 3 tỷ", True, "exact"),
        ("gần 3 tỷ", True, "exact"),
        ("xấp xỉ 3 tỷ", True, "exact"),
        ("dưới 3 tỷ", False, "upper"),
        ("không quá 3 tỷ", False, "upper"),
        ("tối đa 3 tỷ", False, "upper"),
        ("trên 50 tỷ", False, "lower"),
        ("hơn 50 tỷ", False, "lower"),
        ("ít nhất 50 tỷ", False, "lower"),
    ],
)
def test_qualifiers(quote, approximate, bound):
    parsed = parse_vnd(quote)
    assert (parsed.approximate, parsed.bound) == (approximate, bound)


def test_amounts_in_text_and_rates():
    text = "Mức 15% vì doanh thu 2025 là 2,5 tỷ đồng; 500 triệu đồng x 15% = 75 triệu đồng."
    assert [a.value for a in amounts_in_text(text)] == [Decimal("2.5") * B, 500 * M, 75 * M]
    assert rates_in_text(text) == [Decimal("0.15"), Decimal("0.15")]
    assert rates_in_text("thuế suất 15,5 %") == [Decimal("0.155")]


def test_formatting_and_space():
    assert format_vnd(Decimal("75000000")) == "75.000.000 đồng"
    assert format_vnd(Decimal("0")) == "0 đồng"
    assert format_rate(Decimal("0.15")) == "15%"
    assert format_rate(Decimal("0.155")) == "15,5%"
    assert normalize_space("  a\n\tb   c ") == "a b c"
    assert isinstance(parse_vnd("3 tỷ"), ParsedAmount)
```

- [ ] **Step 2: Run to verify RED**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_money.py -q`
Expected: collection error `ModuleNotFoundError: No module named 'app.shared.money'`.

- [ ] **Step 3: Implement**

```python
"""Deterministic reading and writing of Vietnamese money amounts and percentages (calculator spec 7).

The reader never guesses: anything it cannot read with certainty is None, and the caller asks the user again.
"""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

UNITS = {"tỷ": Decimal(10) ** 9, "tỉ": Decimal(10) ** 9, "triệu": Decimal(10) ** 6,
         "nghìn": Decimal(10) ** 3, "ngàn": Decimal(10) ** 3}
UNIT_RANK = {"tỷ": 3, "tỉ": 3, "triệu": 2, "nghìn": 1, "ngàn": 1}
APPROXIMATE = ("khoảng", "gần", "xấp xỉ", "tầm", "ước tính", "ước")
UPPER = ("dưới", "không quá", "tối đa", "chưa đến", "chưa tới", "không vượt quá")
LOWER = ("trên", "hơn", "ít nhất", "tối thiểu", "vượt")
_NUMBER = r"\d[\d.,]*\d|\d"
_TOKEN = re.compile(
    rf"(?P<number>{_NUMBER})\s*(?P<unit>tỷ|tỉ|triệu|nghìn|ngàn)?(?P<tail>\s*(?:đồng|vnđ|vnd|đ)(?![\wà-ỹ]))?",
    re.IGNORECASE,
)
_PERCENT = re.compile(r"(?P<number>\d+(?:[.,]\d+)?)\s*%")
_GROUPED = re.compile(r"\d{1,3}(?:\.\d{3})+")
_WORD_AFTER = re.compile(r"\s*([\wà-ỹ]+)", re.IGNORECASE)
Bound = Literal["exact", "upper", "lower"]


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


def _qualifier(prefix: str) -> tuple[bool, Bound]:
    window = prefix[-20:].lower()
    for words, result in ((UPPER, (False, "upper")), (LOWER, (False, "lower")), (APPROXIMATE, (True, "exact"))):
        if any(re.search(rf"(?<![\wà-ỹ]){re.escape(word)}\s*$", window) for word in words):
            return result
    return False, "exact"


def _scan(text: str) -> list[ParsedAmount] | None:
    """All money amounts; None when some money-looking token cannot be read with certainty."""
    found: list[ParsedAmount] = []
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
            index += 1  # a bare number such as a year
            continue
        number = _number(raw, bool(unit))
        if number is None:
            return None
        value = number * UNITS.get(unit, Decimal(1))
        end = match.end()
        # "2 tỷ 500 triệu": adjacent amounts with strictly decreasing units add up
        while unit and index + 1 < len(matches):
            nxt = matches[index + 1]
            nxt_unit = (nxt["unit"] or "").lower()
            if (text[end:nxt.start()].strip() or not nxt_unit or UNIT_RANK[nxt_unit] >= UNIT_RANK[unit]):
                break
            part = _number(nxt["number"], True)
            if part is None:
                return None
            value += part * UNITS[nxt_unit]
            unit, end = nxt_unit, nxt.end()
            index += 1
        if unit and not match["tail"]:
            after = _WORD_AFTER.match(text, end)
            if after and after.group(1).lower() not in {"đồng", "vnđ", "vnd", "đ"} and after.start(1) == end + 1 \
                    and text[end:after.start(1)] == " " and after.group(1).lower() in {"rưỡi", "mốt", "lẻ", "hai", "ba"}:
                return None  # "2 tỷ rưỡi": a spoken fraction this reader does not interpret
        approximate, bound = _qualifier(text[:match.start()])
        found.append(ParsedAmount(value, approximate, bound, text[match.start():end].strip()))
        index += 1
    return found


def parse_vnd(quote: str) -> ParsedAmount | None:
    amounts = _scan(quote)
    return amounts[0] if amounts and len(amounts) == 1 else None


def amounts_in_text(text: str) -> list[ParsedAmount]:
    return _scan(text) or []


def rates_in_text(text: str) -> list[Decimal]:
    return [Decimal(m["number"].replace(",", ".")) / 100 for m in _PERCENT.finditer(text or "")]


def format_vnd(value: Decimal) -> str:
    return f"{int(value):,}".replace(",", ".") + " đồng"


def format_rate(rate: Decimal) -> str:
    percent = (rate * 100).normalize()
    text = format(percent, "f").rstrip("0").rstrip(".") if "." in format(percent, "f") else format(percent, "f")
    return text.replace(".", ",") + "%"
```

The implementer may restructure `_scan` (the `rưỡi` guard is deliberately narrow) as long as every test above passes and no input outside the tests yields a number the tests would call ambiguous. Self-check before reporting: `parse_vnd("3 tỷ 3 tỷ")` must be `None` (two amounts, same unit, not added).

- [ ] **Step 4: Run GREEN**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_money.py -q` → all pass. Then `.\.venv\Scripts\python.exe -m ruff check app/shared/money.py tests/unit/test_money.py`.

- [ ] **Step 5: Checkpoint** — list the files in the report (no git).

---

### Task 2: Contract, rule rows and conditions schema

**Files:**
- Create: `app/shared/calculation.py`, `app/modules/calculators/__init__.py`, `app/modules/calculators/domain/__init__.py`, `app/modules/calculators/application/__init__.py`, `app/modules/calculators/domain/rules.py`, `app/modules/calculators/domain/conditions.py`
- Test: `tests/unit/test_calculator_contract.py`

**Interfaces:**
- Consumes: `ParsedAmount` (Task 1) only for type hints in later tasks.
- Produces (exact names; the parallel session codes against `app/shared/calculation.py`):

```python
# app/shared/calculation.py
"""Contract between the calculator module and its callers (calculator spec 6). Pure types, no I/O."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal, NotRequired, Protocol, TypedDict

CitStatus = Literal["computed", "missing_inputs", "needs_expert", "not_applicable"]
FactBasis = Literal["reported", "hypothetical"]
MISSING_ORDER = ("taxable_income", "revenue", "related_party")


class CitFact(TypedDict):
    fact_id: str
    field: str            # revenue, taxable_income, related_party, incentive, new_business; others are ignored
    period: str | None    # as written, e.g. "năm 2025"
    assertion: FactBasis
    quote: str            # the user's verbatim words
    superseded: bool
    value: NotRequired[bool | None]  # flag facts only; when absent the calculator reads the quote


@dataclass(frozen=True)
class LegalBasis:
    document_id: str
    document_number: str
    structure_path: str
    chunk_id: str
    source_quote: str


@dataclass(frozen=True)
class UsedInput:
    fact_id: str
    field: str
    period: int | None
    value: Decimal | bool
    approximate: bool = False


@dataclass(frozen=True)
class CalculationStep:
    label: str
    formula: str
    substituted: str
    result: str
    legal_basis_index: int | None


@dataclass(frozen=True)
class CitResult:
    status: CitStatus
    rate: Decimal | None = None
    amount: Decimal | None = None
    inputs: list[UsedInput] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    expert_reasons: list[str] = field(default_factory=list)
    basis: FactBasis = "reported"
    rule_ids: list[str] = field(default_factory=list)
    legal_basis: list[LegalBasis] = field(default_factory=list)
    steps: list[CalculationStep] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class CalculatorUnavailable(Exception):
    """The rule store could not be read; callers must not produce a number."""


class CitCalculatorPort(Protocol):
    async def compute(self, facts: list[CitFact], tax_year: int) -> CitResult: ...
```

```python
# app/modules/calculators/domain/rules.py
"""Rule rows as the domain sees them, with the layer-a problems the repository found (spec 5.1)."""

from dataclasses import dataclass
from decimal import Decimal

from app.shared.calculation import LegalBasis

STANDARD = "cit.rate.standard"
TIER_PREFIX = "cit.rate.tier_"
REVENUE_BASIS = "cit.revenue_basis.prior_year"
RELATED_PARTY_EXCLUSION = "cit.exclusion.related_party"
FORMULA = "cit.formula.taxable_income_times_rate"
REQUIRED_KEYS = (STANDARD, REVENUE_BASIS, RELATED_PARTY_EXCLUSION, FORMULA)

# expert_reasons codes (spec 5.1 and 8)
NO_RULE_FOR_PERIOD = "no_rule_for_period"
RULE_NEEDS_REVERIFICATION = "rule_needs_reverification"
SOURCE_VERSION_CHANGED = "source_version_changed"
SOURCE_NOT_EFFECTIVE = "source_not_effective"
SOURCE_RELATION_ADDED = "source_relation_added"
RELATED_PARTY_CONDITION = "related_party_condition"
INCENTIVE_CLAIMED = "incentive_claimed"
NEW_BUSINESS = "new_business"
LAYER_A_CODES = (RULE_NEEDS_REVERIFICATION, SOURCE_VERSION_CHANGED, SOURCE_NOT_EFFECTIVE, SOURCE_RELATION_ADDED)

# warnings
APPROXIMATE_INPUT = "approximate_input"
INCENTIVES_NOT_CONSIDERED = "incentives_not_considered"
LOSS_NO_TAX = "loss_no_tax"


@dataclass(frozen=True)
class RuleRow:
    id: str
    rule_key: str
    value: Decimal | None
    unit: str                      # rate | vnd | none
    conditions: dict
    period_from: int
    period_to: int | None
    basis: LegalBasis
    problems: tuple[str, ...] = ()  # layer-a codes for the tax year asked; empty means usable

    def covers(self, tax_year: int) -> bool:
        return self.period_from <= tax_year and (self.period_to is None or tax_year <= self.period_to)
```

```python
# app/modules/calculators/domain/conditions.py
"""Validated `conditions` per tax type (spec 4.3): unknown keys are refused so a typo cannot silently drop a rule."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.modules.calculators.domain.rules import TIER_PREFIX


class CitConditions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    revenue_min_exclusive: Decimal | None = None
    revenue_max: Decimal | None = None
    revenue_period: Literal["prior_year"] | None = None
    not_for: list[Literal["related_party"]] = []

    @model_validator(mode="after")
    def bounds(self):
        if (self.revenue_min_exclusive is not None and self.revenue_max is not None
                and self.revenue_min_exclusive >= self.revenue_max):
            raise ValueError("revenue_min_exclusive must be below revenue_max")
        return self


def validate_conditions(rule_key: str, raw: dict) -> CitConditions:
    """Raise ValueError (pydantic ValidationError is a ValueError) when the conditions do not fit the key."""
    conditions = CitConditions.model_validate(raw or {})
    is_tier = rule_key.startswith(TIER_PREFIX)
    if is_tier and (conditions.revenue_max is None or conditions.revenue_period != "prior_year"):
        raise ValueError(f"{rule_key} needs revenue_max and revenue_period=prior_year")
    if not is_tier and conditions != CitConditions():
        raise ValueError(f"{rule_key} takes no conditions")
    return conditions
```

- [ ] **Step 1: Write the failing tests** (`tests/unit/test_calculator_contract.py`)

```python
from decimal import Decimal

import pytest

from app.modules.calculators.domain.conditions import validate_conditions
from app.modules.calculators.domain.rules import RuleRow
from app.shared.calculation import CitResult, LegalBasis

BASIS = LegalBasis("d", "113/VBHN-VPQH", "Điều 10", "c", "Thuế suất 15%")


def test_tier_conditions_validate():
    c = validate_conditions("cit.rate.tier_15", {"revenue_max": "3000000000", "revenue_period": "prior_year",
                                                 "not_for": ["related_party"]})
    assert c.revenue_max == Decimal(3_000_000_000)


@pytest.mark.parametrize(
    ("key", "raw"),
    [
        ("cit.rate.tier_15", {"revenue_maxx": 1}),                                  # typo key
        ("cit.rate.tier_15", {"revenue_period": "prior_year"}),                     # tier without max
        ("cit.rate.tier_17", {"revenue_min_exclusive": 5, "revenue_max": 3, "revenue_period": "prior_year"}),
        ("cit.rate.standard", {"revenue_max": 1, "revenue_period": "prior_year"}),  # non-tier with conditions
        ("cit.rate.tier_15", {"revenue_max": 1, "revenue_period": "current_year"}),
    ],
)
def test_bad_conditions_are_refused(key, raw):
    with pytest.raises(ValueError):
        validate_conditions(key, raw)


def test_rule_row_covers_periods():
    row = RuleRow("r", "cit.rate.standard", Decimal("0.2"), "rate", {}, 2025, 2026, BASIS)
    assert [row.covers(y) for y in (2024, 2025, 2026, 2027)] == [False, True, True, False]
    assert RuleRow("r", "k", None, "none", {}, 2025, None, BASIS).covers(2099)


def test_result_defaults_are_independent():
    a, b = CitResult("computed"), CitResult("computed")
    a.warnings.append("x")
    assert b.warnings == []
```

- [ ] **Step 2: RED** — `.\.venv\Scripts\python.exe -m pytest tests/unit/test_calculator_contract.py -q` → `ModuleNotFoundError`.
- [ ] **Step 3: Implement** the four modules exactly as above (empty `__init__.py` files with a one-line docstring each: `"""Deterministic tax calculators (calculator spec)."""` for the package).
- [ ] **Step 4: GREEN** — same command passes; also run `.\.venv\Scripts\python.exe -m pytest tests/unit/test_architecture.py -q` (must stay green) and ruff on the new files.
- [ ] **Step 5: Checkpoint** — list files.

---

### Task 3: Flag reader and `evaluate_cit`

**Files:**
- Create: `app/modules/calculators/domain/flags.py`, `app/modules/calculators/domain/cit.py`
- Test: `tests/unit/test_cit_rules.py`, plus `tests/unit/cit_rule_fixtures.py` (shared test helper: in-memory rows mirroring the seed file; Task 8 reuses it)

**Interfaces:**
- Consumes: Task 1 `parse_vnd`, `format_vnd`, `format_rate`, `ParsedAmount`; Task 2 everything.
- Produces:
  - `read_flag(fact: CitFact) -> bool | None`
  - `period_year(period: str | None) -> int | None`
  - `evaluate_cit(facts: list[CitFact], tax_year: int, rules: list[RuleRow]) -> CitResult`
  - test helper `tests/unit/cit_rule_fixtures.py`: `rules(problems: dict[str, tuple[str, ...]] | None = None, period_from: int = 2025) -> list[RuleRow]` and `fact(field, quote, period=None, assertion="reported", fact_id=None, superseded=False, value=...) -> CitFact`

**Rules (spec 8; implement exactly):**

1. Usable facts: `superseded` false. `basis = "hypothetical"` if any fact actually used has `assertion == "hypothetical"`.
2. `period_year`: exactly one 4-digit year `19xx|20xx` in the text → int; zero or several → `None`.
3. Revenue candidates: `field == "revenue"` and `period_year == tax_year - 1`. Taxable income candidates: `field == "taxable_income"` and `period_year in (None, tax_year)`. Parse with `parse_vnd`; unparsable candidates are dropped. If the remaining candidates disagree (different `value` or `bound`) the field is unknown. Two identical readings count as one.
4. Flags (`related_party`, `incentive`, `new_business`): `fact.get("value")` when it is a bool, else `read_flag`. Several facts that disagree → unknown.
5. `read_flag`: split the quote on `,`, `;`, ` và `, ` nhưng `, ` còn `. Keep clauses mentioning the subject's keywords — related_party: `liên kết`, `công ty con`, `công ty mẹ`; incentive: `ưu đãi`, `miễn`, `giảm thuế`; new_business: `mới thành lập`, `dưới 12 tháng`, `chưa đủ 12 tháng`. A clause is negative when it contains `không`, `chưa`, `không phải` before the keyword (but `chưa đủ 12 tháng` counts as positive for new_business). All kept clauses negative → `False`; all positive → `True`; none or mixed → `None`.
6. Rules for the year: keep rows with `covers(tax_year)`. A key needed but absent → `needs_expert` `no_rule_for_period`. Tiers = rows whose key starts with `cit.rate.tier_`. A row used whose `problems` is non-empty → `needs_expert` with those codes (deduplicated, in `LAYER_A_CODES` order); `rate` and `amount` are `None`.
7. Revenue interval: exact → `[v, v]`; `upper` → `(0, v]`; `lower` → `(v, ∞)`; `approximate` → `[v, v]` only if `v` is at least 10% away from every tier `revenue_max` and `revenue_min_exclusive`, else unknown, and add warning `approximate_input`. A tier fits when the whole interval satisfies `min_exclusive < x ≤ max`. Standard fits when the interval lies entirely above the largest tier `revenue_max`. Nothing fits (interval straddles a threshold) → revenue missing.
8. If a tier fits: related_party `True` → `needs_expert` `related_party_condition`; unknown → missing `related_party`; `False` → the exclusion row is cited in a step.
9. incentive `True` → `needs_expert` `incentive_claimed`; incentive not `False` → warning `incentives_not_considered`. new_business `True` → `needs_expert` `new_business`.
10. Taxable income: `bound != "exact"` → missing; `approximate` → used, warning `approximate_input`. `amount = (value * rate).quantize(Decimal(1), ROUND_HALF_UP)`; `value <= 0` → `amount = 0`, warning `loss_no_tax`.
11. Status: any expert reason → `needs_expert` (rate/amount `None`, `missing_fields` still listed). Else any missing → `missing_inputs` (`rate` set when a tier/standard was chosen). Else `computed`. `missing_fields` follow `MISSING_ORDER`. `not_applicable` is never returned in this version.
12. `legal_basis`: one entry per row used, in order revenue basis, chosen rate row, exclusion (if used), formula; `rule_ids` in the same order. `steps` (only when `computed`):
    - "Xác định thuế suất": formula `"Doanh thu kỳ trước liền kề ≤ <format_vnd(max)>"` (or the tier/standard description), substituted `format_vnd(revenue)`, result `format_rate(rate)`, index of the rate row.
    - "Điều kiện loại trừ" (tiers only): formula `"Không là công ty con/có quan hệ liên kết"`, substituted `"không"`, result `"không loại trừ"`, index of the exclusion row.
    - "Tính số thuế": formula `"Thu nhập tính thuế × thuế suất"`, substituted `f"{format_vnd(ti)} × {format_rate(rate)}"`, result `format_vnd(amount)`, index of the formula row.

- [ ] **Step 1: Write the test helper and failing tests**

```python
# tests/unit/cit_rule_fixtures.py
"""In-memory CIT rule rows mirroring app/data/calculator_rules.cit.v1.json, for pure unit tests."""

import json
from decimal import Decimal
from pathlib import Path

from app.modules.calculators.domain.rules import RuleRow
from app.shared.calculation import CitFact, LegalBasis

SEED = Path(__file__).resolve().parents[2] / "app" / "data" / "calculator_rules.cit.v1.json"
FALLBACK = [
    {"rule_key": "cit.rate.standard", "value": "0.20", "unit": "rate", "conditions": {}},
    {"rule_key": "cit.rate.tier_15", "value": "0.15", "unit": "rate",
     "conditions": {"revenue_max": "3000000000", "revenue_period": "prior_year", "not_for": ["related_party"]}},
    {"rule_key": "cit.rate.tier_17", "value": "0.17", "unit": "rate",
     "conditions": {"revenue_min_exclusive": "3000000000", "revenue_max": "50000000000",
                    "revenue_period": "prior_year", "not_for": ["related_party"]}},
    {"rule_key": "cit.revenue_basis.prior_year", "value": None, "unit": "none", "conditions": {}},
    {"rule_key": "cit.exclusion.related_party", "value": None, "unit": "none", "conditions": {}},
    {"rule_key": "cit.formula.taxable_income_times_rate", "value": None, "unit": "none", "conditions": {}},
]


def _specs() -> list[dict]:
    if SEED.exists():  # Task 7 adds the seed file; until then the fallback mirrors it
        return json.loads(SEED.read_text(encoding="utf-8"))["rules"]
    return FALLBACK


def rules(problems: dict[str, tuple[str, ...]] | None = None, period_from: int = 2025) -> list[RuleRow]:
    problems = problems or {}
    return [
        RuleRow(
            id=spec["rule_key"], rule_key=spec["rule_key"],
            value=Decimal(spec["value"]) if spec["value"] is not None else None, unit=spec["unit"],
            conditions=spec["conditions"], period_from=period_from, period_to=None,
            basis=LegalBasis("doc", spec.get("document_number", "113/VBHN-VPQH"),
                             spec.get("structure_path", "Điều 10"), "chunk-" + spec["rule_key"],
                             spec.get("source_quote", "quote")),
            problems=problems.get(spec["rule_key"], ()),
        )
        for spec in _specs()
    ]


_counter = iter(range(1, 10_000))


def fact(field, quote, period=None, assertion="reported", fact_id=None, superseded=False, **extra) -> CitFact:
    item: CitFact = {"fact_id": fact_id or f"F{next(_counter)}", "field": field, "period": period,
                     "assertion": assertion, "quote": quote, "superseded": superseded}
    item.update(extra)
    return item
```

```python
# tests/unit/test_cit_rules.py
from decimal import Decimal

import pytest

from app.modules.calculators.domain.cit import evaluate_cit, period_year
from app.modules.calculators.domain.flags import read_flag
from tests.unit.cit_rule_fixtures import fact, rules

NOT_RELATED = fact("related_party", "không phải công ty con, không có quan hệ liên kết")
NO_INCENTIVE = fact("incentive", "không thuộc diện ưu đãi")


def base(revenue="Tổng doanh thu năm 2025 là 2,5 tỷ đồng", income="thu nhập tính thuế 500 triệu đồng",
         income_period="năm 2026", extra=()):
    facts = [fact("revenue", revenue, "năm 2025"), NOT_RELATED, NO_INCENTIVE, *extra]
    if income is not None:
        facts.append(fact("taxable_income", income, income_period))
    return facts


def test_acceptance_case_15_percent():
    result = evaluate_cit(base(), 2026, rules())
    assert (result.status, result.rate, result.amount) == ("computed", Decimal("0.15"), Decimal(75_000_000))
    assert [s.label for s in result.steps] == ["Xác định thuế suất", "Điều kiện loại trừ", "Tính số thuế"]
    assert result.steps[-1].substituted == "500.000.000 đồng × 15%"
    assert result.steps[-1].result == "75.000.000 đồng"
    assert result.rule_ids == ["cit.revenue_basis.prior_year", "cit.rate.tier_15",
                               "cit.exclusion.related_party", "cit.formula.taxable_income_times_rate"]
    assert result.warnings == []


@pytest.mark.parametrize(
    ("revenue", "rate"),
    [
        ("doanh thu năm 2025 là 3 tỷ đồng", "0.15"),                 # exactly the threshold
        ("doanh thu năm 2025 là 3.000.000.001 đồng", "0.17"),        # one đồng above
        ("doanh thu năm 2025 là 50 tỷ đồng", "0.17"),
        ("doanh thu năm 2025 là 50.000.000.001 đồng", "0.20"),
        ("doanh thu năm 2025 dưới 3 tỷ", "0.15"),
        ("doanh thu năm 2025 trên 50 tỷ", "0.20"),
    ],
)
def test_tiers(revenue, rate):
    assert evaluate_cit(base(revenue=revenue), 2026, rules()).rate == Decimal(rate)


def test_standard_rate_does_not_need_related_party():
    facts = [fact("revenue", "doanh thu năm 2025 là 60 tỷ", "năm 2025"),
             fact("taxable_income", "thu nhập tính thuế 1 tỷ", "năm 2026")]
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.amount) == ("computed", Decimal(200_000_000))
    assert "related_party" not in result.missing_fields


def test_odd_amount_rounds_half_up():
    result = evaluate_cit(base(revenue="doanh thu năm 2025 là 10 tỷ", income="1.234.567.890 đồng"), 2026, rules())
    assert result.amount == Decimal(209_876_541)  # 1.234.567.890 × 17% = 209.876.541,3


@pytest.mark.parametrize(
    ("facts", "missing"),
    [
        (base(income=None), ["taxable_income"]),
        ([fact("revenue", "doanh thu năm 2026 là 2 tỷ", "năm 2026"), NOT_RELATED,
          fact("taxable_income", "500 triệu", "năm 2026")], ["revenue"]),
        ([fact("revenue", "doanh thu năm 2025 là 2 tỷ", "năm 2025"),
          fact("taxable_income", "500 triệu", "năm 2026")], ["related_party"]),
        (base(revenue="doanh thu năm 2025 khoảng 3 tỷ"), ["revenue"]),
        (base(revenue="doanh thu năm 2025 trên 3 tỷ"), ["revenue"]),
        (base(income="hơn 500 triệu"), ["taxable_income"]),
        (base(income="2 tỷ rưỡi"), ["taxable_income"]),
    ],
)
def test_missing_inputs(facts, missing):
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.missing_fields, result.amount) == ("missing_inputs", missing, None)


def test_missing_income_still_reports_rate():
    assert evaluate_cit(base(income=None), 2026, rules()).rate == Decimal("0.15")


def test_conflicting_revenue_is_unknown_and_superseded_is_ignored():
    conflicting = base(extra=[fact("revenue", "doanh thu năm 2025 là 4 tỷ", "năm 2025")])
    assert evaluate_cit(conflicting, 2026, rules()).missing_fields == ["revenue"]
    replaced = base(extra=[fact("revenue", "doanh thu năm 2025 là 4 tỷ", "năm 2025", superseded=True)])
    assert evaluate_cit(replaced, 2026, rules()).rate == Decimal("0.15")


@pytest.mark.parametrize(
    ("extra", "reason"),
    [
        ([fact("related_party", "là công ty con của tập đoàn X")], "related_party_condition"),
        ([fact("incentive", "được hưởng ưu đãi thuế")], "incentive_claimed"),
        ([fact("new_business", "công ty mới thành lập năm 2025")], "new_business"),
    ],
)
def test_needs_expert(extra, reason):
    facts = [f for f in base() if f["field"] not in {e["field"] for e in extra}] + extra
    result = evaluate_cit(facts, 2026, rules())
    assert (result.status, result.rate, result.amount) == ("needs_expert", None, None)
    assert reason in result.expert_reasons


def test_layer_a_problem_blocks_the_number():
    result = evaluate_cit(base(), 2026, rules({"cit.rate.tier_15": ("source_version_changed",)}))
    assert (result.status, result.expert_reasons, result.amount) == ("needs_expert", ["source_version_changed"], None)


def test_no_rule_for_period():
    assert evaluate_cit(base(), 2024, rules()).expert_reasons == ["no_rule_for_period"]


def test_loss_hypothetical_approximate_and_incentive_warning():
    loss = evaluate_cit(base(income="lỗ 200 triệu"), 2026, rules())
    assert (loss.status, loss.amount, loss.warnings) == ("computed", Decimal(0), ["loss_no_tax"])
    negative = evaluate_cit(base(income="0 đồng"), 2026, rules())
    assert (negative.status, negative.amount, negative.warnings) == ("computed", Decimal(0), ["loss_no_tax"])
    hypo = evaluate_cit(
        [fact("revenue", "doanh thu năm 2025 là 2,5 tỷ", "năm 2025"), NOT_RELATED, NO_INCENTIVE,
         fact("taxable_income", "nếu thu nhập tính thuế là 800 triệu", "năm 2026", assertion="hypothetical")],
        2026, rules())
    assert (hypo.basis, hypo.amount) == ("hypothetical", Decimal(120_000_000))
    approx = evaluate_cit(base(income="khoảng 500 triệu"), 2026, rules())
    assert approx.warnings == ["approximate_input"]
    silent = evaluate_cit([f for f in base() if f["field"] != "incentive"], 2026, rules())
    assert silent.warnings == ["incentives_not_considered"]


@pytest.mark.parametrize(
    ("text", "year"),
    [("năm 2025", 2025), ("2026", 2026), (None, None), ("năm 2024 và 2025", None), ("kỳ này", None)],
)
def test_period_year(text, year):
    assert period_year(text) == year


@pytest.mark.parametrize(
    ("field", "quote", "value"),
    [
        ("related_party", "không phải công ty con, không có quan hệ liên kết", False),
        ("related_party", "là công ty con của công ty mẹ ở Singapore", True),
        ("related_party", "không phải công ty con nhưng có quan hệ liên kết với công ty B", None),
        ("related_party", "kinh doanh siêu thị", None),
        ("incentive", "không thuộc diện ưu đãi", False),
        ("new_business", "hoạt động chưa đủ 12 tháng", True),
    ],
)
def test_read_flag(field, quote, value):
    assert read_flag(fact(field, quote)) is value


def test_explicit_flag_value_wins():
    assert read_flag(fact("related_party", "là công ty con", value=False)) is False
```

Rule 10 addition (decided): a taxable-income quote containing the word `lỗ` (or `âm`) means the value is ≤ 0 → `amount = 0`, warning `loss_no_tax`, whatever number follows.

- [ ] **Step 2: RED** — `.\.venv\Scripts\python.exe -m pytest tests/unit/test_cit_rules.py -q` → `ModuleNotFoundError`.
- [ ] **Step 3: Implement** `flags.py` and `cit.py` following rules 1–12. Keep `evaluate_cit` free of I/O. Suggested shape:

```python
def evaluate_cit(facts, tax_year, rules):
    usable = [f for f in facts if not f["superseded"]]
    rows = {r.rule_key: r for r in rules if r.covers(tax_year)}
    tiers = sorted((r for k, r in rows.items() if k.startswith(TIER_PREFIX)),
                   key=lambda r: Decimal(r.conditions["revenue_max"]))
    missing, reasons, warnings, used, inputs = [], [], [], [], []
    if any(k not in rows for k in REQUIRED_KEYS) or not tiers:
        return CitResult("needs_expert", expert_reasons=[NO_RULE_FOR_PERIOD], basis=_basis(usable))
    ...  # revenue → rate row; flags; taxable income; layer-a problems of every row in `used`
```

- [ ] **Step 4: GREEN** — the command above passes; ruff clean on the new files.
- [ ] **Step 5: Checkpoint** — list files and the `lỗ` decision.

---

### Task 4: Models and migration 0009

**Files:**
- Modify: `app/infrastructure/persistence/models.py` (append after `LegalAdminAudit`)
- Create: `migrations/versions/0009_cit_calculator.py`
- Test: `tests/integration/test_calculator_migration.py`; keep `tests/integration/test_review_fixes.py::test_migration_upgrade_matches_models_on_a_fresh_database` green; `tests/unit/test_models.py` if it enumerates tables (update the expected set).

**Interfaces:**
- Produces: ORM classes `CalculatorRule` (`__tablename__ = "calculator_rules"`) and `CalculatorRuleAudit` (`"calculator_rule_audit"`), columns exactly as spec 4.1 / 4.2 plus `verified_relation_ids`.

```python
class CalculatorRule(Base):
    """One versioned calculator parameter with its verbatim legal basis (calculator spec 4.1)."""

    __tablename__ = "calculator_rules"
    __table_args__ = (
        ForeignKeyConstraint(
            ["verified_version_id", "legal_document_id"],
            ["legal_document_versions.id", "legal_document_versions.document_id"],
            name="fk_calculator_rules_version_document", ondelete="RESTRICT",
        ),
        CheckConstraint("tax_type IN ('CIT')", name="ck_calculator_rules_tax_type"),
        CheckConstraint("unit IN ('rate', 'vnd', 'none')", name="ck_calculator_rules_unit"),
        CheckConstraint("status IN ('active', 'needs_reverification', 'retired')", name="ck_calculator_rules_status"),
        CheckConstraint("period_to IS NULL OR period_to >= period_from", name="ck_calculator_rules_period"),
        Index("ix_calculator_rules_type_status_period", "tax_type", "status", "period_from"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    tax_type: Mapped[str] = mapped_column(String(20), default="CIT")
    rule_key: Mapped[str] = mapped_column(String(80))
    value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6))
    unit: Mapped[str] = mapped_column(String(10))
    conditions: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    period_from: Mapped[int] = mapped_column(Integer)
    period_to: Mapped[int | None] = mapped_column(Integer)
    legal_document_id: Mapped[str] = mapped_column(ForeignKey("legal_documents.id", ondelete="RESTRICT"), index=True)
    verified_version_id: Mapped[str] = mapped_column(UUID(as_uuid=False))
    verified_relation_ids: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    structure_path: Mapped[str] = mapped_column(String(512))
    chunk_id: Mapped[str] = mapped_column(ForeignKey("legal_chunks.id", ondelete="RESTRICT"))
    source_quote: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="active")
    review_reason: Mapped[str | None] = mapped_column(Text)
    verified_by: Mapped[int | None] = mapped_column(BigInteger)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow,
                                                 server_default=text("now()"))


class CalculatorRuleAudit(Base):
    """Append-only log of reviewer writes on calculator rules (calculator spec 4.2)."""

    __tablename__ = "calculator_rule_audit"
    __table_args__ = (
        CheckConstraint("action IN ('create', 'confirm', 'retire', 'flag')", name="ck_calculator_rule_audit_action"),
        Index("ix_calculator_rule_audit_rule_created", "rule_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    actor_id: Mapped[int] = mapped_column(BigInteger)
    actor_roles: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    action: Mapped[str] = mapped_column(String(20))
    rule_id: Mapped[str] = mapped_column(UUID(as_uuid=False))  # logical reference: history outlives nothing else
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=text("now()"))
```

Import `Numeric` in the `sqlalchemy` import block if not present. The migration mirrors these definitions with `op.create_table` (no `create_all`), `revision = "0009"`, `down_revision = "0008"`; `downgrade()` drops `calculator_rule_audit` then `calculator_rules`. Copy the style of `0008_legal_corpus_admin.py` (module docstring with Revision ID / Revises).

- [ ] **Step 1: Failing test** `tests/integration/test_calculator_migration.py`: on a fresh database `ai_calc_migration_test` (copy the create/drop pattern of `test_migration_upgrade_matches_models_on_a_fresh_database` in `tests/integration/test_review_fixes.py`, including restoring `DATABASE_URL` and `get_settings.cache_clear()` in `finally`): `upgrade head` → both tables exist and `alembic_version` is `0009`; `downgrade 0008` → both tables gone, `legal_admin_audit` still present; `upgrade head` again succeeds.
- [ ] **Step 2: RED** — `.\.venv\Scripts\python.exe -m pytest tests/integration/test_calculator_migration.py -q` fails (no revision 0009).
- [ ] **Step 3: Implement** models + migration.
- [ ] **Step 4: GREEN** — run, one at a time: `tests/integration/test_calculator_migration.py`, `tests/integration/test_review_fixes.py`, `tests/integration/test_legal_admin_migration.py`, then `tests/unit/test_models.py`. Ruff on touched files.
- [ ] **Step 5: Checkpoint** — list files. Do NOT run alembic against the real `ai` DB.

---

### Task 5: Rule snapshot repository (layer a) and `CitCalculator`

**Files:**
- Create: `app/modules/calculators/application/ports.py`, `app/modules/calculators/application/service.py`, `app/infrastructure/persistence/calculator_rule_repository.py`
- Test: `tests/unit/test_cit_calculator_service.py`, `tests/integration/test_calculator_layer_a.py`, helper `tests/integration/calculator_helpers.py`

**Interfaces:**
- Consumes: Tasks 2–4; legal admin helpers `tests/integration/legal_admin_helpers.py` (`make_service`, `make_pipeline`, `publish_new`, `new_version`, `docx_bytes`, `metadata`, `REVIEWER`).
- Produces:

```python
# app/modules/calculators/application/ports.py
from typing import Protocol

from app.modules.calculators.domain.rules import RuleRow


class RuleSnapshotSource(Protocol):
    async def snapshot(self, tax_type: str, tax_year: int) -> list[RuleRow]:
        """Rows not retired that cover tax_year, each with its layer-a problems for that year."""
```

```python
# app/modules/calculators/application/service.py
class CitCalculator:  # implements app.shared.calculation.CitCalculatorPort
    def __init__(self, source: RuleSnapshotSource) -> None: ...
    async def compute(self, facts: list[CitFact], tax_year: int) -> CitResult:
        # source errors other than ValueError -> raise CalculatorUnavailable from exc
        return evaluate_cit(facts, tax_year, await self.source.snapshot("CIT", tax_year))
```

```python
# app/infrastructure/persistence/calculator_rule_repository.py
class SqlAlchemyRuleSnapshotSource:
    def __init__(self, session_factory) -> None: ...
    async def snapshot(self, tax_type: str, tax_year: int) -> list[RuleRow]: ...

def layer_a_problems(rule: CalculatorRule, document: LegalDocument, chunk: LegalChunk,
                     incoming_relation_ids: set[str], tax_year: int) -> tuple[str, ...]:
    """Spec 5.1, in LAYER_A_CODES order. Pure; also used by the admin list (Task 6) and the drift script (Task 7)."""
```

`layer_a_problems` (exact):
- `rule.status == "needs_reverification"` → `rule_needs_reverification`
- `document.status != "active"` or `document.active_version_id != rule.verified_version_id` → `source_version_changed`
- end = `date(tax_year, 12, 31)`; `document.effective_to` not None and `<= end`, or `chunk.status != "active"`, or `chunk.effective_to` not None and `<= end` → `source_not_effective`
- `incoming_relation_ids - set(rule.verified_relation_ids)` non-empty → `source_relation_added`

`snapshot` loads in one session: rules (`tax_type`, `status != 'retired'`, `period_from <= tax_year`, `period_to IS NULL OR period_to >= tax_year`) joined to `LegalDocument` and `LegalChunk`, plus incoming relation ids per document (`LegalDocumentRelation.related_document_id IN (...)`, any `relation_type`). Builds `RuleRow` with `LegalBasis(document_id, document.document_number, rule.structure_path, rule.chunk_id, rule.source_quote)`.

Test helper `tests/integration/calculator_helpers.py`:
- `async def seed_cit_rules(session_factory, *, documents: dict | None = None) -> dict[str, str]`: creates (directly via ORM, like `tests/integration/test_amendment_context.py::seed`) two `LegalDocument` rows `113/VBHN-VPQH` and `19/VBHN-BTC` with `status="active"`, a `LegalDocumentVersion` each (`review_status="published"`, set `active_version_id`), chunks whose `content` contains the six seed quotes (`Điều 10`, `Điều 11` of 113; `Điều 11 > Khoản 4` of 19), and the six `CalculatorRule` rows (values as `tests/unit/cit_rule_fixtures.FALLBACK`, `period_from=2025`, `verified_version_id` = that version, `verified_relation_ids=[]`, `chunk_id` = the matching chunk). Returns `{rule_key: rule_id, "doc_113": id, "doc_19": id, "version_113": id, ...}`.

- [ ] **Step 1: Failing tests**
  - Unit `tests/unit/test_cit_calculator_service.py`: a fake source returning `tests/unit/cit_rule_fixtures.rules()` → `compute` gives 75.000.000 for the acceptance facts; a source raising `RuntimeError` → `CalculatorUnavailable`; `layer_a_problems` table test with plain objects (`types.SimpleNamespace`) for each of the four codes and for a clean row (empty tuple), including document `effective_to = date(2026, 6, 30)` with `tax_year=2026` → `source_not_effective` and `effective_to = date(2027, 1, 1)` → clean.
  - Integration `tests/integration/test_calculator_layer_a.py` (`pytestmark = pytest.mark.integration`):
    1. seeded rows → `CitCalculator(SqlAlchemyRuleSnapshotSource(session_factory)).compute(acceptance facts, 2026)` → `computed`, 75.000.000, `legal_basis[1].document_number == "113/VBHN-VPQH"`.
    2. set `legal_documents.active_version_id` of 113 to a new published version row → `needs_expert`, `source_version_changed`.
    3. set 113 `effective_to = date(2026, 3, 1)` (option B replacement shape) → `source_not_effective`.
    4. insert a `LegalDocumentRelation(document_id=<other doc>, related_document_id=doc_113, relation_type="amends")` → `source_relation_added`.
    5. set tier_15 `status="needs_reverification"` → `rule_needs_reverification`.
    6. retired rows are not returned; a row with `period_to=2025` is not returned for 2026.
    7. **Review Focus 3, through the real legal admin service:** using `legal_admin_helpers` (`make_service`, `make_pipeline`, `publish_new`, `docx_bytes`, `metadata`), publish a fixture document A, create a `CalculatorRule` pointing at one of A's active chunks (quote = a sentence from `legal_admin_helpers.CLAUSE`, `verified_version_id = A.active_version_id`), then publish B with relation `{"relation_type": "replaces", "target_document_id": A.id, "effective_from": SWITCH}` → snapshot for the current year reports `source_not_effective` and `source_relation_added` for that rule; `withdraw` B is not needed. Use `TaxType`-agnostic `rule_key` `cit.rate.standard` and `period_from = TODAY.year`.
- [ ] **Step 2: RED** — run each test file (one process at a time) → import errors.
- [ ] **Step 3: Implement** ports, service, repository.
- [ ] **Step 4: GREEN** — `tests/unit/test_cit_calculator_service.py`, then `tests/integration/test_calculator_layer_a.py`, then `tests/unit/test_architecture.py`. Ruff.
- [ ] **Step 5: Checkpoint.**

---

### Task 6: Rule admin use cases and HTTP API

**Files:**
- Create: `app/modules/calculators/application/rules_admin.py`, `app/modules/calculators/api.py`
- Modify: `app/modules/calculators/application/ports.py` (admin UoW protocol), `app/infrastructure/persistence/calculator_rule_repository.py` (`SqlAlchemyCalculatorRulesUnitOfWork`), `app/entrypoints/schemas.py` (request/response models), `app/bootstrap.py` (`get_cit_calculator`, `get_calculator_rules_service`), `app/main.py` (include router), `tests/unit/test_route_policies.py` (EXPECTED rows), `docs/integration/openapi.json` (regenerate)
- Test: `tests/unit/test_calculator_rules_admin.py`, `tests/integration/test_calculator_api.py`

**Interfaces:**
- Consumes: Tasks 2–5, `app.modules.ingestion.ports.Actor` must NOT be imported (module boundary) — define `Actor` locally in `calculators/application/ports.py`: `@dataclass(frozen=True) class Actor: user_id: int; roles: tuple[str, ...]`.
- Produces:

```python
class CalculatorRulesService:
    def __init__(self, uow_factory) -> None: ...
    async def list_rules(self, status: str | None, period: int | None) -> list[dict]
    async def rule(self, rule_id: str) -> dict                       # includes chunk_content and audit list
    async def create(self, actor: Actor, payload: RuleCreate) -> dict
    async def confirm(self, actor: Actor, rule_id: str, expected_updated_at: datetime, reason: str | None) -> dict
    async def retire(self, actor: Actor, rule_id: str, reason: str) -> dict
    async def flag(self, actor: Actor, rule_id: str, reason: str) -> dict
```

`RuleCreate` (dataclass in `rules_admin.py`): `rule_key, value: Decimal | None, unit, conditions: dict, period_from: int, period_to: int | None, legal_document_id: str, structure_path: str, source_quote: str, reason: str, supersedes_rule_id: str | None`.

Behaviour (exact):
- Every write: open UoW, `pg_advisory_xact_lock(hashtext('calculator_rules:' || rule_key))`, do the work, write one `CalculatorRuleAudit` row (`before`/`after` = JSON-safe dict of the row: Decimals as strings, datetimes ISO), commit.
- `create`: `validate_conditions(rule_key, conditions)` → on error `InvalidInput(code="invalid_input")`. Document must exist and be `active` with an `active_version_id`, else `InvalidInput("... not active", code="invalid_input")`. Quote match: chunks with `document_version_id == active_version_id`, `status == "active"`, `structure_path == payload.structure_path`, and `normalize_space(source_quote) in normalize_space(chunk.content)`; zero → `InvalidInput(code="quote_not_found")` (422); more than one → `Conflict(code="quote_ambiguous")`. Overlap: another row with same `rule_key`, `status != "retired"`, overlapping `[period_from, period_to]` → if it is `supersedes_rule_id` and its `period_from < payload.period_from`, set its `period_to = payload.period_from - 1`; the single `create` audit entry of the new row records that change as `before = {"superseded": <old row before>}`, `after = {"rule": <new row>, "superseded": <old row after>}`. Otherwise `Conflict(code="rule_overlap")`. Store `verified_version_id = active_version_id`, `verified_relation_ids` = ids of relations whose `related_document_id` is the document, `verified_by = created_by = actor.user_id`, `verified_at = now`.
- `confirm`: row not found → `NotFound`; `retired` → `Conflict(code="invalid_state")`; `row.updated_at != expected_updated_at` → `Conflict(code="stale_rule")`; quote match against the current active version as in `create`: zero → `Conflict(code="quote_not_found")`, many → `Conflict(code="quote_ambiguous")`; then update `chunk_id`, `verified_version_id`, `verified_relation_ids`, `verified_by/at`, `status = "active"`, `review_reason = None`.
- `retire`: `retired` already → `Conflict(code="invalid_state")`; set `status = "retired"`, `review_reason = reason`.
- `flag`: `retired` → `Conflict(code="invalid_state")`; set `status = "needs_reverification"`, `review_reason = reason`.
- `list_rules` / `rule`: each item has `validity`: `{"ok": bool, "problems": [codes for period (or the current year when no period filter)]}` from `layer_a_problems`. Ordered by `rule_key`, `period_from`.

HTTP (`app/modules/calculators/api.py`, `router = APIRouter(prefix="/ai/calculators/rules", tags=["calculators"])`):

| Method, path | Policy | Body / query | Response model |
|---|---|---|---|
| `GET ""` | `legal_read` | `status: RuleStatus | None`, `period: int | None (ge=2000, le=2100)` | `CalculatorRuleList` (`items: list[CalculatorRuleOut]`) |
| `GET "/{rule_id}"` | `legal_read` | | `CalculatorRuleDetail` |
| `POST ""` | `legal_write` | `CalculatorRuleCreate` | `CalculatorRuleOut`, 201 |
| `POST "/{rule_id}/confirm"` | `legal_write` | `CalculatorRuleConfirm` (`expected_updated_at: datetime`, `reason: str | None`) | `CalculatorRuleOut` |
| `POST "/{rule_id}/retire"` | `legal_write` | `ReasonRequest` | `CalculatorRuleOut` |
| `POST "/{rule_id}/flag"` | `legal_write` | `ReasonRequest` | `CalculatorRuleOut` |

`CalculatorRuleOut` fields: `id, tax_type, rule_key, value (str | None, Decimal as string), unit, conditions, period_from, period_to, legal_document_id, document_number, structure_path, chunk_id, source_quote, status, review_reason, verified_version_id, verified_by, verified_at, created_by, created_at, updated_at, validity`. `CalculatorRuleCreate`: `rule_key (pattern ^cit\.[a-z0-9_.]+$, max 80), value: Decimal | None, unit: Literal["rate","vnd","none"], conditions: dict = {}, period_from: int (2000..2100), period_to: int | None, legal_document_id: UUID, structure_path: str (1..512), source_quote: str (1..2000), reason: str (1..4000), supersedes_rule_id: UUID | None`. The actor comes from `Principal.user_ref` (`legal_write` is user-only, so it is set) — mirror `app/modules/ingestion/api.py::actor`.

`app/bootstrap.py`:

```python
def get_cit_calculator() -> CitCalculator:
    return CitCalculator(SqlAlchemyRuleSnapshotSource(get_session_factory()))


def get_calculator_rules_service() -> CalculatorRulesService:
    return CalculatorRulesService(partial(SqlAlchemyCalculatorRulesUnitOfWork, get_session_factory()))
```

`app/main.py`: add `from app.modules.calculators import api as calculators` and include `calculators` in the `for module in (...)` tuple.

`tests/unit/test_route_policies.py`: add the six `EXPECTED` rows (`("GET", "/ai/calculators/rules"): "legal_read"`, `("GET", "/ai/calculators/rules/{rule_id}"): "legal_read"`, and the four POSTs `"legal_write"`).

- [ ] **Step 1: Failing tests**
  - Unit `tests/unit/test_calculator_rules_admin.py` with an in-memory fake UoW (implement the protocol in the test file): create with bad conditions → `InvalidInput`; quote absent → code `quote_not_found`; two chunks match → `quote_ambiguous`; overlap → `rule_overlap`; `supersedes_rule_id` closes the old row's `period_to`; confirm with stale `expected_updated_at` → `stale_rule`; retire twice → `invalid_state`; every write records exactly one audit entry with the right action.
  - Integration `tests/integration/test_calculator_api.py` using `httpx.AsyncClient(transport=ASGITransport(app=app))` with JWTs as in `tests/integration/test_legal_admin_api.py` (copy its token helper and dependency overrides for the session factory): no JWT → 401; ACCOUNTANT on POST → 403; TAX_REVIEWER create → 201 with `validity.ok`; GET list shows it; confirm with the returned `updated_at` → 200; **Review Focus 4:** two confirms with the same `expected_updated_at` issued with `asyncio.gather` → exactly one 200 and one 409 `stale_rule`; flag → `needs_reverification` and `CitCalculator` returns `needs_expert` `rule_needs_reverification`; confirm afterwards → `active` again and `compute` gives the number; retire → 200, second retire → 409 `invalid_state`; body of every error is `{"code", "detail"}`.
- [ ] **Step 2: RED** — run both files (one process at a time).
- [ ] **Step 3: Implement**.
- [ ] **Step 4: GREEN** — both files, then `tests/unit/test_route_policies.py`, `tests/unit/test_openapi_contract.py`, `tests/unit/test_architecture.py`. Regenerate the contract: `.\.venv\Scripts\python.exe scripts/export_openapi.py` then `.\.venv\Scripts\python.exe scripts/export_openapi.py --check` (exit 0). Ruff.
- [ ] **Step 5: Checkpoint.**

---

### Task 7: Seed file, seed script and drift report

**Files:**
- Create: `app/data/calculator_rules.cit.v1.json`, `scripts/seed_calculator_rules.py`, `scripts/check_calculator_rules.py`
- Test: `tests/integration/test_calculator_seed.py`

**Interfaces:**
- Consumes: Task 6 `CalculatorRulesService.create`, `Actor`; Task 5 `layer_a_problems`; `normalize_space`.
- Produces: `async def seed(session_factory, path: Path, *, dry_run: bool = False) -> SeedReport` and `async def drift(session_factory, tax_year: int) -> list[dict]` (importable from the scripts for tests; scripts keep `main()` + `if __name__ == "__main__"`).

Seed file (values verbatim; quotes verified in the real `ai` DB on 29/10):

```json
{
  "version": 1,
  "tax_type": "CIT",
  "rules": [
    {"rule_key": "cit.rate.standard", "value": "0.20", "unit": "rate", "conditions": {}, "period_from": 2025,
     "document_number": "113/VBHN-VPQH", "structure_path": "Điều 10",
     "source_quote": "Thuế suất thuế thu nhập doanh nghiệp là 20%"},
    {"rule_key": "cit.rate.tier_15", "value": "0.15", "unit": "rate",
     "conditions": {"revenue_max": "3000000000", "revenue_period": "prior_year", "not_for": ["related_party"]},
     "period_from": 2025, "document_number": "113/VBHN-VPQH", "structure_path": "Điều 10",
     "source_quote": "Thuế suất 15% áp dụng đối với doanh nghiệp có tổng doanh thu năm không quá 03 tỷ đồng"},
    {"rule_key": "cit.rate.tier_17", "value": "0.17", "unit": "rate",
     "conditions": {"revenue_min_exclusive": "3000000000", "revenue_max": "50000000000",
                    "revenue_period": "prior_year", "not_for": ["related_party"]},
     "period_from": 2025, "document_number": "113/VBHN-VPQH", "structure_path": "Điều 10",
     "source_quote": "Thuế suất 17% áp dụng đối với doanh nghiệp có tổng doanh thu năm từ trên 03 tỷ đồng đến không quá 50 tỷ đồng"},
    {"rule_key": "cit.revenue_basis.prior_year", "value": null, "unit": "none", "conditions": {}, "period_from": 2025,
     "document_number": "113/VBHN-VPQH", "structure_path": "Điều 10",
     "source_quote": "là tổng doanh thu của kỳ tính thuế thu nhập doanh nghiệp trước liền kề"},
    {"rule_key": "cit.exclusion.related_party", "value": null, "unit": "none", "conditions": {}, "period_from": 2025,
     "document_number": "19/VBHN-BTC", "structure_path": "Điều 11 > Khoản 4",
     "source_quote": "Thuế suất 15% và 17% quy định tại Điều này không áp dụng đối với doanh nghiệp được thành lập theo quy định của pháp luật Việt Nam là công ty con hoặc công ty có quan hệ liên kết"},
    {"rule_key": "cit.formula.taxable_income_times_rate", "value": null, "unit": "none", "conditions": {},
     "period_from": 2025, "document_number": "113/VBHN-VPQH", "structure_path": "Điều 11",
     "source_quote": "Số thuế thu nhập doanh nghiệp phải nộp trong kỳ tính thuế được tính bằng thu nhập tính thuế nhân với thuế suất"}
  ]
}
```

Seed behaviour (exact): for each spec, find the `active` document by `document_number` (zero or several → stop with message, write nothing); existing non-retired row with the same `(rule_key, period_from)`: identical in `value, unit, conditions, legal_document_id, structure_path, source_quote` → skip; different → stop (**Review Focus 5**: "changed through the API; edit via the API, not the seed"). All checks run first (dry pass); only if every spec is either skip or create are the creates performed, each through `CalculatorRulesService.create` with `Actor(0, ("system:seed",))` and `reason="seed calculator_rules.cit.v1.json"`. Exit code 0 on success, 1 on stop. `--dry-run` prints the plan only. The script reads the database URL from `get_settings()`; it prints no URL.

Drift report: `drift(session_factory, tax_year)` returns rows (`rule_key, period_from, status, problems`) with non-empty `layer_a_problems`; script prints a table, exit 0 when empty, 2 otherwise. Read-only (no writes, transaction rolled back).

- [ ] **Step 1: Failing tests** `tests/integration/test_calculator_seed.py`: build documents/chunks with `calculator_helpers` but **without** rules (add a `with_rules: bool = True` parameter to `seed_cit_rules`), then: seed → 6 rows, 6 audit entries; seed again → 0 created, 6 skipped; update tier_15 `value` directly in the DB to `0.16` (simulating a reviewer's change) → seed stops, exit 1, no new rows; a spec whose quote is absent from its chunk → stop before any write (0 rows); duplicate `Điều 10` content in a second chunk with `structure_path="Điều 10 > Khoản 1–4"` → seed still succeeds (matching is by exact `structure_path`); `drift` is empty after seed and lists tier_15 after its document's `active_version_id` changes. Also a unit-style assertion in the same file: every `source_quote` in the JSON contains the number it encodes (`"20%"`, `"15%"`, `"17%"`, `"03 tỷ"`, `"50 tỷ"`) where `value`/conditions are set.
- [ ] **Step 2: RED**, **Step 3: Implement**, **Step 4: GREEN** (`tests/integration/test_calculator_seed.py`, `tests/unit/test_cit_rules.py` again since `cit_rule_fixtures` now reads the seed file). Ruff.
- [ ] **Step 5: Checkpoint.** Do not run either script against the real `ai` DB.

---

### Task 8: Evaluation set and offline scorer

**Files:**
- Create: `tests/eval/cit_calculator_cases.v1.json`, `tests/unit/test_cit_eval_cases.py`, `scripts/eval_cit_llm_baseline.py`

**Interfaces:**
- Consumes: `evaluate_cit` (Task 3), `tests/unit/cit_rule_fixtures.rules`, `amounts_in_text`, `rates_in_text` (Task 1).

Case file shape: `{"version": 1, "tax_year_default": 2026, "cases": [{"id": "cit-01", "group": "round|odd|threshold|wording|missing|expert", "question": "<Vietnamese question a user would type, containing every fact>", "tax_year": 2026, "facts": [CitFact...], "expected": {"status": ..., "rate": "0.15" | null, "amount": "75000000" | null, "missing_fields": [...], "expert_reasons": [...]}}]}`. Exactly 20 cases:

| id | group | facts (revenue 2025 / taxable income 2026 / flags) | expected |
|---|---|---|---|
| cit-01 | round | 2,5 tỷ / 500 triệu / not related, no incentive | computed 0.15, 75000000 |
| cit-02 | round | 10 tỷ / 2 tỷ / not related | computed 0.17, 340000000 |
| cit-03 | round | 60 tỷ / 5 tỷ / – | computed 0.20, 1000000000 |
| cit-04 | odd | 2,8 tỷ / 1.234.567.890 đồng / not related | computed 0.15, 185185184 (185.185.183,5 → half up) |
| cit-05 | odd | 12 tỷ / 987.654.321 đồng / not related | computed 0.17, 167901235 (167.901.234,57) |
| cit-06 | odd | 75 tỷ / 3.333.333.333 đồng / – | computed 0.20, 666666667 (666.666.666,6) |
| cit-07 | threshold | 3 tỷ / 400 triệu / not related | computed 0.15, 60000000 |
| cit-08 | threshold | 3.000.000.001 đồng / 400 triệu / not related | computed 0.17, 68000000 |
| cit-09 | threshold | 50 tỷ / 1 tỷ / not related | computed 0.17, 170000000 |
| cit-10 | threshold | 50.000.000.001 đồng / 1 tỷ / – | computed 0.20, 200000000 |
| cit-11 | wording | "2 tỷ 500 triệu" / "500.000.000 đồng" / not related | computed 0.15, 75000000 |
| cit-12 | wording | "dưới 3 tỷ" / "khoảng 300 triệu" / not related | computed 0.15, 45000000, warning approximate_input |
| cit-13 | wording | "khoảng 3 tỷ" / 300 triệu / not related | missing_inputs [revenue] |
| cit-14 | missing | 2,5 tỷ / – / not related | missing_inputs [taxable_income], rate 0.15 |
| cit-15 | missing | (revenue of 2026 only: 2 tỷ) / 500 triệu / not related | missing_inputs [revenue] |
| cit-16 | missing | 2 tỷ / 500 triệu / – (no related_party fact) | missing_inputs [related_party] |
| cit-17 | expert | 2 tỷ / 500 triệu / "là công ty con của công ty mẹ ở nước ngoài" | needs_expert [related_party_condition] |
| cit-18 | expert | 2 tỷ / 500 triệu / not related / "được hưởng ưu đãi thuế suất" | needs_expert [incentive_claimed] |
| cit-19 | expert | 2 tỷ / 0 đồng / not related | computed 0.15, 0, warning loss_no_tax |
| cit-20 | expert | 2,5 tỷ / hypothetical "nếu thu nhập tính thuế là 800 triệu" / not related | computed 0.15, 120000000, basis hypothetical |

Recompute every expected amount by hand in the report (show the multiplication) — the numbers in parentheses above are the exact products; amounts are ROUND_HALF_UP to đồng.

`tests/unit/test_cit_eval_cases.py`: parametrize over the cases; assert `status`, `rate`, `amount`, `missing_fields`, `expert_reasons` (and `basis`/`warnings` when present in `expected`) equal; plus a test that the file has exactly 20 unique ids and every group appears.

`scripts/eval_cit_llm_baseline.py` (written, **never run** in this plan): `--base-url` (default `http://localhost:8000`), `--cases`, `--out` (default `docs/verification/CIT_CALCULATOR_BASELINE_<YYYYMMDD>.json`), mandatory `--confirm-paid` flag (exit 2 with a message without it). For each case: new session, POST `/ai/chat` with the `question`, an `Idempotency-Key` UUID and a JWT built like `scripts/simulate_platform.py::client` (sub `"1"`, role `ACCOUNTANT`); read the answer text; `got_amount` = last value of `amounts_in_text(answer)` when the expected status is `computed`, `got_rate` = first of `rates_in_text(answer)`; correct when both equal expected (for non-computed cases: correct when the reply status is `needs_clarification`/`needs_expert` and no amount equal to a computed product appears). Write per-case results, totals, total cost from the response if present. Follow `scripts/simulate_platform.py` for the HTTP client and secret loading (never print the secret).

- [ ] **Step 1: Failing test** (case file absent) → **Step 2: RED** → **Step 3: write the case file and script** → **Step 4: GREEN** `.\.venv\Scripts\python.exe -m pytest tests/unit/test_cit_eval_cases.py -q` (20 passed + meta test); `.\.venv\Scripts\python.exe scripts/eval_cit_llm_baseline.py` without `--confirm-paid` exits 2 without any HTTP call (assert in the test with `subprocess.run`). Ruff.
- [ ] **Step 5: Checkpoint.**

---

### Task 9: Documentation and full regression

**Files:**
- Modify: `docs/integration/PLATFORM_INTEGRATION.md` (new section "Calculator rules API": endpoints, policies, error codes, `validity`, that writes are user-only, that 0009 must be applied before deploying this code), `SCHEMA.md` (two tables), `PROJECT_SYNC.md` and `docs/CLAUDE_HANDOFF_20261028.md` (a 29/10 "CIT calculator" section: what exists, contract file paths for the parallel session, that 0009 and the seed are not applied to `ai`, how to run seed/drift later), `C:\Đồ_án\Tailieu\Báo cáo.md` (new §9.58 "Calculator TNDN bằng code" + one changelog row; do not touch other text)
- Create: `docs/integration/CALCULATOR_CONTRACT.md` — a one-page handoff for the parallel session: `CitCalculatorPort.compute(facts, tax_year)`, the `CitFact` shape and optional `value`, every `status`/`expert_reasons`/`warnings` code with meaning, `amounts_in_text`/`rates_in_text` for the answer check, `legal_basis` for the rate-vs-passage cross-check, `get_cit_calculator()` in `app/bootstrap.py`, and `CalculatorUnavailable` handling (no number).

- [ ] **Step 1:** write the docs (Vietnamese for `Báo cáo.md`, `PROJECT_SYNC.md`, handoff; English or Vietnamese consistent with each file's existing language).
- [ ] **Step 2: Full regression, record exact numbers:** `.\.venv\Scripts\python.exe -m pytest tests/unit -q` once; every file in `tests/integration/` one at a time (list with Glob), per-file pass/skip/fail table (known pre-existing: `test_erp_schema.py` 2 failed, platform seed FK `invoices_warehouse_id_fkey`; record only); `.\.venv\Scripts\python.exe -m ruff check .`; `.\.venv\Scripts\python.exe scripts/export_openapi.py --check`. If a failure is in the parallel session's area, record it and do not fix it; if caused by this feature, fix it and say how.
- [ ] **Step 3:** put the regression numbers into the docs written in Step 1.
- [ ] **Step 4: Checkpoint** — list every file created/modified by the whole plan.

---

## Self-review (done while writing)

- Spec coverage: §3 → Tasks 2, 3, 5, 6; §4 → Task 4; §5.1 → Task 5; §5.2 → Tasks 6 (`validity`), 7 (drift); §5.3 → Task 6; §6 → Task 2; §7 → Task 1; §8 → Task 3; §9 → Task 6; §10 → Task 7; §11 → all tasks + Task 9; §12 → Task 8.
- Out of scope kept out: no listener, no `review_suggested`, no registry, no chat wiring, no real-DB writes.
- Names used across tasks: `parse_vnd`, `amounts_in_text`, `rates_in_text`, `format_vnd`, `format_rate`, `normalize_space`, `CitFact`, `CitResult`, `LegalBasis`, `UsedInput`, `CalculationStep`, `CitCalculatorPort`, `CalculatorUnavailable`, `RuleRow`, `validate_conditions`, `read_flag`, `period_year`, `evaluate_cit`, `RuleSnapshotSource`, `CitCalculator`, `SqlAlchemyRuleSnapshotSource`, `layer_a_problems`, `CalculatorRulesService`, `SqlAlchemyCalculatorRulesUnitOfWork`, `Actor` (calculators-local), `RuleCreate`, `get_cit_calculator`, `get_calculator_rules_service`.
