"""What the Luồng 2 scan needs from outside (spec 2026-11-19-tax-alert-scan §3.6); adapters are wired in bootstrap."""

from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol


class AlertNotFound(LookupError):
    pass


class AlertNotOpen(RuntimeError):
    def __init__(self, status: str) -> None:
        super().__init__(status)
        self.status = status


class ProductSource(Protocol):
    """ERP read-only (ERPDataTool): products of a scope, tax categories, recently sold products."""

    async def products(self, scope: dict[str, object]) -> list[dict]: ...

    async def tax_categories(self) -> list[dict]: ...

    async def sold_product_ids(self, days: int = 30) -> set[int]: ...


class RuleSources(Protocol):
    """The passages that decide a VAT rate, in force on a date, as context entries: label (C#), document_number,
    structure_path, document_title, quotes (the sentences cited as [Q#])."""

    async def vat_rate_sources(self, on_date: date) -> list[dict]: ...


class AlertStore(Protocol):
    async def latest_feedback(self, product_ids: list[int]) -> dict[int, Any]: ...

    async def category_mappings(self, on_date: date) -> list[dict]: ...

    async def save_scan(self, job_id: str | None, decided_ids: list[int], findings: list[dict]) -> dict: ...

    async def get_alert(self, alert_id: str) -> dict: ...

    async def resolve(self, alert_id: str, action: str, chosen_tax_category_id: int | None, reason: str | None,
                      user_id: int | None, suggested_tax_category_id: int | None) -> dict: ...


@dataclass
class ScanDeps:
    products: ProductSource
    sources: RuleSources
    store: AlertStore
    gateway: Any  # LLMGateway: structured_completion
    settings: Any
