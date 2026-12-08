"""The shop's figures, read from the ERP (spec 2026-12-08-store-figures-design §3). Read only, through ERPDataTool.

Every query is written here: a caller chooses a split among the keys below and gives lists of ids, always bound
parameters. Amounts are Decimal. Rows have `key`, `label` and the columns of their source.
"""

from datetime import date

from app.infrastructure.erp.reader import VN_OFFSET, ERPDataTool

_SOLD_AT = f"(i.created_at + {VN_OFFSET})"


def _times(moment: str) -> dict[str, tuple[str, str]]:
    return {"day": (f"{moment}::date", "NULL"), "week": (f"date_trunc('week', {moment})::date", "NULL"),
            "month": (f"date_trunc('month', {moment})::date", "NULL")}


# split -> (key, label); the label of a time is written by the answer
_SALES_BY = {
    "none": ("0", "NULL"), "product": ("p.id", "p.name"), "category": ("COALESCE(c.id, 0)", "c.name"),
    "warehouse": ("w.id", "w.name"), "payment": ("i.payment_method", "NULL"),
    "hour": (f"EXTRACT(hour FROM {_SOLD_AT})::int", "NULL"),
    "weekday": (f"EXTRACT(isodow FROM {_SOLD_AT})::int", "NULL"), **_times(_SOLD_AT),
}
_SALES_FILTERS = {"product": "l.variant_id", "category": "p.category_id", "warehouse": "i.warehouse_id"}
_SOLD = "i.status = 'COMPLETED' AND i.type IN ('SALE', 'RETURN')"
_SOLD_BETWEEN = (f"i.created_at >= CAST(:first AS date) - {VN_OFFSET} "
                 f"AND i.created_at < CAST(:last AS date) + 1 - {VN_OFFSET}")

_VARIANT = ("p.name || CASE WHEN COUNT(*) OVER (PARTITION BY p.id) > 1 AND COALESCE(v.variant_name, '') <> '' "
            "THEN ' (' || v.variant_name || ')' ELSE '' END")
_STOCK_FILTERS = {"product": "v.id", "category": "v.category_id"}

_PURCHASES_BY = {"none": ("0", "NULL"), "supplier": ("s.id", "s.name"), "warehouse": ("w.id", "w.name"),
                 **_times("o.date")}
_PURCHASES_FILTERS = {"supplier": "o.supplier_id", "warehouse": "o.warehouse_id"}


def _where(filters: dict, columns: dict[str, str]) -> tuple[str, dict]:
    """ " AND column = ANY(ids)" for each filter; an unknown one is an error, never ignored."""
    clauses = "".join(f" AND {columns[key]} = ANY(CAST(:{key} AS bigint[]))" for key in filters)
    return clauses, {key: list(ids) for key, ids in filters.items()}


