"""Validated `conditions` per tax type (spec 4.3): unknown keys are refused so a typo cannot silently drop a rule."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.modules.calculators.domain.rules import STANDARD, TIER_PREFIX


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
    if is_tier and conditions.not_for != ["related_party"]:  # else a related party would get 15/17%
        raise ValueError(f"{rule_key} needs not_for=['related_party']")
    if rule_key == STANDARD:  # the 20% rate states its own lower bound: exactly {"revenue_min_exclusive": <VND>}
        if conditions.revenue_min_exclusive is None or conditions != CitConditions(
                revenue_min_exclusive=conditions.revenue_min_exclusive):
            raise ValueError(f"{rule_key} needs exactly revenue_min_exclusive")
        return conditions
    if not is_tier and conditions != CitConditions():
        raise ValueError(f"{rule_key} takes no conditions")
    return conditions
