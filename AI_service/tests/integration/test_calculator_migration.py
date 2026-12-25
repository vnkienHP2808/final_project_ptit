"""Migration 0009 (calculator_rules, calculator_rule_audit) on a throw-away database."""

import asyncio
import os
from pathlib import Path

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from tests.integration.conftest import TEST_DATABASE_URL

pytestmark = pytest.mark.integration

ROOT = Path(__file__).parents[2]
DB = "ai_calc_migration_test"
TABLES = ("calculator_rules", "calculator_rule_audit")


def raw(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://")


async def existing_tables(url: str) -> set[str]:
    conn = await asyncpg.connect(url)
    try:
        rows = await conn.fetch("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
        version = await conn.fetchval("SELECT version_num FROM alembic_version")
    finally:
        await conn.close()
    return {r["table_name"] for r in rows} | {f"version={version}"}


async def test_0009_creates_and_drops_the_calculator_tables() -> None:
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
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = f"{base}/{DB}"
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        url = raw(f"{base}/{DB}")
        await asyncio.to_thread(command.upgrade, config, "head")
        found = await existing_tables(url)
        # head moves on (0010-0011 user memory, 17/11): the downgrade below also walks through the later revisions
        head = ScriptDirectory.from_config(config).get_current_head()
        assert set(TABLES) <= found and f"version={head}" in found
        assert {"user_memories", "user_memory_settings", "answer_cases"} <= found

        await asyncio.to_thread(command.downgrade, config, "0008")
        found = await existing_tables(url)
        assert not set(TABLES) & found
        assert not {"user_memories", "user_memory_settings", "answer_cases"} & found
        assert "legal_admin_audit" in found and "version=0008" in found

        await asyncio.to_thread(command.upgrade, config, "head")
        assert set(TABLES) <= await existing_tables(url)
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous
        get_settings.cache_clear()
        cleanup = await asyncpg.connect(raw(base) + "/postgres")
        await cleanup.execute(f"DROP DATABASE IF EXISTS {DB}")
        await cleanup.close()
