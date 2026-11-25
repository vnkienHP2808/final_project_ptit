"""Migration 0008 on a throw-away database: legacy rows become published, active_version_id is backfilled."""

import asyncio
import os
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest
from alembic import command
from alembic.config import Config

from tests.integration.conftest import TEST_DATABASE_URL

pytestmark = pytest.mark.integration

ROOT = Path(__file__).parents[2]
DB = "ai_migration_0008_test"
DOC = (
    "INSERT INTO legal_documents (id, document_number, title, document_type, status, source_type, minio_key,"
    " tax_types, chunk_count, created_at, updated_at)"
    " VALUES ($1, $2, 'Văn bản', 'thong_tu', $3, 'legal', 'legal/x.docx', ARRAY['VAT'], 0, now(), now())"
)
VERSION = (
    "INSERT INTO legal_document_versions (id, document_id, version_no, minio_key) VALUES ($1, $2, $3, 'legal/x.docx')"
)
CHUNK = (
    "INSERT INTO legal_chunks (id, document_id, document_version_id, structure_path, level, order_no, content,"
    " token_count, tax_types, status, created_at)"
    " VALUES ($1, $2, $3, 'Điều 1', 'khoan', 0, 'Nội dung', 3, ARRAY['VAT'], $4, now())"
)


def raw(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://")


async def test_0008_marks_legacy_versions_published_and_backfills_the_active_version() -> None:
    base = TEST_DATABASE_URL.rsplit("/", 1)[0]
    try:
        admin = await asyncpg.connect(raw(base) + "/postgres", timeout=3)
    except (OSError, asyncpg.PostgresError, TimeoutError) as exc:
        pytest.skip(f"integration database unavailable: {exc}")
    await admin.execute(f"DROP DATABASE IF EXISTS {DB}")
    await admin.execute(f"CREATE DATABASE {DB}")
    await admin.close()

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    os.environ["DATABASE_URL"] = f"{base}/{DB}"
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        await asyncio.to_thread(command.upgrade, config, "0007")
        active_doc, draft_doc, gap_doc = uuid4(), uuid4(), uuid4()
        v1, v2, draft_v1 = uuid4(), uuid4(), uuid4()
        gap_v1, gap_v2 = uuid4(), uuid4()
        conn = await asyncpg.connect(raw(base) + f"/{DB}")
        await conn.execute(DOC, active_doc, "1/2026/TT", "active")
        await conn.execute(DOC, draft_doc, "2/2026/TT", "pending")
        await conn.execute(VERSION, v1, active_doc, 1)
        await conn.execute(VERSION, v2, active_doc, 2)
        await conn.execute(VERSION, draft_v1, draft_doc, 1)
        # highest version has no active chunks; the older one owns them
        await conn.execute(DOC, gap_doc, "3/2026/TT", "active")
        await conn.execute(VERSION, gap_v1, gap_doc, 1)
        await conn.execute(VERSION, gap_v2, gap_doc, 2)
        await conn.execute(CHUNK, uuid4(), gap_doc, gap_v1, "active")
        await conn.execute(CHUNK, uuid4(), gap_doc, gap_v2, "archived")
        await conn.execute(CHUNK, uuid4(), active_doc, v1, "archived")
        await conn.execute(CHUNK, uuid4(), active_doc, v2, "active")
        await conn.close()

        await asyncio.to_thread(command.upgrade, config, "0008")
        conn = await asyncpg.connect(raw(base) + f"/{DB}")
        rows = await conn.fetch("SELECT review_status FROM legal_document_versions")
        statuses = {row["review_status"] for row in rows}
        assert statuses == {"published"}
        active = {row["id"]: row["active_version_id"] for row in await conn.fetch(
            "SELECT id, active_version_id FROM legal_documents")}
        assert active == {active_doc: v2, draft_doc: None, gap_doc: gap_v1}
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute("UPDATE legal_documents SET status = 'bogus' WHERE id = $1", active_doc)
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute("UPDATE legal_chunks SET status = 'bogus'")
        await conn.execute(
            "INSERT INTO legal_document_versions (id, document_id, version_no, minio_key, review_status)"
            " VALUES ($1, $2, 2, 'legal/y.docx', 'in_review')", uuid4(), draft_doc)
        with pytest.raises(asyncpg.UniqueViolationError):
            await conn.execute(
                "INSERT INTO legal_document_versions (id, document_id, version_no, minio_key, review_status)"
                " VALUES ($1, $2, 3, 'legal/z.docx', 'ingesting')", uuid4(), draft_doc)
        await conn.execute("UPDATE legal_document_versions SET file_hash = 'h' WHERE id = $1", v1)
        with pytest.raises(asyncpg.UniqueViolationError):  # the same file twice, neither rejected nor failed
            await conn.execute("UPDATE legal_document_versions SET file_hash = 'h' WHERE id = $1", v2)
        await conn.close()

        await asyncio.to_thread(command.downgrade, config, "0007")
        conn = await asyncpg.connect(raw(base) + f"/{DB}")
        columns = {row["column_name"] for row in await conn.fetch(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'legal_document_versions'")}
        assert "review_status" not in columns and "file_hash" not in columns
        assert await conn.fetchval("SELECT to_regclass('legal_admin_audit')") is None
        await conn.close()
    finally:
        os.environ.pop("DATABASE_URL", None)
        get_settings.cache_clear()
