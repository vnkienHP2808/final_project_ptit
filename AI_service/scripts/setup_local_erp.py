"""Provision a separate local ERP database from upstream SQL, retaining the AI DB.

Credentials are generated into ignored .run files; never printed. Existing ERP
data is accepted only after this script's successful bootstrap manifest matches.
"""

import argparse
import asyncio
import hashlib
import json
import secrets
from pathlib import Path

import asyncpg
from dotenv import set_key
from sqlalchemy.engine import make_url

from app.config import PROJECT_ROOT, get_settings

ROOT = Path(__file__).resolve().parents[1]
SECRET = ROOT / ".run/erp-local-credentials.json"
REPORT = ROOT / "docs/verification/LOCAL_ERP_SETUP_20261027.json"
SOURCES = [ROOT.parent / "db/init.sql", ROOT.parent / "db/seed.sql",
           ROOT.parent / "db/migrations/002_ai_inputs.sql"]


async def connect(url, database, *, user=None, password=None):
    return await asyncpg.connect(host=url.host, port=url.port, database=database,
                                 user=user or url.username, password=password or url.password, timeout=10)


async def ai_snapshot(connection):
    return {"database": await connection.fetchval("SELECT current_database()"),
            "revision": await connection.fetchval("SELECT version_num FROM alembic_version"),
            "documents": await connection.fetchval("SELECT count(*) FROM legal_documents"),
            "chunks": await connection.fetchval("SELECT count(*) FROM legal_chunks")}


async def main(apply=False):
    settings = get_settings()
    url = make_url(settings.database_url)
    if url.host not in {"localhost", "127.0.0.1"} or url.database != "ai":
        raise ValueError("Only the existing local ai server is supported")
    manifest = {str(p.relative_to(ROOT.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}
    admin = await connect(url, "ai")
    result = {"applied": apply, "phase": "preflight", "host": url.host, "port": url.port,
              "database": "erp", "sources": manifest, "paid_calls": 0}
    try:
        before = await ai_snapshot(admin)
        result["ai_before"] = before
        exists = await admin.fetchval("SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname='erp')")
        if not apply:
            print(json.dumps({"dry_run": True, "erp_exists": exists, "ai": before, "sources": manifest}))
            return
        previous = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else {}
        if exists and not (previous.get("bootstrap_complete") and previous.get("sources") == manifest):
            probe = await connect(url, "erp")
            try:
                populated = await probe.fetchval(
                    "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
                if populated:
                    raise ValueError("Existing ERP is not an empty or verified bootstrap; refusing seed replay")
            finally:
                await probe.close()
        SECRET.parent.mkdir(parents=True, exist_ok=True)
        if SECRET.exists():
            credentials = json.loads(SECRET.read_text(encoding="utf-8"))
            if credentials["host"] != url.host or credentials["port"] != url.port:
                raise ValueError("Existing local credentials refer to another server")
        else:
            credentials = {"host": url.host, "port": url.port, "database": "erp",
                           "owner": "erp_owner", "owner_password": secrets.token_urlsafe(32),
                           "reader": "ai_reader", "reader_password": secrets.token_urlsafe(32)}
            with SECRET.open("x", encoding="utf-8") as stream:
                json.dump(credentials, stream, indent=2)
        result["phase"] = "roles"
        for kind in ("owner", "reader"):
            role = credentials[kind]
            found = await admin.fetchrow(
                "SELECT rolname,rolsuper,rolcreatedb,rolcreaterole FROM pg_roles WHERE rolname=$1", role)
            if found is None:
                command = await admin.fetchval(
                    "SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION "
                    "PASSWORD %L', $1::text, $2::text)", role, credentials[kind + "_password"])
                await admin.execute(command)
            elif any(found[k] for k in ("rolsuper", "rolcreatedb", "rolcreaterole")):
                raise ValueError("Existing ERP role has broader privileges than this setup allows")
        if not exists:
            await admin.execute('CREATE DATABASE "erp" OWNER "erp_owner"')
        owner = await connect(url, "erp", user=credentials["owner"], password=credentials["owner_password"])
        try:
            if not previous.get("bootstrap_complete"):
                result["phase"] = "schema_and_seed"
                async with owner.transaction():
                    await owner.execute(SOURCES[0].read_text(encoding="utf-8"))
                    await owner.execute(SOURCES[1].read_text(encoding="utf-8"))
                    result["phase"] = "ai_inputs_migration"
                    # The upstream migration owns its transaction when used by
                    # psql. Here all three files share one atomic transaction.
                    migration = "\n".join(line for line in SOURCES[2].read_text(encoding="utf-8").splitlines()
                                          if line.strip() not in {"BEGIN;", "COMMIT;"})
                    await owner.execute(migration)
                result["bootstrap_complete"] = True
            else:
                result["bootstrap_complete"] = True
            await owner.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC')
            result["counts"] = {name: await owner.fetchval(f'SELECT count(*) FROM "{name}"')
                                for name in ("products", "product_variants", "tax_categories", "categories",
                                             "invoices", "invoice_items", "purchase_orders")}
        finally:
            await owner.close()
        result["phase"] = "reader_configuration"
        await admin.execute("ALTER ROLE ai_reader IN DATABASE erp SET default_transaction_read_only=on")
        reader_url = url.set(database="erp", username=credentials["reader"],
                             password=credentials["reader_password"]).render_as_string(hide_password=False)
        # The project's one .env at the repository root (13/11); the legacy AI_service/.env only when no root file
        # exists yet. The backend reads the same root file, so its local DB settings go there too (never committed).
        env = PROJECT_ROOT / ".env" if (PROJECT_ROOT / ".env").exists() else ROOT / ".env"
        backup = SECRET.parent / "before-erp-setup.env"
        if not backup.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(env.read_bytes())
        set_key(str(env), "ERP_READ_DATABASE_URL", reader_url, quote_mode="always")
        set_key(str(env), "DB_URL", f"jdbc:postgresql://{url.host}:{url.port}/erp", quote_mode="never")
        set_key(str(env), "DB_USERNAME", credentials["owner"], quote_mode="never")
        set_key(str(env), "DB_PASSWORD", credentials["owner_password"], quote_mode="never")
        after = await ai_snapshot(admin)
        if before != after:
            raise ValueError("AI corpus snapshot changed during setup; investigate before declaring success")
        result.update(ai_after=after, ai_unchanged=True, phase="complete", configured=True)
    except Exception as exc:
        result.update(error_type=type(exc).__name__, sqlstate=getattr(exc, "sqlstate", None))
        REPORT.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result))
        raise SystemExit(1) from None
    finally:
        await admin.close()
    REPORT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    asyncio.run(main(parser.parse_args().apply))
