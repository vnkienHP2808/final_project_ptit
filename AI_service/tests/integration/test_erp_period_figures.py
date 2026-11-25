"""period_figures on the full demo ERP seed through ai_reader (spec 2026-11-16 §4). Needs the seeded ERP with
db/migrations/005_ai_tax_inputs.sql; skipped when ERP_READ_DATABASE_URL is not reachable."""

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings
from app.infrastructure.erp.reader import ERPDataTool

pytestmark = pytest.mark.integration


@pytest.fixture
async def figures():
    if not get_settings().erp_read_database_url:
        pytest.skip("ERP_READ_DATABASE_URL not set")
    engine = create_async_engine(get_settings().erp_read_database_url)  # one per test: one event loop each
    try:
        yield await ERPDataTool(engine).period_figures(2026, 7, 9)
    except OSError as error:
        pytest.skip(f"ERP unavailable: {type(error).__name__}")
    finally:
        await engine.dispose()


async def test_the_seeded_third_quarter_has_august_and_september_only(figures):
    assert list(figures["months"]) == ["2026-08", "2026-09"]
    august = figures["months"]["2026-08"]
    assert {"sales_vat", "return_vat", "purchase_vat", "cogs", "payroll"} <= set(august)
    assert Decimal(august["sales_vat"]) > 0 and Decimal(august["cogs"]) > 0
    assert august["payroll"]["final"]["employees"] > 0 and "draft" not in august["payroll"]
    assert figures["vat_method"] == "DEDUCTION"


async def test_figures_match_the_invoices_they_come_from(figures):
    august = figures["months"]["2026-08"]
    # tax and count of completed sales and returns, as read straight from the seed when this test was written
    assert (Decimal(august["sales_vat"]), august["sale_count"]) == (Decimal("20470109.00"), 369)
    assert (Decimal(august["return_vat"]), august["return_count"]) == (Decimal("24890.00"), 7)
