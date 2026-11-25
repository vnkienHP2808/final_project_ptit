"""Contract between the calculator module and its callers (calculator spec 6). Pure types, no I/O."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal, NotRequired, Protocol, TypedDict

CitStatus = Literal["computed", "missing_inputs", "needs_expert", "not_applicable"]
FactBasis = Literal["reported", "hypothetical"]
MISSING_ORDER = ("taxable_income", "revenue", "related_party")
# the user's figures a taxable income is made of (spec 2026-11-15 §10); the optional ones count as 0 when not given
INCOME_PARTS = ("revenue", "cost", "other_income", "exempt_income", "loss_carried")
INCOME_OPTIONAL = ("other_income", "exempt_income", "loss_carried")
# what the "cần bổ sung" block of a period answer asks for (calculators.domain.quotes.PERIOD_INPUTS)
PERIOD_INPUTS = ("vat_input_other", "vat_carried", "pit_other", "employer_insurance")


class CitFact(TypedDict):
    fact_id: str
    field: str            # revenue, taxable_income, related_party, incentive, new_business; others are ignored
    period: str | None    # as written, e.g. "năm 2025"
    assertion: FactBasis
    quote: str            # the user's verbatim words
    superseded: bool
    # chat's conversation_view marks a replaced fact with the id of its replacement; set means superseded too
    superseded_by: NotRequired[str | None]
    value: NotRequired[bool | None]  # flag facts only; when absent the calculator reads the quote
    # A figure read by code, not said by the user (spec 2026-11-15: prior-year revenue from the ERP invoices): the
    # Decimal as a string and its bound ("exact", or "lower_inclusive" when the invoices do not cover the whole year).
    amount: NotRequired[str]
    bound: NotRequired[str]
    source: NotRequired[str]  # "erp_invoices", or "derived" (a taxable income code made from its parts)
    approximate: NotRequired[bool]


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
    # missing_inputs only: the revenue tier's rate, which applies once the missing related_party is ruled out
    conditional_rate: Decimal | None = None
    # any status: the passage on quarterly provisional payment valid for the tax year, when a usable rule row
    # names one. It is no step of the computation: callers show it for a question about a quarter or a month.
    provisional_basis: LegalBasis | None = None


class CalculatorUnavailable(Exception):
    """The rule store could not be read; callers must not produce a number."""


class PeriodTaxCalculatorPort(Protocol):
    """VAT and PIT of a period from monthly ERP figures (spec 2026-11-16-period-tax-calculation §5), pure code."""

    def vat(self, figures: dict, months: list[str], prior_revenue: Decimal | None, span: str,
            inputs: dict | None = None) -> dict: ...

    def pit(self, figures: dict, months: list[str], span: str, inputs: dict | None = None) -> dict: ...

    def user_inputs(self, facts: list[CitFact], year: int, spans: list[tuple[int, int]],
                    current_year: int) -> tuple[dict[str, dict], list[str]]:
        """The figures the user added for a period answer (PERIOD_INPUTS), read by the calculator's allow-list:
        ({field: {"fact_id", "value", "approximate", "hypothetical", "months"}}, fields not understood)."""

    def bases(self) -> dict[str, LegalBasis]:
        """The passages the steps rest on, by key (document, path and the quote a statement cites)."""

    def months(self, year: int, first: int, last: int) -> list[str]:
        """The "YYYY-MM" keys of the months."""


class CitCalculatorPort(Protocol):
    async def compute(self, facts: list[CitFact], tax_year: int, current_year: int | None = None) -> CitResult:
        """current_year: the year the user spoke in; given, relative years and "per year" figures are read."""

    async def rate_tiers(self, tax_year: int) -> list[dict]:
        """The usable rate rows of the year: {"rate", "revenue_min_exclusive", "revenue_max", "not_for"} as strings
        (spec 2026-11-16 §5: a provisional amount per rate when the prior-year revenue is unknown)."""

    def income_parts(self, facts: list[CitFact], year: int, months: tuple[int, int],
                     current_year: int) -> tuple[dict[str, dict], list[str]]:
        """The parts of a taxable income the user gave for those months of the year, read by the calculator's
        allow-list: ({field: {"fact_id", "value", "approximate", "hypothetical"}}, fields not understood)."""
