"""The pinned VAT rule paths exist in the real corpus (spec 2026-11-02 §9: paths can change on re-ingestion).

Read-only. Runs only with CORPUS_DATABASE_URL pointing at the ingested corpus database (the throw-away ai_test
database has synthetic documents only); skipped otherwise."""

import os
from datetime import date

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.modules.tax_qa.domain.vat_rules import PINNED_RULES

pytestmark = pytest.mark.integration
CORPUS_DATABASE_URL = os.getenv("CORPUS_DATABASE_URL")


@pytest.fixture
async def corpus():
    if not CORPUS_DATABASE_URL:
        pytest.skip("CORPUS_DATABASE_URL not set")
    engine = create_async_engine(CORPUS_DATABASE_URL, poolclass=NullPool)
    yield PgVectorChunkRepository(async_sessionmaker(engine, expire_on_commit=False))
    await engine.dispose()


async def test_every_pinned_rule_is_in_the_corpus_during_the_reduction(corpus):
    targets = {(document, path) for document, path, _ in PINNED_RULES}
    found = await corpus.passages_by_path(targets, date(2026, 10, 26))
    assert {(p.document_number, p.structure_path) for p in found} == targets
    assert sum(p.token_count for p in found) <= 6000  # fits the default pinning budget


async def test_after_the_reduction_only_the_rates_remain(corpus):
    targets = {(document, path) for document, path, _ in PINNED_RULES}
    found = await corpus.passages_by_path(targets, date(2027, 1, 1))
    assert {(p.document_number, p.structure_path) for p in found} == {("114/VBHN-VPQH", "Điều 9")}
