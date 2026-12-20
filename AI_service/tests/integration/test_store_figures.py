"""StoreFiguresReader on the real ERP schema (spec 2026-12-08-store-figures-design §3): what counts as a sale, which day
it belongs to in Viet Nam, and every split and filter that catalogue declares."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.infrastructure.erp import figures
from app.infrastructure.erp.figures import StoreFiguresReader
from app.modules.tax_qa.domain.business_catalog import MEASURES
from app.tools.erp_data import ERPDataTool
from tests.integration.test_erp_schema import erp_engine  # noqa: F401 - the fixture of the ERP schema

pytestmark = pytest.mark.integration

NOVEMBER = date(2026, 11, 1), date(2026, 11, 30)
# The fixture made warehouse 1 and variant 1 (Widget, group Tools). Times are stored in UTC: 17:00 is midnight there.
DATA = """
INSERT INTO warehouses(name) VALUES ('Kho hai');
INSERT INTO categories(name) VALUES ('Drinks');
INSERT INTO products(name,category_id,unit,tax_category_id,is_deleted) VALUES
    ('Cola',2,'can',1,false), ('Old tea',2,'box',1,true), ('No group',NULL,'unit',1,false);
INSERT INTO product_variants(product_id,sku,variant_name,cost_price,minimum_stock,is_deleted) VALUES
    (2,'C-1','Can',10,5,false), (2,'C-2','Crate',200,2,false), (3,'T-1','Box',50,9,true), (4,'N-1','One',7,0,false);
UPDATE product_variants SET cost_price = 100 WHERE id = 1;
INSERT INTO invoices(code,warehouse_id,type,status,payment_method,created_by,created_at,total_amount) VALUES
    ('A',1,'SALE','COMPLETED','CASH',1,'2026-10-31 16:59',0),      -- 1: 23:59 of 31/10
    ('B',1,'SALE','COMPLETED','CASH',1,'2026-10-31 17:30',0),      -- 2: 00:30 of 01/11
    ('C',2,'SALE','COMPLETED','TRANSFER',1,'2026-11-10 03:00',0),  -- 3: 10:00 of 10/11, a Tuesday
    ('D',1,'RETURN','COMPLETED','CASH',1,'2026-11-11 03:00',0),    -- 4
    ('E',1,'SALE','DRAFT','CASH',1,'2026-11-11 03:00',0),          -- 5: never counted
    ('F',1,'SALE','CANCELLED','CASH',1,'2026-11-11 03:00',0),      -- 6: never counted
    -- 7: 00:00 of 01/12
    ('G',1,'SALE','COMPLETED','CASH',1,'2026-11-30 17:00',0);
INSERT INTO invoice_items(invoice_id,variant_id,quantity,unit_price,discount_amount,tax_category_id,tax_amount,
                          line_total)
VALUES (1,1,1,1000,0,1,0,1000), (2,1,2,1000,200,1,180,1980), (2,2,10,20,0,1,20,220), (3,2,5,20,0,1,10,110),
       (3,3,1,500,0,1,50,550), (3,4,1,80,0,1,0,80), (4,1,1,1000,100,1,90,990), (5,1,9,1000,0,1,0,9000),
       (6,1,9,1000,0,1,0,9000), (7,1,1,1000,0,1,0,1000);
INSERT INTO stock_movements(variant_id,warehouse_id,type,quantity,created_by) VALUES
    (1,1,'IN',10,1), (1,1,'OUT',-4,1), (1,2,'IN',1,1), (2,1,'IN',5,1), (3,2,'IN',3,1), (4,1,'IN',50,1);
INSERT INTO suppliers(code,name,opening_balance) VALUES ('S1','An Phat',500), ('S2','Minh Long',0), ('S3','Paid',0);
INSERT INTO purchase_orders(supplier_id,warehouse_id,code,date,due_date,paid_amount,payment_status,status,subtotal,
                            tax_amount,total_amount,created_by) VALUES
    (1,1,'P1','2026-11-01','2026-12-07',100,'PARTIAL','COMPLETED',1000,100,1100,1),
    (1,2,'P2','2026-11-30','2026-12-08',0,'UNPAID','COMPLETED',2000,200,2200,1),
    (2,1,'P3','2026-11-20',NULL,0,'UNPAID','COMPLETED',300,0,300,1),
    (3,1,'P4','2026-10-31',NULL,700,'PAID','COMPLETED',700,0,700,1),
    (2,1,'P5','2026-11-21','2026-11-22',0,'UNPAID','DRAFT',9000,0,9000,1),
    (2,1,'P6','2026-11-21','2026-11-22',0,'UNPAID','CANCELLED',9000,0,9000,1);
