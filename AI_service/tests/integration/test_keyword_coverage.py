"""A frequent bookkeeping phrase must not erase the separate legal-action keyword lane."""

from datetime import date

import pytest

from app.config import Settings
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.models import LegalChunk, LegalDocument
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService

pytestmark = pytest.mark.integration


async def test_keyword_lanes_keep_a_rare_action_among_many_common_phrase_matches(session_factory):
    embedder = FakeEmbeddingService()
    vector = await embedder.embed_query("sổ kế toán")
    async with session_factory() as session:
        doc = LegalDocument(
            document_type="test",
            document_number="SYNTHETIC",
            title="Nguồn tổng hợp",
            minio_key="test.txt",
            effective_from=date(2020, 1, 1),
            status="active",
        )
        session.add(doc)
        await session.flush()
        for i in range(35):
            session.add(
                LegalChunk(
                    document_id=doc.id,
                    structure_path=f"Điều {i + 1}",
                    level="khoan",
                    content="sổ kế toán " * 20,
                    token_count=60,
                    tax_types=["OTHER"],
                    embedding=vector,
                    embedding_model=embedder.model_name,
                )
            )
        rare = LegalChunk(
            document_id=doc.id,
            structure_path="Điều 100",
            level="khoan",
            content="Ấn định thuế theo quy tắc tổng hợp.",
            token_count=10,
            tax_types=["OTHER"],
            embedding=[-v for v in vector],
            embedding_model=embedder.model_name,
        )
        session.add(rare)
        await session.commit()
        target = rare.id
    service = RetrievalService(session_factory, embedder, settings=Settings(_env_file=None, retrieve_top_k=20))
    rows = await service.hybrid_search(
        "sổ kế toán", ["sổ kế toán", "ấn định thuế"], on_date=date(2031, 1, 1), alt_query="hạch toán thông thường"
    )
    assert len(rows) == 20 and target in {c.chunk_id for c in rows}
    assert next(c for c in rows if c.chunk_id == target).score < 0  # lexical membership never fabricates cosine


async def test_article_preamble_is_the_first_valid_clause_not_a_future_or_expired_one(session_factory):
    when = date(2031, 1, 1)
    async with session_factory() as session:
        doc = LegalDocument(
            document_type="test",
            document_number="SYNTHETIC-PREAMBLE",
            title="Synthetic article",
            minio_key="test/preamble",
            status="active",
            effective_from=date(2030, 1, 1),
        )
        session.add(doc)
        await session.flush()
        parent = LegalChunk(
            document_id=doc.id,
            structure_path="Điều 8",
            level="dieu",
            content="Whole article",
            token_count=500,
            status="active",
        )
        session.add(parent)
        await session.flush()
        for order, dates, content in [
            (0, {"effective_to": when}, "Expired clause"),
            (1, {"effective_from": date(2032, 1, 1)}, "Future clause"),
            (2, {}, "General rule"),
            (3, {}, "Exception"),
        ]:
            session.add(
                LegalChunk(
                    document_id=doc.id,
                    parent_chunk_id=parent.id,
                    structure_path=f"Điều 8 > Khoản {order}",
                    level="khoan",
                    status="active",
                    content=content,
                    token_count=20,
                    order_no=order,
                    **dates,
                )
            )
        await session.commit()
        parent_id = parent.id
    result = await PgVectorChunkRepository(session_factory).article_preambles({parent_id}, when)
    assert result[parent_id].content == "General rule"
    assert result[parent_id].context_role == "article_preamble"
    assert await PgVectorChunkRepository(session_factory).article_preambles(set(), when) == {}
