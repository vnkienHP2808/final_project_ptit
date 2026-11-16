"""Recompute invoice_items.unit_cost (cost of goods at the time of sale) by replaying each variant's stock history.

db/migrations/004_invoice_item_cost.sql (platform branch feat/return-item) adds the column and fills old rows with
each variant's *current* cost price, which is not the cost at the time of sale. This helper replays the stock
ledger in time order with the platform's moving weighted average (one average per variant across all warehouses,
InventoryCostCalculator.averageAfterInward):

- IN from a purchase order: average = (stock x average + quantity x unit cost) / (stock + quantity);
- OUT for a sales invoice: the invoice line's unit_cost is the average at that moment;
- RETURN for a return invoice: the line takes the cost of the sale line it returns (original_invoice_item_id),
  else the current average, and comes back into stock at that cost (the average is recomputed, as the platform);
- ADJUSTMENT (stocktake) and transfers: stock changes, the average does not (transfers net to zero).

Stock that existed before a variant's first purchase (OPENING movements) has no recorded cost: the first purchase's
unit cost is used (opening_cost_assumed); a variant never purchased keeps its cost price as opening value
(opening_from_cost_price). Invoice lines without a stock movement keep their value (reported).

    python db/backfill_invoice_item_cost.py --check   # compute, compare, roll back
    python db/backfill_invoice_item_cost.py --apply   # same, then commit

Connection: ERP_DATABASE_URL (postgresql://user:pass@host:port/db) if set, else DB_URL/DB_USERNAME/DB_PASSWORD from
the root .env. Prints counts and totals only, never row contents or credentials.
"""
from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CENT = Decimal("0.01")


def connect():
    import psycopg2  # only to run it; replay() is plain Python

    url = os.environ.get("ERP_DATABASE_URL")
    if url:
        return psycopg2.connect(url, connect_timeout=10, application_name="smallbiz_cost_backfill")
    config = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            config[key.strip()] = value.strip().strip('"').strip("'")
    return psycopg2.connect(config["DB_URL"].removeprefix("jdbc:"), user=config["DB_USERNAME"],
                            password=config["DB_PASSWORD"], connect_timeout=10,
                            application_name="smallbiz_cost_backfill")


def inward(stock: Decimal, average: Decimal | None, quantity: Decimal, cost: Decimal) -> Decimal:
    """InventoryCostCalculator.averageAfterInward."""
    if average is None or stock <= 0:
        return cost.quantize(CENT, ROUND_HALF_UP)
    return ((stock * average + quantity * cost) / (stock + quantity)).quantize(CENT, ROUND_HALF_UP)


def replay(cursor) -> tuple[dict[int, Decimal], dict]:
    """{invoice_item id: unit cost at its movement} and counters."""
    cursor.execute("""SELECT purchase_order_id, variant_id, SUM(quantity * unit_cost) / NULLIF(SUM(quantity), 0)
                      FROM purchase_order_items GROUP BY 1, 2""")
    purchase_cost = {(po, v): Decimal(c) for po, v, c in cursor.fetchall() if c is not None}
    first_cost: dict[int, Decimal] = {}
    cursor.execute("""SELECT i.variant_id, i.unit_cost FROM purchase_order_items i
                      JOIN purchase_orders p ON p.id = i.purchase_order_id
                      WHERE p.status = 'COMPLETED' ORDER BY p.date, p.id, i.id""")
    for variant, cost in cursor.fetchall():
        first_cost.setdefault(variant, Decimal(cost))
    cursor.execute("SELECT id, cost_price FROM product_variants")
    cost_price = {v: Decimal(c) for v, c in cursor.fetchall()}
    original = ("original_invoice_item_id" if _has_column(cursor, "invoice_items", "original_invoice_item_id")
                else "NULL")
    cursor.execute(f"SELECT id, invoice_id, variant_id, {original} FROM invoice_items")
    lines, source = defaultdict(list), {}
    for item, invoice, variant, original_item in cursor.fetchall():
        lines[(invoice, variant)].append(item)
        if original_item is not None:
            source[item] = original_item
    cursor.execute("""SELECT variant_id, type, quantity, reference_type, reference_id
                      FROM stock_movements ORDER BY created_at, id""")
    stock: dict[int, Decimal] = defaultdict(Decimal)
    average: dict[int, Decimal] = {}
    costs: dict[int, Decimal] = {}
    counts = defaultdict(int)
    for variant, kind, quantity, ref_type, ref_id in cursor.fetchall():
        quantity = Decimal(quantity)
        if kind == "IN" and ref_type == "PURCHASE_ORDER" and (ref_id, variant) in purchase_cost:
            average[variant] = inward(stock[variant], average.get(variant), quantity,
                                      purchase_cost[(ref_id, variant)])
            counts["purchases"] += 1
        elif ref_type == "INVOICE" and (ref_id, variant) in lines:
            if variant not in average:
                if variant in first_cost:
                    average[variant] = first_cost[variant]
                    counts["opening_cost_assumed"] += 1
                else:
                    average[variant] = cost_price[variant]
                    counts["opening_from_cost_price"] += 1
            if kind == "RETURN":
                cost = next((costs[source[i]] for i in lines[(ref_id, variant)] if source.get(i) in costs),
                            average[variant])
                average[variant] = inward(stock[variant], average[variant], quantity, cost)
                counts["returns"] += 1
            else:
                cost = average[variant]
                counts["sales"] += 1
            for item in lines[(ref_id, variant)]:
                costs[item] = cost
        stock[variant] += quantity
    counts["invoice_lines_without_movement"] = sum(len(v) for v in lines.values()) - len(costs)
    return costs, dict(counts)


def _has_column(cursor, table: str, column: str) -> bool:
    cursor.execute("SELECT 1 FROM information_schema.columns WHERE table_name = %s AND column_name = %s",
                   (table, column))
    return cursor.fetchone() is not None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    connection = connect()
    try:
        with connection.cursor() as cursor:
            if not _has_column(cursor, "invoice_items", "unit_cost"):
                raise SystemExit("invoice_items.unit_cost missing: run db/migrations/004_invoice_item_cost.sql first")
            cursor.execute("SELECT pg_advisory_xact_lock(20261116, 4)")
            costs, counts = replay(cursor)
            cursor.execute("""SELECT l.id, l.unit_cost, l.quantity, i.type FROM invoice_items l
                              JOIN invoices i ON i.id = l.invoice_id WHERE i.status = 'COMPLETED'""")
            rows = cursor.fetchall()
            before = {i: c for i, c, _, _ in rows}
            changed = {i: c for i, c in costs.items() if before.get(i) != c}
            sign = {i: (Decimal(q) if t == "SALE" else -Decimal(q)) for i, _, q, t in rows}
            cogs_before = sum((sign[i] * Decimal(before[i] or 0) for i in sign), Decimal(0))
            cogs_after = sum((sign[i] * Decimal(costs.get(i, before[i]) or 0) for i in sign), Decimal(0))
            cursor.executemany("UPDATE invoice_items SET unit_cost = %s WHERE id = %s",
                               [(c, i) for i, c in changed.items()])
            report = {"mode": "apply" if args.apply else "check", "lines_costed": len(costs),
                      "lines_changed": len(changed), "completed_cogs_before": str(cogs_before.quantize(CENT)),
                      "completed_cogs_after": str(cogs_after.quantize(CENT)), **counts}
        if args.apply:
            connection.commit()
        else:
            connection.rollback()
        print(json.dumps(report))
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    main()