"""


@pytest.fixture
async def reader(erp_engine):  # noqa: F811
    async with erp_engine.begin() as connection:
        for statement in DATA.split(";\n"):
            if statement.strip():
                await connection.execute(text(statement))
    return StoreFiguresReader(ERPDataTool(erp_engine))


def column(rows, name):
    return {r["key"]: r[name] for r in rows}


async def test_sales_are_completed_invoices_less_returns_on_days_in_viet_nam(reader):
    [total] = await reader.sales(*NOVEMBER)
    # B 1800 + 200, C 100 + 500 + 80, less D 900
    assert total["revenue"] == 1780 and total["total"] == 1980 + 220 + 110 + 550 + 80 - 990
    assert (total["sales"], total["returns"], total["sale_total"], total["return_total"]) == (2, 1, 2940, 990)
    assert total["quantity"] == 2 + 10 + 5 + 1 + 1 - 1
    assert total["cost"] == 200 + 100 + 50 + 200 + 50 - 100 and total["cost_today"]
    assert (await reader.sales(date(2026, 10, 31), date(2026, 10, 31)))[0]["revenue"] == 1000
    assert (await reader.sales(date(2026, 12, 1), date(2026, 12, 1)))[0]["revenue"] == 1000
    assert await reader.sales(date(2026, 9, 1), date(2026, 9, 30)) == []


async def test_the_cost_stored_at_the_time_of_sale_is_used_when_the_erp_has_it(reader, erp_engine):  # noqa: F811
    async with erp_engine.begin() as connection:
        await connection.execute(text("ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS unit_cost DECIMAL(15,2)"))
        await connection.execute(text("UPDATE invoice_items SET unit_cost = 1 WHERE variant_id = 1"))
    [total] = await reader.sales(*NOVEMBER)
    assert total["cost"] == 2 + 100 + 50 + 200 + 50 - 1 and total["cost_today"]  # the other lines have none stored
    async with erp_engine.begin() as connection:
        await connection.execute(text("UPDATE invoice_items SET unit_cost = 1"))
    [total] = await reader.sales(*NOVEMBER)
    assert total["cost"] == 2 + 10 + 5 + 1 + 1 - 1 and not total["cost_today"]


async def test_sales_split_every_way_add_up_to_the_total(reader):
    assert column(await reader.sales(*NOVEMBER, "product"), "revenue") == {1: 900, 2: 800, 3: 80}  # a deleted one too
    assert column(await reader.sales(*NOVEMBER, "category"), "revenue") == {1: 900, 2: 880}
    assert column(await reader.sales(*NOVEMBER, "warehouse"), "revenue") == {1: 1100, 2: 680}
    assert column(await reader.sales(*NOVEMBER, "payment"), "revenue") == {"CASH": 1100, "TRANSFER": 680}
    assert column(await reader.sales(*NOVEMBER, "day"), "revenue") == {
        date(2026, 11, 1): 2000, date(2026, 11, 10): 680, date(2026, 11, 11): -900}
    assert column(await reader.sales(*NOVEMBER, "week"), "revenue") == {
        date(2026, 10, 26): 2000, date(2026, 11, 9): -220}
    assert column(await reader.sales(*NOVEMBER, "month"), "revenue") == {date(2026, 11, 1): 1780}
    assert column(await reader.sales(*NOVEMBER, "hour"), "sales") == {0: 1, 10: 1}
    assert column(await reader.sales(*NOVEMBER, "weekday"), "sales") == {7: 1, 2: 1, 3: 0}


async def test_sales_of_a_part(reader):
    async def revenue(**filters):
        rows = await reader.sales(*NOVEMBER, payment=filters.pop("payment", None), filters=filters)
        return rows[0]["revenue"] if rows else None

    assert await revenue(product=[2, 3]) == 800 and await revenue(product=[2]) == 300
    assert await revenue(category=[2]) == 880 and await revenue(warehouse=[2]) == 680
    assert await revenue(payment="TRANSFER", product=[2]) == 100 and await revenue(product=[5]) is None
    with pytest.raises(KeyError):
        await revenue(supplier=[1])  # a filter this figure does not have is never dropped silently


async def test_the_days_that_have_data(reader):
    assert await reader.data_days("sales", *NOVEMBER) == {"first": date(2026, 10, 31), "last": date(2026, 11, 10)}
    # a purchase or a sale: the shop was open until then
    assert await reader.data_days("purchases", date(2026, 11, 1), date(2026, 11, 19)) == {
        "first": date(2026, 10, 31), "last": date(2026, 11, 10)}
    assert (await reader.data_days("purchases", *NOVEMBER))["last"] == date(2026, 11, 30)
    assert (await reader.data_days("sales", date(2026, 9, 1), date(2026, 9, 30)))["last"] is None


async def test_stock_now(reader):
    [total] = await reader.stock()
    assert (total["quantity"], total["value"], total["items"]) == (7 + 5 + 3, 700 + 50 + 600, 4)  # no deleted product
    products = await reader.stock("product")
    assert {r["label"]: r["quantity"] for r in products} == {
        "Widget": 7, "Cola (Can)": 5, "Cola (Crate)": 3, "No group": 0}
    assert column(await reader.stock("category"), "quantity") == {0: 0, 1: 7, 2: 8}
    assert column(await reader.stock("warehouse"), "quantity") == {1: 6 + 5, 2: 1 + 3}
    assert (await reader.stock(filters={"product": [1], "warehouse": [2]}))[0]["quantity"] == 1
    assert (await reader.stock(filters={"category": [2]}))[0]["value"] == 650


async def test_low_stock_is_at_or_under_the_minimum(reader):
    assert [r["label"] for r in await reader.stock("product", low=True)] == ["Cola (Can)", "No group"]
    assert [r["label"] for r in await reader.stock("product", {"category": [2]}, low=True)] == ["Cola (Can)"]


async def test_debts_are_the_opening_balance_and_the_unpaid_part_of_completed_orders(reader):
    rows = {r["label"]: r for r in await reader.debts(date(2026, 12, 8))}
    assert set(rows) == {"An Phat", "Minh Long"}
    an_phat = rows["An Phat"]
    assert (an_phat["debt"], an_phat["overdue"], an_phat["opening"]) == (500 + 1000 + 2200, 1000, 500)
    assert (an_phat["orders"], an_phat["overdue_orders"]) == (2, 1)  # due today is not overdue yet
    assert (rows["Minh Long"]["debt"], rows["Minh Long"]["overdue"]) == (300, 0)  # no due date: never overdue
    assert [r["key"] for r in await reader.debts(date(2026, 12, 8), {"supplier": [2]})] == [2]


async def test_purchases_by_the_date_of_the_order(reader):
    [total] = await reader.purchases(*NOVEMBER)
    assert (total["total"], total["net"], total["orders"]) == (3600, 3300, 3)
    assert column(await reader.purchases(*NOVEMBER, "supplier"), "total") == {1: 3300, 2: 300}
    assert column(await reader.purchases(*NOVEMBER, "warehouse"), "total") == {1: 1400, 2: 2200}
    assert (await reader.purchases(*NOVEMBER, filters={"supplier": [1], "warehouse": [2]}))[0]["total"] == 2200


async def test_names_include_products_no_longer_sold(reader):
    products = {p["id"]: p for p in await reader.names("product")}
    assert products[4]["live"] is False and products[2]["search"] == "Cola Can C-1" and products[3]["product_id"] == 2
    assert [c["name"] for c in await reader.names("category")] == ["Tools", "Drinks"]
    assert [s["name"] for s in await reader.names("supplier")] == ["An Phat", "Minh Long", "Paid"]


async def test_every_split_the_catalogue_declares_runs(reader):
    for measure in MEASURES.values():
        for by in measure.by:
            if measure.source == "sales":
                rows = await reader.sales(*NOVEMBER, by)
                assert sum(r["revenue"] for r in rows) == 1780
            elif measure.source == "purchases":
                assert sum(r["total"] for r in await reader.purchases(*NOVEMBER, by)) == 3600
            elif measure.source == "stock":
                assert sum(r["quantity"] for r in await reader.stock(by)) == Decimal(15)
    assert set(figures._SALES_BY) - {"none"} == {by for m in MEASURES.values() if m.source == "sales" for by in m.by}
