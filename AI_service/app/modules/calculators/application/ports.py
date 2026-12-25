from dataclasses import dataclass
from typing import Protocol

from app.modules.calculators.domain.rules import RuleRow


class RuleSnapshotSource(Protocol):
    async def snapshot(self, tax_type: str, tax_year: int) -> list[RuleRow]:
        """Rows not retired that cover tax_year, each with its layer-a problems for that year."""


@dataclass(frozen=True)
class Actor:
    """The reviewer behind a write (local to calculators: modules do not import each other)."""

    user_id: int
    roles: tuple[str, ...]


class CalculatorRulesUnitOfWork(Protocol):
    """One transaction of reviewer work on calculator rules (calculator spec 9).

    Rows cross this boundary as JSON-safe dicts of the table columns (Decimal as str, datetime as ISO);
    views add `document_number` and `validity` (layer-a problems for `year`), details add `chunk_content`
    and `audit`.
    """

    async def __aenter__(self) -> "CalculatorRulesUnitOfWork": ...

    async def __aexit__(self, exc_type, exc_value, traceback) -> None: ...

    async def commit(self) -> None: ...

    async def lock_key(self, rule_key: str) -> None:
        """Transaction advisory lock on hashtext('calculator_rules:' || rule_key)."""

    async def lock_rule(self, rule_id: str) -> dict | None:
        """Take the rule_key lock of the row, then read the row as committed after the lock."""

    async def document(self, document_id: str) -> dict | None:
        """{"id", "status", "active_version_id", "document_number"}."""

    async def active_chunks(self, version_id: str, structure_path: str) -> list[tuple[str, str]]:
        """(chunk id, content) of the active chunks of that version at exactly that structure_path."""

    async def incoming_relation_ids(self, document_id: str) -> list[str]: ...

    async def rules_for_key(self, rule_key: str) -> list[dict]:
        """Rows of that key that are not retired."""

    async def add_rule(self, fields: dict) -> dict: ...

    async def update_rule(self, rule_id: str, changes: dict) -> dict: ...

    async def add_audit(self, actor: Actor, action: str, rule_id: str, before: dict | None, after: dict | None,
                        reason: str | None) -> None: ...

    async def rule_view(self, rule_id: str, year: int) -> dict | None: ...

    async def rule_detail(self, rule_id: str, year: int) -> dict | None: ...

    async def list_rules(self, status: str | None, period: int | None, year: int) -> list[dict]: ...
