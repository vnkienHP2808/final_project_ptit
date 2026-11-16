"""Every period-tax legal basis quote is in exactly one active passage at its path (spec 2026-11-16 §6).
Needs the prepared AI database; skipped when it is not reachable."""

import re
from datetime import date

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import get_settings
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.modules.calculators.domain.period_bases import BASES

pytestmark = pytest.mark.integration


def space(text: str) -> str:
    return re.sub(r"\s+", " ", text)


@pytest.mark.parametrize("key", sorted(BASES))
async def test_the_quote_is_in_the_pinned_passage(key):
    basis = BASES[key]
    engine = create_async_engine(get_settings().database_url)  # one per test: one event loop each
    try:
        passages = await PgVectorChunkRepository(async_sessionmaker(engine)).passages_by_path(
            {(basis.document_number, basis.structure_path)}, date(2026, 11, 16))
    except OSError as error:
        pytest.skip(f"AI database unavailable: {type(error).__name__}")
    finally:
        await engine.dispose()
    holding = [p for p in passages if space(basis.source_quote) in space(p.content)]
    assert len(holding) == 1, (key, len(passages))
