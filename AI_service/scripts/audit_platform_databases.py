"""Read-only inventory of configured AI/ERP stores, without emitting credentials."""

import argparse
import asyncio
import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings

TABLES = ("company_info", "products", "product_variants", "categories", "tax_categories",
          "legal_documents", "legal_chunks", "chat_sessions", "alembic_version")


async def inspect_database(url):
    parsed = make_url(url)
    record = {"host": parsed.host, "port": parsed.port, "database": parsed.database}
    engine = create_async_engine(url, connect_args={"timeout": 5}, pool_pre_ping=True)
    try:
        async with engine.begin() as connection:
            await connection.execute(text("SET TRANSACTION READ ONLY"))
            identity = (await connection.execute(text(
                "SELECT current_database() AS database, current_user AS role, "
                "current_setting('transaction_read_only') AS read_only"))).mappings().one()
            record["connection"] = dict(identity)
            record["databases"] = list(await connection.scalars(text(
                "SELECT datname FROM pg_database WHERE NOT datistemplate ORDER BY datname")))
            record["roles"] = [dict(row) for row in (await connection.execute(text(
                "SELECT rolname, rolsuper, rolcanlogin FROM pg_roles "
                "WHERE rolname IN (current_user, 'ai_reader') ORDER BY rolname"))).mappings()]
            names = set(await connection.scalars(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='public'")))
            record["counts"] = {}
            record["columns"] = {}
            for name in TABLES:
                if name not in names:
                    continue
                record["counts"][name] = await connection.scalar(text(f'SELECT count(*) FROM "{name}"'))
                record["columns"][name] = list(await connection.scalars(text(
                    "SELECT column_name FROM information_schema.columns WHERE table_schema='public' "
                    "AND table_name=:name ORDER BY ordinal_position"), {"name": name}))
            if "alembic_version" in names:
                record["alembic"] = list(await connection.scalars(text("SELECT version_num FROM alembic_version")))
            if "products" in names:
                record["product_sample"] = [dict(row) for row in (await connection.execute(text(
                    "SELECT id, name, tax_category_id FROM products WHERE NOT is_deleted ORDER BY id LIMIT 10"
                ))).mappings()]
            if "tax_categories" in names:
                cols = record["columns"]["tax_categories"]
                selected = [c for c in ("id", "name", "rate", "code", "treatment", "effective_from", "effective_to")
                            if c in cols]
                record["tax_categories"] = [dict(row) for row in (await connection.execute(text(
                    "SELECT " + ", ".join(selected) + " FROM tax_categories ORDER BY id LIMIT 20"))).mappings()]
    except Exception as exc:
        record["error_type"] = type(exc).__name__  # Never print URLs/provider or driver error strings.
    finally:
        await engine.dispose()
    return record


async def main(check_java_default=False):
    settings = get_settings()
    result = {"read_only_audit": True, "erp_reader_configured": bool(settings.erp_read_database_url),
              "ai": await inspect_database(settings.database_url)}
    if settings.erp_read_database_url:
        result["configured_erp"] = await inspect_database(settings.erp_read_database_url)
    # Use the Java application's published default only when no .env supplies a
    # URL. This is a local read-only connectivity check, not a configuration change.
    if check_java_default:
        result["java_default_erp"] = await inspect_database(
            "postgresql+asyncpg://postgres:1@localhost:5432/smallbiz_manager")
    current = make_url(settings.database_url)
    if "erp" in result["ai"].get("databases", []) and current.database != "erp":
        result["erp_on_ai_server"] = await inspect_database(current.set(database="erp"))
    path = Path("docs/verification/PLATFORM_DATABASE_AUDIT_20261027.json")
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-java-default", action="store_true",
                        help="Explicitly check the local default published in Java application.yaml")
    asyncio.run(main(parser.parse_args().check_java_default))
