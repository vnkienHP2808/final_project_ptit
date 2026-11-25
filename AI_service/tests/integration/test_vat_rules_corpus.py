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


async def test_after_the_reduction_only_the_rates_and_the_exempt_goods_remain(corpus):
    targets = {(document, path) for document, path, _ in PINNED_RULES}
    found = await corpus.passages_by_path(targets, date(2027, 1, 1))
    assert {(p.document_number, p.structure_path) for p in found} == {("114/VBHN-VPQH", "Điều 9"),
                                                                       ("114/VBHN-VPQH", "Điều 5 > Khoản 1–5")}
    assert any("muối i-ốt" in p.content for p in found)


async def test_after_the_reduction_the_corpus_says_since_when_it_ended(corpus):
    # plan 2026-11-22 item 4: the date the VAT block names is the passage's own, not one written in code
    reduction = {(document, path) for document, path, role in PINNED_RULES if role == "reduction"}
    ended = await corpus.ended_passages(reduction, date(2027, 1, 15))
    assert {(p.document_number, p.structure_path) for p in ended} == reduction
    assert {str(p.effective_to) for p in ended} == {"2027-01-01"}
    assert await corpus.ended_passages(reduction, date(2026, 10, 26)) == []
