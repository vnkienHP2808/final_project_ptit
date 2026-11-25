"""Prepare models/storage around the already-indexed database restored by PostgreSQL.

ERP administrator credentials exist only in this one-shot container. Existing
credentials are verified, never silently rotated. This container never re-indexes
the legal corpus or recreates the AI database; it only applies the Alembic
migrations added after the packaged dump, so the dump need not be repackaged
for every schema change.
"""

import asyncio
import hashlib
import json
import os
import sys
import time
import zipfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncpg  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.config import get_settings, validate_settings  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INPUT_TABLES = (
    "company_info",
    "products",
    "product_variants",
    "categories",
    "tax_categories",
    "suppliers",
    "warehouses",
    "invoices",
    "invoice_items",
    "stock_movements",
    "purchase_orders",
    "purchase_order_items",
    # 005_ai_tax_inputs: monthly payroll totals only (never payrolls itself) and supplier payments
    "ai_payroll_monthly",
    "supplier_payments",
    "supplier_payment_allocations",
)
ERP_MIGRATIONS = ("erp/002_ai_inputs.sql", "erp/005_ai_tax_inputs.sql")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack_seed(bundle: Path, destination: Path) -> dict:
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    archive = bundle / "seed.zip"
    if manifest.get("format") != 1 or digest(archive) != manifest["archive_sha256"]:
        raise ValueError("Corpus archive checksum/format is invalid")
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    expected = manifest["files"]
    with zipfile.ZipFile(archive) as zipped:
        if len(zipped.namelist()) != len(expected) or set(zipped.namelist()) != set(expected):
            raise ValueError("Corpus archive file list differs from manifest")
        for member in zipped.infolist():
            name = member.filename
            relative = PurePosixPath(name)
            target = (destination / name).resolve()
            if (
                "\\" in name
                or ":" in name
                or relative.is_absolute()
                or ".." in relative.parts
                or not target.is_relative_to(destination)
                or member.is_dir()
            ):
                raise ValueError("Unsafe corpus archive path")
            if target.is_file() and digest(target) == expected[name]:
                continue
            content = zipped.read(member)
            if hashlib.sha256(content).hexdigest() != expected[name]:
                raise ValueError(f"Corpus source checksum is invalid: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
    return manifest


def connection_options(url: str) -> dict:
    parsed = make_url(url)
    return dict(
        host=parsed.host,
        port=parsed.port or 5432,
        database=parsed.database,
        user=parsed.username,
        password=parsed.password,
        timeout=15,
    )


async def provision_erp(settings) -> None:
    options = dict(
        host=os.environ.get("ERP_ADMIN_HOST", "postgres"),
        port=5432,
        database=os.environ["ERP_ADMIN_DATABASE"],
        user=os.environ["ERP_ADMIN_USER"],
        password=os.environ["ERP_ADMIN_PASSWORD"],
        timeout=15,
    )
    reader_options = connection_options(settings.erp_read_database_url)
    if reader_options["user"] != "ai_reader":
        raise ValueError("ERP reader must be the dedicated ai_reader login")
    admin = await asyncpg.connect(**options)
    try:
        # Serialize role creation/migration with another initialization on this ERP.
        await admin.execute("SELECT pg_advisory_lock(81417091)")
        role = await admin.fetchrow(
            "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls "
            "FROM pg_roles WHERE rolname='ai_reader'"
        )
        if role is not None and any(role.values()):
            raise ValueError("Existing ai_reader has elevated privileges; use a dedicated read-only account")
        if role is None:
            quoted = await admin.fetchval("SELECT quote_literal($1::text)", reader_options["password"])
            await admin.execute(
                "CREATE ROLE ai_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD " + quoted
            )
        # Fail on a stale .env before changing an existing role's permissions.
        reader = await asyncpg.connect(**reader_options)
        await reader.close()
        for migration in ERP_MIGRATIONS:  # both idempotent; they grant SELECT once ai_reader exists
            await admin.execute((ROOT / migration).read_text(encoding="utf-8"))
        await admin.execute("ALTER ROLE ai_reader SET default_transaction_read_only = on")
    finally:
        await admin.close()
    reader = await asyncpg.connect(**reader_options)
    try:
        for table in INPUT_TABLES:
            await reader.execute(f'SELECT 1 FROM "{table}" LIMIT 0')
        if await reader.fetchval("SHOW default_transaction_read_only") != "on":
            raise ValueError("ERP reader is not read-only")
    finally:
        await reader.close()


def prepare_models(settings) -> None:
    from huggingface_hub import HfApi, snapshot_download

    def download(model):
        names = HfApi().list_repo_files(model)
        # Each repo can include ONNX/OpenVINO and multiple weight formats. Load
        # one PyTorch format instead of downloading several redundant gigabytes.
        safe_weights = [name for name in names if "/" not in name and name.endswith(".safetensors")]
        bin_weights = [name for name in names if "/" not in name and name.endswith(".bin")]
        weights = safe_weights or bin_weights
        if not weights:
            raise ValueError(f"No supported local model weights: {model}")
        metadata = [
            name
            for name in names
            if name.endswith((".json", ".txt", ".model", ".vocab")) and not name.startswith(("onnx/", "openvino/"))
        ]
        snapshot_download(model, allow_patterns=sorted(set(weights + metadata)))

    if settings.embedding_provider == "local":
        print(f"Preparing local embedding: {settings.local_embedding_model}", flush=True)
        download(settings.local_embedding_model)
    if settings.reranker_enabled:
        print(f"Preparing local reranker: {settings.reranker_model}", flush=True)
        download(settings.reranker_model)


def prepare_storage(corpus: Path, required_keys: list[str]) -> None:
    from minio.error import S3Error

    from app.infrastructure.storage.minio import get_minio
    from app.modules.ingestion.corpus import object_key_for

    settings = get_settings()
    storage = get_minio()
    deadline = time.monotonic() + 120
    while True:
        try:
            if not storage.bucket_exists(settings.minio_bucket):
                storage.make_bucket(settings.minio_bucket)
            break
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(2)
    manifest = json.loads((ROOT / "seed/manifest.json").read_text(encoding="utf-8"))
    sources = {
        object_key_for(name, sha): corpus / name
        for name, sha in manifest["files"].items()
        if Path(name).suffix in {".pdf", ".docx", ".html", ".htm"}
    }
    for key in required_keys:
        source = sources.get(key)
        if source is None:
            raise ValueError("A database source object is missing from the packaged public files")
        try:
            storage.stat_object(settings.minio_bucket, key)
        except S3Error as exc:
            if exc.code not in {"NoSuchKey", "NoSuchObject", "NoSuchBucket"}:
                raise
            storage.fput_object(settings.minio_bucket, key, str(source))


def alembic_config():
    from alembic.config import Config

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    return config


def revisions_since(base: str) -> set[str]:
    """The packaged revision and every later one in the migration chain."""
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(alembic_config())
    return {rev.revision for rev in script.iterate_revisions("heads", base)} | {base}


def head_revision() -> str:
    from alembic.script import ScriptDirectory

    return ScriptDirectory.from_config(alembic_config()).get_current_head()


async def database_revision(settings) -> str | None:
    connection = await asyncpg.connect(**connection_options(settings.database_url))
    try:
        return await connection.fetchval("SELECT version_num FROM alembic_version")
    finally:
        await connection.close()


async def upgrade_database(settings) -> None:
    """Brings the restored dump (or an older volume) up to the code's head revision."""
    from alembic import command

    before = await database_revision(settings)
    head = head_revision()
    if before == head:
        print(f"AI database schema is current (revision {head})", flush=True)
        return
    print(f"Upgrading AI database schema {before} -> {head}", flush=True)
    # env.py calls asyncio.run, so Alembic needs its own thread (and event loop).
    await asyncio.to_thread(command.upgrade, alembic_config(), "head")
    after = await database_revision(settings)
    if after != head:
        raise ValueError("AI database migration did not reach the code's head revision")
    print(f"AI database schema upgraded to revision {after}", flush=True)


async def validate_database(settings, manifest: dict) -> int:
    accepted = revisions_since(manifest["revision"])
    connection = await asyncpg.connect(**connection_options(settings.database_url))
    try:
        async with connection.transaction(readonly=True):
            revision = await connection.fetchval("SELECT version_num FROM alembic_version")
            if revision not in accepted:
                # Older than the package (wrong dump) or newer than this code (pull the latest code).
                raise ValueError(
                    f"AI database revision {revision} is not the packaged revision "
                    f"{manifest['revision']} or a later one known to this code"
                )
            count = await connection.fetchval(
                "SELECT count(*) FROM legal_chunks WHERE status='active' AND level='khoan' AND embedding IS NOT NULL"
            )
            if not count:
                raise ValueError("Restore the prepared AI database; the indexed legal corpus is missing")
            models = await connection.fetch(
                "SELECT DISTINCT embedding_model FROM legal_chunks WHERE status='active' AND embedding IS NOT NULL"
            )
            if {row["embedding_model"] for row in models} != {settings.local_embedding_model}:
                raise ValueError("The local embedding model must match the prepared legal vectors")
            return count
    finally:
        await connection.close()


async def seed_calculator_rules() -> None:
    """Adds calculator rules from app/data that are missing from the prepared dump (rerun-safe, skips existing).

    Not fatal: without a rule the calculator answers through the expert path, so chat still starts. Database
    errors are reported by type only because driver messages may contain connection strings.
    """
    from sqlalchemy.exc import SQLAlchemyError

    from app.infrastructure.persistence.database import get_engine, get_session_factory
    from scripts.seed_calculator_rules import DEFAULT_PATH, seed

    try:
        report = await seed(get_session_factory(), DEFAULT_PATH)
    except SQLAlchemyError as exc:
        print(f"WARNING: calculator rules not seeded (database error {type(exc).__name__}); "
              "rerun ai-init to retry", flush=True)
        return
    finally:
        await get_engine().dispose()
    print(f"Calculator rules: {len(report.created)} created, {len(report.skipped)} already present", flush=True)
    if report.message:
        print(f"WARNING: calculator rule seed stopped: {report.message}", flush=True)


async def initialize() -> None:
    settings = get_settings()
    validate_settings(settings)
    if not settings.openrouter_api_key:
        raise ValueError("OPENROUTER_API_KEY is required for platform chat")
    corpus = Path(os.environ.get("AI_CORPUS_WORKDIR", "/corpus"))
    manifest = unpack_seed(ROOT / "seed", corpus)
    print(f"Verified {manifest['documents']} packaged source documents", flush=True)
    database_manifest = json.loads((ROOT / "database/manifest.json").read_text(encoding="utf-8"))
    count = await validate_database(settings, database_manifest)
    print(f"Prepared database is ready: {count} existing embedded clauses; no re-indexing", flush=True)
    await upgrade_database(settings)
    await seed_calculator_rules()
    print("Provisioning read-only ERP access", flush=True)
    await provision_erp(settings)
    prepare_models(settings)
    prepare_storage(corpus, database_manifest["object_keys"])
    print("AI container preparation complete; existing database content is preserved", flush=True)


if __name__ == "__main__":
    try:
        asyncio.run(initialize())
    except Exception as exc:
        # Driver errors may contain connection strings or passwords. Logs keep the
        # failure type only; commands above report their own non-secret diagnostics.
        print(
            f"AI initialization failed ({type(exc).__name__}); API startup is blocked. "
            "Check database restore logs, credentials and model downloads.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
