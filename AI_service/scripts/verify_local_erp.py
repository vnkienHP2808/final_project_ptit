"""Exercise the real ERP reader and its database privileges without LLM calls."""

import asyncio
import json
from datetime import date
from pathlib import Path

import asyncpg
from sqlalchemy.engine import make_url

from app.config import get_settings
from app.infrastructure.erp.reader import ERPDataTool, get_erp_engine
from scripts.setup_local_erp import connect

ALLOWED = {"company_info", "products", "product_variants", "categories", "tax_categories",
           "suppliers", "warehouses", "invoices", "invoice_items", "stock_movements",
           "purchase_orders", "purchase_order_items"}


async def main():
    settings = get_settings()
    if not settings.erp_read_database_url:
        raise ValueError("ERP reader is not configured")
    url = make_url(settings.erp_read_database_url)
    if url.database != "erp" or url.username != "ai_reader":
        raise ValueError("Expected dedicated ai_reader on erp")
    reader = await connect(url, "erp")
    checks = {}
    try:
        checks["default_read_only"] = await reader.fetchval("SHOW transaction_read_only") == "on"
        role = await reader.fetchrow(
            "SELECT rolsuper,rolcreatedb,rolcreaterole,rolbypassrls FROM pg_roles WHERE rolname=current_user")
        checks["no_privileged_role_flags"] = not any(role.values())
        memberships = await reader.fetchval(
            "SELECT count(*) FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member "
            "WHERE r.rolname=current_user")
        checks["no_role_memberships"] = memberships == 0
        permissions = await reader.fetch("""
            SELECT tablename,
                   has_table_privilege(current_user, quote_ident(schemaname)||'.'||quote_ident(tablename),
                                       'SELECT') AS can_select,
                   has_table_privilege(current_user, quote_ident(schemaname)||'.'||quote_ident(tablename),
                                       'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER') AS can_write
            FROM pg_tables WHERE schemaname='public' ORDER BY tablename
        """)
        checks["select_only_on_allowlist"] = {r["tablename"] for r in permissions if r["can_select"]} == ALLOWED
        checks["no_table_writes"] = not any(r["can_write"] for r in permissions)
        checks["cannot_create_schema_objects"] = not await reader.fetchval(
            "SELECT has_schema_privilege(current_user,'public','CREATE')")
        # Override the default transaction mode to test actual ACLs, not merely
        # the default READ ONLY setting. WHERE false guarantees no data changes.
        blocked = []
        for query in ("UPDATE products SET name=name WHERE false", "DELETE FROM products WHERE false",
                      "SELECT 1 FROM users LIMIT 0", "SELECT 1 FROM employees LIMIT 0"):
            transaction = reader.transaction(readonly=False)
            await transaction.start()
            try:
                await reader.execute("SET TRANSACTION READ WRITE")
                await reader.execute(query)
                blocked.append(False)
            except asyncpg.InsufficientPrivilegeError:
                blocked.append(True)
            finally:
                await transaction.rollback()
        checks["acl_blocks_writes_and_sensitive_reads"] = all(blocked)
    finally:
        await reader.close()
    ai = await connect(url, "ai")
    try:
        try:
            await ai.execute("SELECT 1 FROM legal_documents LIMIT 0")
            checks["erp_reader_cannot_read_ai_documents"] = False
        except asyncpg.InsufficientPrivilegeError:
            checks["erp_reader_cannot_read_ai_documents"] = True
    finally:
        await ai.close()
    tool = ERPDataTool()
    try:
        products = await tool.products({})
        profile = await tool.company_context()
        checks["reads_eight_seed_products"] = len(products) == 8
        ids = [products[0]["id"]]
        selected = await tool.products({"product_ids": ids})
        checks["product_id_filter"] = [p["id"] for p in selected] == ids
        checks["empty_product_scope"] = await tool.products({"product_ids": []}) == []
        invalid = False
        try:
            await tool.products({"product_ids": ["1 OR 1=1"]})
        except ValueError:
            invalid = True
        checks["rejects_invalid_product_id"] = invalid
        variant = await connect(url, "erp")
        try:
            variant_id = await variant.fetchval(
                "SELECT id FROM product_variants WHERE product_id=$1 ORDER BY id LIMIT 1", ids[0])
        finally:
            await variant.close()
        series = await tool.variant_sales_series(variant_id, 7)
        stock = await tool.stock(ids[0])
        checks["sales_and_stock_queries_work"] = len(series) == 7 and bool(stock)
        checks["unknown_company_profile_not_assumed"] = profile == {}
        result = {"all_checks_passed": all(checks.values()), "checks": checks, "paid_calls": 0,
                  "company_context": profile, "date_checked": str(date.today()),
                  "products": products,
                  "notes": ["Seed tax rates are ERP declarations, not independently verified legal answers.",
                            "UNKNOWN company profile and UNCLASSIFIED tax treatment remain unconfirmed.",
                            "This verifies data access, not product-aware chat integration."]}
        path = Path("docs/verification/LOCAL_ERP_READER_VERIFICATION_20261027.json")
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(json.dumps({"all_checks_passed": result["all_checks_passed"], "checks": checks,
                          "product_count": len(products), "artifact": str(path)}, ensure_ascii=False))
        if not result["all_checks_passed"]:
            raise SystemExit(1)
    finally:
        await get_erp_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
