"""Maintainer utility: export the prepared public legal index, without chats or ERP data.

The recipient only runs Docker Compose; PostgreSQL restores ai.sql.gz on first
startup. The source transaction is read-only. All generated columns are omitted.
"""

import argparse
import asyncio
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402
from scripts.bootstrap_platform_ai import connection_options  # noqa: E402

DOCUMENTS = "SELECT id FROM public.legal_documents WHERE status='active' AND minio_key LIKE 'corpus/%'"
VERSIONS = f"SELECT active_version_id FROM public.legal_documents WHERE id IN ({DOCUMENTS})"
CHUNKS = f"SELECT id FROM public.legal_chunks WHERE document_version_id IN ({VERSIONS}) AND status='active'"
SELECTIONS = {
    "legal_documents": (
        f"SELECT * FROM public.legal_documents WHERE id IN ({DOCUMENTS}) ORDER BY id",
        ["active_version_id", "uploaded_by", "error"],
    ),
    "legal_document_versions": (
        f"SELECT * FROM public.legal_document_versions WHERE id IN ({VERSIONS}) ORDER BY id",
        ["uploaded_by", "published_by"],
    ),
    "legal_chunks": (
        f"SELECT * FROM public.legal_chunks WHERE id IN ({CHUNKS}) "
        "ORDER BY (parent_chunk_id IS NOT NULL), order_no, id",
        [],
    ),
    "legal_document_relations": (
        f"SELECT * FROM public.legal_document_relations WHERE document_id IN ({DOCUMENTS}) "
        f"AND related_document_id IN ({DOCUMENTS}) ORDER BY id",
        [],
    ),
    "calculator_rules": (
        f"SELECT * FROM public.calculator_rules WHERE legal_document_id IN ({DOCUMENTS}) "
        f"AND verified_version_id IN ({VERSIONS}) AND chunk_id IN ({CHUNKS}) AND status='active' "
        "ORDER BY id",
        ["created_by", "verified_by", "review_reason"],
    ),
    "alembic_version": ("SELECT * FROM public.alembic_version", []),
}


async def export(output: Path, container: str) -> dict:
    settings = get_settings()
    connection = await asyncpg.connect(**connection_options(settings.database_url))
    try:
        async with connection.transaction(isolation="repeatable_read", readonly=True):
            revision = await connection.fetchval("SELECT version_num FROM public.alembic_version")
            if revision != "0009":
                raise ValueError("Expected the prepared AI database at revision 0009")
            schema = subprocess.run(
                [
                    "docker",
                    "exec",
                    container,
                    "pg_dump",
                    "-U",
                    connection_options(settings.database_url)["user"],
                    "-d",
                    "ai",
                    "--schema-only",
                    "--no-owner",
                    "--no-privileges",
                    "--no-comments",
                ],
                capture_output=True,
                check=True,
            ).stdout
            if not schema.strip():
                raise ValueError("Database schema dump is empty")
            object_keys = list(
                await connection.fetch(
                    f"SELECT minio_key FROM public.legal_documents WHERE id IN ({DOCUMENTS}) "
                    f"UNION SELECT minio_key FROM public.legal_document_versions WHERE id IN ({VERSIONS})"
                )
            )
            object_keys = sorted({row["minio_key"] for row in object_keys})
            source_manifest = json.loads((Path(__file__).parents[1] / "deploy/corpus/manifest.json").read_text("utf-8"))
            available = {f"corpus/{sha[:16]}/{Path(name).name}" for name, sha in source_manifest["files"].items()}
            missing = set(object_keys) - available
            if missing:
                raise ValueError(f"{len(missing)} source objects are not present in the public corpus package")
            output.mkdir(parents=True, exist_ok=True)
            temporary = output / "ai.sql.gz.tmp"
            counts = {}
            with (
                temporary.open("wb") as stream,
                gzip.GzipFile(filename="ai.sql", mode="wb", fileobj=stream, mtime=0) as zipped,
            ):
                zipped.write(schema)
                zipped.write(b"\nBEGIN;\n")
                for table, (selection, omit) in SELECTIONS.items():
                    columns = await connection.fetch(
                        "SELECT column_name, is_generated FROM information_schema.columns "
                        "WHERE table_schema='public' AND table_name=$1 ORDER BY ordinal_position",
                        table,
                    )
                    generated = [row["column_name"] for row in columns if row["is_generated"] != "NEVER"]
                    names = [row["column_name"] for row in columns if row["is_generated"] == "NEVER"]
                    quoted = [f'"{name}"' for name in names]
                    projection = ",".join("x." + name for name in quoted)
                    prefix = f"INSERT INTO public.{table} ({','.join(quoted)}) SELECT {projection} FROM "
                    omit_sql = ",".join("'" + name + "'" for name in [*omit, *generated])
                    payload = f"to_jsonb(t) - ARRAY[{omit_sql}]::text[]" if omit_sql else "to_jsonb(t)"
                    query = f"SELECT quote_literal(({payload})::text) AS literal FROM ({selection}) t"
                    count = 0
                    async for row in connection.cursor(query):
                        statement = prefix + f"json_populate_record(NULL::public.{table}, {row['literal']}::json) x;\n"
                        zipped.write(statement.encode("utf-8"))
                        count += 1
                    counts[table] = count
                    if table == "legal_document_versions":
                        pointers = await connection.fetch(
                            "SELECT id::text, active_version_id::text FROM public.legal_documents "
                            f"WHERE id IN ({DOCUMENTS})"
                        )
                        for pointer in pointers:
                            statement = (
                                "UPDATE public.legal_documents SET active_version_id="
                                f"'{pointer['active_version_id']}' WHERE id='{pointer['id']}';\n"
                            )
                            zipped.write(statement.encode("utf-8"))
                zipped.write(b"COMMIT;\n")
            archive = output / "ai.sql.gz"
            temporary.replace(archive)
            models = list(
                await connection.fetch(
                    "SELECT DISTINCT embedding_model FROM public.legal_chunks "
                    f"WHERE id IN ({CHUNKS}) AND embedding IS NOT NULL"
                )
            )
            manifest = {
                "format": 1,
                "revision": revision,
                "counts": counts,
                "object_keys": object_keys,
                "embedding_models": sorted(row["embedding_model"] for row in models),
                "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            }
            manifest["embedded_clauses"] = await connection.fetchval(
                f"SELECT count(*) FROM public.legal_chunks WHERE id IN ({CHUNKS}) "
                "AND level='khoan' AND embedding IS NOT NULL"
            )
            manifest["vector_fingerprint"] = await connection.fetchval(
                "SELECT md5(string_agg(md5(id::text || embedding::text), '' ORDER BY id)) "
                f"FROM public.legal_chunks WHERE id IN ({CHUNKS}) AND embedding IS NOT NULL"
            )
            (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", "utf-8")
            return manifest
    finally:
        await connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", default="ai_service-postgres-1")
    parser.add_argument("--output", type=Path, default=Path(__file__).parents[1] / "deploy/database")
    arguments = parser.parse_args()
    result = asyncio.run(export(arguments.output, arguments.container))
    print(json.dumps({"revision": result["revision"], "counts": result["counts"]}, ensure_ascii=False))
