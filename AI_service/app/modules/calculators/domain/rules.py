"""Rule rows as the domain sees them, with the layer-a problems the repository found (spec 5.1)."""

from dataclasses import dataclass
from decimal import Decimal

from app.shared.calculation import LegalBasis

RATE_PREFIX = "cit.rate."  # every key under it is a rate row: unit rate, 0 < value < 1
STANDARD = "cit.rate.standard"
TIER_PREFIX = "cit.rate.tier_"
REVENUE_BASIS = "cit.revenue_basis.prior_year"
RELATED_PARTY_EXCLUSION = "cit.exclusion.related_party"
FORMULA = "cit.formula.taxable_income_times_rate"
REQUIRED_KEYS = (STANDARD, REVENUE_BASIS, RELATED_PARTY_EXCLUSION, FORMULA)
# Optional, never used in a computation: where the law says how a quarter's provisional payment is set (plan
# 2026-11-12-cit-calculator-chat-phase2 step 5b). The calculator computes no quarterly number.
PROVISIONAL_PAYMENT = "cit.payment.quarterly_provisional"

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
