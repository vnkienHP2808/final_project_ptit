from app.modules.calculators.application.ports import RuleSnapshotSource
from app.modules.calculators.domain.cit import evaluate_cit
from app.modules.calculators.domain.income import read_income_parts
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

    def income_parts(self, facts: list[CitFact], year: int, months: tuple[int, int],
                     current_year: int) -> tuple[dict[str, dict], list[str]]:
        return read_income_parts(facts, year, months, current_year)