class StoreFiguresReader:
    def __init__(self, tool: ERPDataTool | None = None) -> None:
        self._rows = (tool or ERPDataTool())._rows

    async def names(self, kind: str) -> list[dict]:
        """Everything a name in a question can mean: `id` (of the variant for a product), `name`, and for products the
        `search` text with variant and SKU, `product_id`, `category_id`, `unit` and whether it is still sold."""
        if kind == "product":
            return await self._rows(
                "SELECT v.id, p.id AS product_id, p.category_id, p.name, p.unit, "
                "concat_ws(' ', p.name, v.variant_name, v.sku) AS search, "
                "NOT (p.is_deleted OR v.is_deleted) AS live "
                "FROM product_variants v JOIN products p ON p.id = v.product_id ORDER BY v.id")
        table = {"category": "categories", "warehouse": "warehouses", "supplier": "suppliers"}[kind]
        return await self._rows(f"SELECT id, name FROM {table} ORDER BY id")

    async def data_days(self, source: str, first: date, last: date) -> dict:
        """`first`: the first day the system has this data of at all. `last`: the last day within the days given that
        the shop has data of. Purchases are not made every day, so for them a day with a sale counts too: two weeks
        without a purchase order are not missing data while the shop is selling."""
        sold = f"SELECT {_SOLD_AT}::date AS day, 'sales' AS source FROM invoices i WHERE {_SOLD} AND i.type = 'SALE'"
        bought = "SELECT o.date, 'purchases' FROM purchase_orders o WHERE o.status = 'COMPLETED'"
        rows = await self._rows(
            f"SELECT MIN(day) FILTER (WHERE source = :source) AS first, MAX(day) FILTER (WHERE day BETWEEN "
            f"CAST(:first AS date) AND CAST(:last AS date)) AS last "
            f"FROM ({sold}{f' UNION ALL {bought}' if source == 'purchases' else ''}) d",
            {"source": source, "first": first, "last": last})
        return rows[0]

    async def sales(self, first: date, last: date, by: str = "none", filters: dict | None = None,
                    payment: str | None = None) -> list[dict]:
        """Completed sales less returns: `revenue` without VAT, `total` with it (the dashboard's), `quantity`, `cost` of
        the goods, `sales` and `sale_total` of the sale invoices, `returns` and `return_total` of the others. The lines
        of an invoice add up to it: discounts are already in them (all 1,311 invoices of `erp`, 08/12/2026)."""
        key, label = _SALES_BY[by]
        where, parameters = _where(filters or {}, _SALES_FILTERS)
        if payment:
            where, parameters = where + " AND i.payment_method = :payment", {**parameters, "payment": payment}
        # the cost at the time of sale when the ERP stores it (platform migration 004), as in period_figures; a line
        # without one (db/seed.sql) is at today's cost price, and `cost_today` says so
        stored = bool(await self._rows("SELECT 1 FROM information_schema.columns "
                                       "WHERE table_name = 'invoice_items' AND column_name = 'unit_cost'"))
        cost = "COALESCE(l.unit_cost, v.cost_price)" if stored else "v.cost_price"
        cost_today = "BOOL_OR(l.unit_cost IS NULL)" if stored else "TRUE"
        signed = "SUM(CASE i.type WHEN 'SALE' THEN 1 ELSE -1 END * {})".format
        return await self._rows(f"""
            SELECT {key} AS key, {label} AS label, {signed('(l.line_total - l.tax_amount)')} AS revenue,
                   {signed('l.line_total')} AS total, {signed('l.quantity')} AS quantity,
                   {signed(f'l.quantity * {cost}')} AS cost, {cost_today} AS cost_today,
                   COUNT(DISTINCT i.id) FILTER (WHERE i.type = 'SALE') AS sales,
                   COALESCE(SUM(l.line_total) FILTER (WHERE i.type = 'SALE'), 0) AS sale_total,
                   COUNT(DISTINCT i.id) FILTER (WHERE i.type = 'RETURN') AS returns,
                   COALESCE(SUM(l.line_total) FILTER (WHERE i.type = 'RETURN'), 0) AS return_total
            FROM invoices i JOIN invoice_items l ON l.invoice_id = i.id
            JOIN product_variants v ON v.id = l.variant_id JOIN products p ON p.id = v.product_id
            LEFT JOIN categories c ON c.id = p.category_id LEFT JOIN warehouses w ON w.id = i.warehouse_id
            WHERE {_SOLD} AND {_SOLD_BETWEEN}{where}
            GROUP BY 1, 2 ORDER BY 1""", {"first": first, "last": last, **parameters})

    async def stock(self, by: str = "none", filters: dict | None = None, low: bool = False) -> list[dict]:
        """What is in stock now: `quantity`, its `value` at today's cost price, `items` (variants) and, per product
        variant, the `minimum` set for it. `low`: only variants at or under their minimum (the dashboard's rule)."""
        filters = dict(filters or {})
        warehouses = filters.pop("warehouse", None)
        where, parameters = _where(filters, _STOCK_FILTERS)
        if warehouses is not None:
            parameters["warehouse"] = list(warehouses)
        at = "" if warehouses is None else "WHERE m.warehouse_id = ANY(CAST(:warehouse AS bigint[]))"
        key, label = {"none": ("0", "NULL"), "product": ("v.id", "v.label"),
                      "category": ("COALESCE(v.category_id, 0)", "c.name"), "warehouse": ("w.id", "w.name")}[by]
        place, join = ("m.warehouse_id", "LEFT JOIN warehouses w ON w.id = s.place") if by == "warehouse" else ("0", "")
        return await self._rows(f"""
            WITH v AS (SELECT v.id, v.cost_price, v.minimum_stock, p.category_id, p.unit, {_VARIANT} AS label
                       FROM product_variants v JOIN products p ON p.id = v.product_id
                       WHERE NOT v.is_deleted AND NOT p.is_deleted),
                 s AS (SELECT m.variant_id, {place} AS place, SUM(m.quantity) AS quantity
                       FROM stock_movements m {at} GROUP BY 1, 2)
            SELECT {key} AS key, {label} AS label, SUM(COALESCE(s.quantity, 0)) AS quantity,
                   SUM(COALESCE(s.quantity, 0) * v.cost_price) AS value, COUNT(DISTINCT v.id) AS items,
                   MIN(v.minimum_stock) AS minimum, MIN(v.unit) AS unit
            FROM v LEFT JOIN s ON s.variant_id = v.id LEFT JOIN categories c ON c.id = v.category_id {join}
            WHERE {'s.place IS NOT NULL' if by == 'warehouse' else 'TRUE'}{where}
                  {'AND COALESCE(s.quantity, 0) <= v.minimum_stock' if low else ''}
            GROUP BY 1, 2 ORDER BY 1""", parameters)

    async def debts(self, today: date, filters: dict | None = None) -> list[dict]:
        """What the shop owes each supplier: `debt` = `opening` balance + unpaid part of completed purchase orders, of
        which `overdue`; `orders` unpaid and `overdue_orders`. Suppliers with nothing owed are left out."""
        where, parameters = _where(filters or {}, {"supplier": "s.id"})
        return await self._rows(f"""
            SELECT * FROM (
                SELECT s.id AS key, s.name AS label, s.opening_balance AS opening,
                       s.opening_balance + COALESCE(SUM(o.total_amount - o.paid_amount), 0) AS debt,
                       COALESCE(SUM(o.total_amount - o.paid_amount) FILTER (WHERE o.due_date < :today), 0) AS overdue,
                       COUNT(o.id) AS orders, COUNT(o.id) FILTER (WHERE o.due_date < :today) AS overdue_orders
                FROM suppliers s LEFT JOIN purchase_orders o
                     ON o.supplier_id = s.id AND o.status = 'COMPLETED' AND o.payment_status <> 'PAID'
                WHERE TRUE{where} GROUP BY s.id, s.name, s.opening_balance) d
            WHERE debt > 0 ORDER BY key""", {"today": today, **parameters})

    async def purchases(self, first: date, last: date, by: str = "none", filters: dict | None = None) -> list[dict]:
        """Completed purchase orders by their date: `total` with VAT, `net` without it, how many `orders`."""
        key, label = _PURCHASES_BY[by]
        where, parameters = _where(filters or {}, _PURCHASES_FILTERS)
        return await self._rows(f"""
            SELECT {key} AS key, {label} AS label, SUM(o.total_amount) AS total, SUM(o.subtotal) AS net,
                   COUNT(*) AS orders
            FROM purchase_orders o LEFT JOIN suppliers s ON s.id = o.supplier_id
            LEFT JOIN warehouses w ON w.id = o.warehouse_id
            WHERE o.status = 'COMPLETED' AND o.date BETWEEN CAST(:first AS date) AND CAST(:last AS date){where}
            GROUP BY 1, 2 ORDER BY 1""", {"first": first, "last": last, **parameters})
