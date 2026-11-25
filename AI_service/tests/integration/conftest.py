"""Integration fixtures: a throw-away `ai_test` database on the docker-compose Postgres (port 5433).

Skipped automatically when the database is unreachable. Override with TEST_DATABASE_URL.
"""

import os

import asyncpg
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.models import Base

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "postgresql+asyncpg://ai_service:change-me@localhost:5433/ai_test")


async def _ensure_database(url: str) -> None:
    raw = url.replace("postgresql+asyncpg://", "postgresql://")
    base, _, name = raw.rpartition("/")
    admin = await asyncpg.connect(f"{base}/postgres", timeout=3)
    try:
        exists = await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name)
        if not exists:
            await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()


@pytest.fixture
async def engine():
    try:
        await _ensure_database(TEST_DATABASE_URL)
    except (OSError, asyncpg.PostgresError, TimeoutError) as exc:
        pytest.skip(f"integration database unavailable: {exc}")
    database = TEST_DATABASE_URL.rsplit("/", 1)[-1].split("?")[0]
    assert database.endswith("_test") or database.startswith("ai_test"), (
        f"refusing to drop tables in {database!r}: the integration database name must end with '_test'"
    )
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        # drop_all drops use_alter foreign keys without IF EXISTS, and a reused ai_test may predate the constraint:
        # remove the table that owns it first (CASCADE also drops the foreign keys pointing at it).
        await conn.execute(text("DROP TABLE IF EXISTS legal_documents CASCADE"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
def session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)
