from app.modules.calculators.application.ports import RuleSnapshotSource
from app.modules.calculators.domain.cit import evaluate_cit
from app.modules.calculators.domain.income import read_income_parts, read_period_inputs
from app.modules.calculators.domain.period_bases import BASES
from app.modules.calculators.domain.period_common import months_of
from app.modules.calculators.domain.pit import compute_pit
from app.modules.calculators.domain.rules import RATE_PREFIX
from app.modules.calculators.domain.vat import compute_vat
from app.shared.calculation import CalculatorUnavailable, CitFact, CitResult


class CitCalculator:
    """Implements app.shared.calculation.CitCalculatorPort over a rule snapshot (calculator spec 5.1)."""

    def __init__(self, source: RuleSnapshotSource) -> None:
        self.source = source

    async def compute(self, facts: list[CitFact], tax_year: int, current_year: int | None = None) -> CitResult:
        try:
            rows = await self.source.snapshot("CIT", tax_year)
        except ValueError:
            # A ValueError here is a programming or data error (for example a rule row that cannot be decoded),
            # not an unreachable store: let it surface instead of hiding it as "calculator unavailable".
            raise
        except Exception as exc:
            raise CalculatorUnavailable("calculator rules could not be read") from exc
        return evaluate_cit(facts, tax_year, rows, current_year)

    async def rate_tiers(self, tax_year: int) -> list[dict]:
        try:
            rows = await self.source.snapshot("CIT", tax_year)
        except Exception as exc:
            raise CalculatorUnavailable("calculator rules could not be read") from exc
        return [{"rate": str(row.value), "revenue_min_exclusive": row.conditions.get("revenue_min_exclusive"),
                 "revenue_max": row.conditions.get("revenue_max"), "not_for": list(row.conditions.get("not_for", []))}
                for row in rows if row.rule_key.startswith(RATE_PREFIX) and row.covers(tax_year) and not row.problems]

    def income_parts(self, facts: list[CitFact], year: int, months: tuple[int, int],
                     current_year: int) -> tuple[dict[str, dict], list[str]]:
        return read_income_parts(facts, year, months, current_year)


class PeriodTaxCalculator:
    """Implements app.shared.calculation.PeriodTaxCalculatorPort (spec 2026-11-16 §5): pure functions, no store."""

    def vat(self, figures: dict, months: list[str], prior_revenue, span: str, inputs: dict | None = None) -> dict:
        return compute_vat(figures, months, prior_revenue, span, inputs)

    def pit(self, figures: dict, months: list[str], span: str, inputs: dict | None = None) -> dict:
        return compute_pit(figures, months, span, inputs)

    def user_inputs(self, facts: list[CitFact], year: int, spans: list[tuple[int, int]],
                    current_year: int) -> tuple[dict[str, dict], list[str]]:
        return read_period_inputs(facts, year, spans, current_year)

    def bases(self) -> dict:
        return dict(BASES)

    def months(self, year: int, first: int, last: int) -> list[str]:
        return months_of(year, first, last)
