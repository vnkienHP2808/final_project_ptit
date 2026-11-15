from functools import lru_cache, wraps

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.config import get_settings
from app.modules.tax_qa.domain.product_resolution import ACCENTED, ASCII
from app.shared.errors import ServiceUnavailable


def product_read_errors(method):
    @wraps(method)
    async def wrapped(*args, **kwargs):
        try:
            return await method(*args, **kwargs)
        except (SQLAlchemyError, OSError) as exc:
            raise ServiceUnavailable("Hiện chưa đọc được dữ liệu ERP. Vui lòng thử lại sau.") from exc
    return wrapped


@lru_cache
def get_erp_engine() -> AsyncEngine:
    url = get_settings().erp_read_database_url
    if not url:
        raise ServiceUnavailable("Chưa cấu hình kết nối dữ liệu sản phẩm ERP.")
    return create_async_engine(url, pool_pre_ping=True)


class ERPDataTool:
    """Read-only ERP boundary. Use ai_reader, never the ERP owner's credentials."""

    def __init__(self, engine: AsyncEngine | None = None) -> None:
        self._engine = engine

    async def _rows(self, sql: str, parameters: dict | None = None) -> list[dict]:
        engine = self._engine or get_erp_engine()
        async with engine.begin() as connection:
            await connection.execute(text("SET TRANSACTION READ ONLY"))
            rows = await connection.execute(text(sql), parameters or {})
            return [dict(row) for row in rows.mappings()]

    async def company_context(self) -> dict:
        rows = await self._rows(
            "SELECT business_type, vat_method AS tax_method, main_industry AS industry FROM company_info WHERE id = 1"
        )
        return {k: v for k, v in (rows[0] if rows else {}).items() if v not in (None, "UNKNOWN")}

    @product_read_errors
    async def products(self, scope: dict[str, object]) -> list[dict[str, object]]:
        filters = ["NOT p.is_deleted"]
        limit = scope.get("limit", 100)
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Product limit must be between 1 and 100")
        parameters = {"limit": limit}
        priority = ""
        if "search_text" in scope:
            parameters.update(search_text=scope["search_text"], search_tokens=scope.get("search_tokens", []),
                              accented=ACCENTED, ascii=ASCII)
            def folded(column):
                return ("btrim(regexp_replace(translate(lower(" + column +
                        "), :accented, :ascii), '[^a-z0-9]+', ' ', 'g'))")
            name = folded("p.name")
            sku = folded("v.sku")
            exact_name = f"(position(' ' in {name}) > 0 AND (' '||:search_text||' ') LIKE ('% '||{name}||' %'))"
            exact_sku = ("EXISTS (SELECT 1 FROM product_variants v WHERE v.product_id=p.id AND NOT v.is_deleted "
                         f"AND (' '||:search_text||' ') LIKE ('% '||{sku}||' %'))")
            filters.append(f"({exact_name} OR {exact_sku} OR EXISTS "
                           f"(SELECT 1 FROM unnest(CAST(:search_tokens AS text[])) token "
                           f"WHERE token = ANY(string_to_array({name}, ' '))))")
            priority = f"CASE WHEN {exact_sku} THEN 0 WHEN {exact_name} THEN 1 ELSE 2 END, "
        for key, column in (("product_ids", "p.id"), ("category_ids", "p.category_id")):
            if key in scope:
                ids = scope[key]
                if not isinstance(ids, list) or any(type(i) is not int or i <= 0 for i in ids):
                    raise ValueError(f"{key} must be a list of positive integer IDs")
                filters.append(f"{column} = ANY(CAST(:{key} AS bigint[]))")
                parameters[key] = ids
        return await self._rows(
            """
            SELECT p.id, p.name, p.description, p.category_id, c.name AS category,
                   p.tax_category_id, p.updated_at, t.code AS tax_code,
                   t.rate, t.tax_type, t.treatment, t.effective_from, t.effective_to,
                   COALESCE((SELECT jsonb_agg(jsonb_build_object('id', v.id, 'sku', v.sku,
                       'variant_name', v.variant_name) ORDER BY v.id)
                       FROM product_variants v WHERE v.product_id=p.id AND NOT v.is_deleted), '[]'::jsonb) AS variants
            FROM products p LEFT JOIN categories c ON c.id = p.category_id
            JOIN tax_categories t ON t.id = p.tax_category_id
            WHERE """
            + " AND ".join(filters)
            + " ORDER BY " + priority + "p.id LIMIT :limit",
            parameters,
        )

    async def _sales(self, column: str, reference_id: int, days: int) -> list[float]:
        if not 1 <= days <= 3650:
            raise ValueError("days must be between 1 and 3650")
        # column is selected by our methods, never supplied by a caller.
        rows = await self._rows(
            f"""
            WITH sales AS (
                SELECT i.created_at::date AS sale_date,
                       SUM(CASE WHEN i.type = 'RETURN' THEN -li.quantity ELSE li.quantity END) AS qty
                FROM invoices i JOIN invoice_items li ON li.invoice_id = i.id
                JOIN product_variants v ON v.id = li.variant_id
                JOIN products p ON p.id = v.product_id
                WHERE i.status = 'COMPLETED' AND i.type IN ('SALE', 'RETURN')
                    AND {column} = :reference_id AND NOT v.is_deleted AND NOT p.is_deleted
                    AND i.created_at >= CURRENT_DATE - CAST(:days AS integer) + 1
                    AND i.created_at < CURRENT_DATE + 1
                GROUP BY i.created_at::date
            )
            SELECT d::date AS sale_date, GREATEST(COALESCE(s.qty, 0), 0) AS quantity
            FROM generate_series(CURRENT_DATE - CAST(:days AS integer) + 1, CURRENT_DATE, INTERVAL '1 day') d
            LEFT JOIN sales s ON s.sale_date = d::date ORDER BY d
        """,
            {"reference_id": reference_id, "days": days},
        )
        return [float(row["quantity"]) for row in rows]

    async def sales_series(self, product_id: int) -> list[float]:
        return await self._sales("p.id", product_id, 180)

    async def variant_sales_series(self, variant_id: int, days: int = 180) -> list[float]:
        return await self._sales("v.id", variant_id, days)

    async def stock(self, product_id: int) -> dict[str, float]:
        # The stock ledger stores signed movements; totals include every warehouse.
        rows = await self._rows(
            """
            SELECT v.id AS variant_id, COALESCE(SUM(m.quantity), 0) AS quantity
            FROM product_variants v JOIN products p ON p.id = v.product_id
            LEFT JOIN stock_movements m ON m.variant_id = v.id
            WHERE v.product_id = :product_id AND NOT v.is_deleted AND NOT p.is_deleted
            GROUP BY v.id ORDER BY v.id
        """,
            {"product_id": product_id},
        )
        return {str(row["variant_id"]): float(row["quantity"]) for row in rows}

    async def annual_revenue(self, year: int) -> dict:
        """Sales revenue of a calendar year (revenue_between)."""
        return await self.revenue_between(year, 1, 12)

    async def revenue_between(self, year: int, first_month: int, last_month: int) -> dict:
        """Sales revenue of the months [first_month, last_month] of a year from the completed invoices (spec
        2026-11-15 §3, §10): subtotal less discount, so VAT excluded, returns subtracted. Not the Java dashboard's
        figure, which sums total_amount (VAT included). Also the invoice counts and the first and last invoice
        times, to tell whether the data covers the months."""
        if not 2000 <= year <= 2100 or not 1 <= first_month <= last_month <= 12:
            raise ValueError("year must be between 2000 and 2100 and months a range within it")
        rows = await self._rows(
            """
            SELECT COALESCE(SUM(CASE WHEN type = 'SALE' THEN subtotal - discount_amount
                                     WHEN type = 'RETURN' THEN -(subtotal - discount_amount) END), 0) AS amount,
                   COUNT(*) FILTER (WHERE type = 'SALE') AS sale_count,
                   COUNT(*) FILTER (WHERE type = 'RETURN') AS return_count,
                   MIN(created_at) AS first_at, MAX(created_at) AS last_at
            FROM invoices
            WHERE status = 'COMPLETED' AND type IN ('SALE', 'RETURN')
              AND created_at >= make_date(:year, :first, 1)
              AND created_at < make_date(:year, :first, 1) + make_interval(months => :months)
        """,
            {"year": year, "first": first_month, "months": last_month - first_month + 1},
        )
        return rows[0]
