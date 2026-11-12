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
    # chat's conversation_view marks a replaced fact with the id of its replacement; set means superseded too
    superseded_by: NotRequired[str | None]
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
    # missing_inputs only: the revenue tier's rate, which applies once the missing related_party is ruled out
    conditional_rate: Decimal | None = None
    # any status: the passage on quarterly provisional payment valid for the tax year, when a usable rule row
    # names one. It is no step of the computation: callers show it for a question about a quarter or a month.
    provisional_basis: LegalBasis | None = None


class CalculatorUnavailable(Exception):
    """The rule store could not be read; callers must not produce a number."""


class CitCalculatorPort(Protocol):
    async def compute(self, facts: list[CitFact], tax_year: int, current_year: int | None = None) -> CitResult:
        """current_year: the year the user spoke in; given, relative years and "per year" figures are read."""
