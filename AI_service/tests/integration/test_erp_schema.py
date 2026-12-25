"""ERP additive migration and the read-only AI input contract."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.tools.erp_data import ERPDataTool
from tests.integration.conftest import TEST_DATABASE_URL

pytestmark = pytest.mark.integration


@pytest.fixture
async def erp_engine():
    url = make_url(TEST_DATABASE_URL)
    database = "erp_ai_inputs_test_" + uuid4().hex
    try:
        admin = await asyncpg.connect(
            host=url.host, port=url.port, user=url.username, password=url.password, database="postgres", timeout=3
        )
    except (OSError, asyncpg.PostgresError, TimeoutError) as error:
        pytest.skip(f"ERP integration database unavailable: {error}")
    await admin.execute(f'CREATE DATABASE "{database}"')
    engine = create_async_engine(url.set(database=database))
    try:
        connection = await asyncpg.connect(
            host=url.host, port=url.port, user=url.username, password=url.password, database=database
        )
        try:
            directory = Path(__file__).parents[3] / "db"
            await connection.execute((directory / "init.sql").read_text(encoding="utf-8"))
            # init.sql now creates the schema only (its sample rows moved to seed.sql): the fixture adds the
            # company, user and default warehouse the invoices need, so this data gets ids 1.
            await connection.execute("""
                INSERT INTO company_info(name,tax_code) VALUES ('Test','0100000000');
                INSERT INTO users(full_name,username,password,email) VALUES ('Test','tester','x','t@example.test');
                INSERT INTO warehouses(name,address,is_default) VALUES ('Kho test','HN',true);
                INSERT INTO tax_categories(name,rate,effective_from) VALUES ('Legacy zero',0,'2020-01-01');
                INSERT INTO categories(name) VALUES ('Tools');
                INSERT INTO products(name,category_id,unit,tax_category_id)
                    SELECT 'Widget', c.id, 'unit', t.id FROM categories c, tax_categories t
                    WHERE c.name = 'Tools' AND t.name = 'Legacy zero';
                INSERT INTO product_variants(product_id,sku,variant_name)
                    SELECT id,'W-1','Widget small' FROM products WHERE name = 'Widget';
            """)
            migration = (directory / "migrations/002_ai_inputs.sql").read_text(encoding="utf-8")
            await connection.execute(migration)
            await connection.execute(migration)
            await connection.execute((directory / "migrations/005_ai_tax_inputs.sql").read_text(encoding="utf-8"))
        finally:
            await connection.close()
        yield engine
    finally:
        await engine.dispose()
        # Only the random database created by this fixture is removed.
        assert database.startswith("erp_ai_inputs_test_") and len(database) == len("erp_ai_inputs_test_") + 32
        await admin.execute(f'DROP DATABASE "{database}"')
        await admin.close()


WIDGET = 1  # product, variant and tax category created first by the fixture (init.sql seeds no rows)


async def test_erp_migration_preserves_unknown_tax_treatment_and_normalizes_categories(erp_engine):
    tool = ERPDataTool(erp_engine)
    products = await tool.products({"product_ids": [WIDGET]})
    assert len(products) == 1 and products[0]["category"] == "Tools"
    assert products[0]["tax_code"] == "LEGACY_1" and products[0]["treatment"] == "UNCLASSIFIED"
    assert await tool.company_context() == {}
    async with erp_engine.begin() as connection:
        await connection.execute(
            text("UPDATE company_info SET business_type='COMPANY', vat_method='DEDUCTION', main_industry='Retail'")
        )
    assert await tool.company_context() == {"business_type": "COMPANY", "tax_method": "DEDUCTION", "industry": "Retail"}
    with pytest.raises(ValueError):
        await tool.products({"product_ids": ["1); DROP TABLE products;"]})
    assert await tool.products({"product_ids": []}) == []


async def test_erp_reader_aggregates_completed_sales_returns_and_signed_stock(erp_engine):
    async with erp_engine.begin() as connection:
        await connection.execute(
            text("""
            INSERT INTO invoices(code,warehouse_id,type,status,created_by) VALUES
            ('T-SALE',1,'SALE','COMPLETED',1), ('T-RET',1,'RETURN','COMPLETED',1), ('T-DRAFT',1,'SALE','DRAFT',1)
        """)
        )
        await connection.execute(
            text("""
            INSERT INTO invoice_items(invoice_id,variant_id,quantity,unit_price,tax_category_id,tax_amount,line_total)
            SELECT i.id, :w, q, 1, :t, 0, q FROM invoices i
            JOIN (VALUES ('T-SALE',10),('T-RET',2),('T-DRAFT',99)) AS x(code,q) ON x.code = i.code
        """),
            {"w": WIDGET, "t": WIDGET},
        )
        await connection.execute(
            text("""
            INSERT INTO stock_movements(variant_id,warehouse_id,type,quantity,created_by)
            VALUES (:w,1,'IN',20,1),(:w,1,'OUT',-8,1)
        """),
            {"w": WIDGET},
        )
    tool = ERPDataTool(erp_engine)
    assert await tool.variant_sales_series(WIDGET, 3) == [0, 0, 8]
    assert await tool.stock(WIDGET) == {str(WIDGET): 12}
    assert (await tool.sales_series(WIDGET))[-1] == 8
    with pytest.raises(DBAPIError):
        await tool._rows("UPDATE products SET name='Unexpected write'")


async def test_annual_revenue_counts_completed_sales_less_returns_without_vat(erp_engine):
    # spec 2026-11-15 §3: subtotal - discount (no VAT); returns subtract; drafts, cancelled and other years ignored.
    # created_at is UTC, as Java stores it: the year 2025 runs from 17:00 of 31/12/2024 (spec 2026-12-07 §4).
    async with erp_engine.begin() as connection:
        # its own user and warehouse: init.sql no longer seeds any
        await connection.execute(text("""
            WITH u AS (INSERT INTO users(full_name,username,password,email)
                       VALUES ('Revenue test','revenue-test','x','revenue-test@example.invalid') RETURNING id),
                 w AS (INSERT INTO warehouses(name) VALUES ('Revenue test') RETURNING id)
            INSERT INTO invoices(code,warehouse_id,type,status,subtotal,discount_amount,tax_amount,total_amount,
                                 created_by,created_at)
            SELECT x.code, w.id, x.type, x.status, x.subtotal, x.discount, x.tax, x.total, u.id, x.at::timestamp
            FROM u, w, (VALUES
                ('R-JAN','SALE','COMPLETED',1000000,100000,72000,972000,'2025-01-03 08:00'),
                ('R-DEC','SALE','COMPLETED',3000000,0,240000,3240000,'2025-12-31 16:59'),
                ('R-RET','RETURN','COMPLETED',500000,0,40000,540000,'2025-06-01 10:00'),
                ('R-DRAFT','SALE','DRAFT',9000000,0,0,9000000,'2025-05-01 10:00'),
                ('R-CANCEL','SALE','CANCELLED',9000000,0,0,9000000,'2025-05-01 10:00'),
                ('R-NEXT','SALE','COMPLETED',7000000,0,0,7000000,'2025-12-31 17:00'),
                ('R-EARLY','SALE','COMPLETED',200000,0,0,200000,'2024-12-31 23:00'),
                ('R-PREV','SALE','COMPLETED',7000000,0,0,7000000,'2024-12-31 16:59')
            ) AS x(code,type,status,subtotal,discount,tax,total,at)
        """))
    tool = ERPDataTool(erp_engine)
    row = await tool.annual_revenue(2025)
    assert row["amount"] == 3_600_000 and row["sale_count"] == 3 and row["return_count"] == 1
    assert (row["first_at"], row["last_at"]) == (datetime(2025, 1, 1, 6), datetime(2025, 12, 31, 23, 59))
    quarter = await tool.revenue_between(2025, 4, 6)  # only the return of 01/06
    assert quarter["amount"] == -500_000 and quarter["sale_count"] == 0 and quarter["return_count"] == 1
    december = await tool.revenue_between(2025, 12, 12)
    assert december["amount"] == 3_000_000 and december["sale_count"] == 1
    empty = await tool.annual_revenue(2023)
    assert empty["amount"] == 0 and empty["sale_count"] == 0 and empty["first_at"] is None


async def test_a_sale_after_midnight_in_viet_nam_belongs_to_the_next_month(erp_engine):
    # created_at is stored in UTC: 17:30 of 31/10 is 00:30 of 01/11 there (spec 2026-12-07 §4)
    async with erp_engine.begin() as connection:
        await connection.execute(text("""
            INSERT INTO invoices(code,warehouse_id,type,status,subtotal,total_amount,created_by,created_at) VALUES
                ('D-0',1,'SALE','COMPLETED',700000,700000,1,'2026-10-31 16:59'),
                ('D-1',1,'SALE','COMPLETED',900000,900000,1,'2026-10-31 17:30'),
                ('D-2',1,'SALE','COMPLETED',500000,500000,1,'2026-11-30 16:59'),
                ('D-3',1,'SALE','COMPLETED',300000,300000,1,'2026-11-30 17:00')
        """))
    november = await ERPDataTool(erp_engine).period_figures(2026, 11, 11)
    assert list(november["months"]) == ["2026-11"]
    assert november["months"]["2026-11"]["sale_count"] == 2


async def test_period_cost_is_exact_only_when_every_line_of_the_period_stores_it(erp_engine):
    # db/seed.sql leaves invoice_items.unit_cost empty: such a line is at today's cost price, and the answer must say so
    tool = ERPDataTool(erp_engine)

    async def execute(*statements):
        async with erp_engine.begin() as connection:
            for statement in statements:
                await connection.execute(text(statement))

    async def november():
        figures = await tool.period_figures(2026, 11, 11)
        assert "cost_today" not in figures["months"]["2026-11"]
        return figures["cogs_basis"], Decimal(figures["months"]["2026-11"]["cogs"])

    await execute("UPDATE product_variants SET cost_price = 100",
                  """INSERT INTO invoices(code,warehouse_id,type,status,created_by,created_at) VALUES
                         ('C-1',1,'SALE','COMPLETED',1,'2026-11-10 03:00'),
                         ('C-2',1,'SALE','COMPLETED',1,'2026-10-10 03:00'),
                         ('C-3',1,'SALE','DRAFT',1,'2026-11-10 03:00')""",
                  """INSERT INTO invoice_items(invoice_id,variant_id,quantity,unit_price,tax_category_id,line_total)
                     VALUES
                         (1,1,2,1000,1,2000), (1,1,1,1000,1,1000), (2,1,1,1000,1,1000), (3,1,1,1000,1,1000)""",
                  "ALTER TABLE invoice_items DROP COLUMN IF EXISTS unit_cost")
    assert await november() == ("current_cost", 300)  # an ERP without the column
    await execute("ALTER TABLE invoice_items ADD COLUMN unit_cost DECIMAL(15,2)")
    assert await november() == ("current_cost", 300)  # the column is there, nothing is in it
    await execute("UPDATE invoice_items SET unit_cost = 60 WHERE id = 1")
    assert await november() == ("current_cost", 220)  # one of the two lines
    await execute("UPDATE invoice_items SET unit_cost = 60 WHERE id = 2")
    assert await november() == ("sale_snapshot", 180)  # October's line and the draft's do not count
