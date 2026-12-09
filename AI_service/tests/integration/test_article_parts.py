"""read_article's reads (spec 2026-11-18-agent-tools): an article with the passages under it, and the documents in force
by title, both date-filtered."""

from datetime import date

import pytest
from sqlalchemy import select

from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.models import LegalChunk, LegalDocument

pytestmark = pytest.mark.integration
WHEN = date(2031, 7, 1)


async def seed(session_factory):
    async with session_factory() as session:
        current = LegalDocument(document_number="ART-SYNTHETIC", title="Luật mẫu (văn bản hợp nhất)",
                                document_type="van_ban_hop_nhat", minio_key="test/art", status="active",
                                effective_from=date(2030, 1, 1))
        expired = LegalDocument(document_number="ART-EXPIRED", title="Luật mẫu", document_type="luat",
                                minio_key="test/art-old", status="active", effective_from=date(2029, 1, 1),
                                effective_to=date(2030, 1, 1))
        session.add_all([current, expired])
        await session.flush()
        session.add_all([
            LegalChunk(document_id=current.id, structure_path="Điều 9", content="Điều 9. Chi phí", token_count=30,
                       level="dieu", status="active", order_no=1),
            LegalChunk(document_id=current.id, structure_path="Điều 9 > Khoản 1", content="1. Được trừ",
                       token_count=10, level="khoan", status="active", order_no=2),
            LegalChunk(document_id=current.id, structure_path="Điều 9 > Khoản 2–3", content="2. Không được trừ",
                       token_count=10, level="khoan", status="active", order_no=3),
            LegalChunk(document_id=current.id, structure_path="Điều 90", content="Điều 90. Khác", token_count=10,
                       level="dieu", status="active", order_no=4),
            LegalChunk(document_id=expired.id, structure_path="Điều 9", content="Đã hết hiệu lực", token_count=10,
                       level="dieu", status="active", order_no=1),
        ])
        await session.commit()


async def test_an_article_comes_with_its_clauses_but_not_a_longer_number(session_factory):
    await seed(session_factory)
    repo = PgVectorChunkRepository(session_factory)
    found = await repo.article_parts("ART-SYNTHETIC", "Điều 9", WHEN)
    assert [p.structure_path for p in found] == ["Điều 9", "Điều 9 > Khoản 1", "Điều 9 > Khoản 2–3"]
    assert await repo.article_parts("ART-EXPIRED", "Điều 9", WHEN) == []


async def test_only_documents_in_force_are_listed(session_factory):
    await seed(session_factory)
    numbers = {number for number, _, _ in await PgVectorChunkRepository(session_factory).documents_in_force(WHEN)}
    assert "ART-SYNTHETIC" in numbers and "ART-EXPIRED" not in numbers


async def test_passages_by_id_keep_the_order_asked_and_only_what_is_in_force(session_factory):
    """The passages an expert case cited (CASE_STORE_20261127), re-checked in force on the turn's date."""
    await seed(session_factory)
    repo = PgVectorChunkRepository(session_factory)
    async with session_factory() as session:
        rows = (await session.execute(select(LegalChunk.id, LegalChunk.structure_path, LegalDocument.document_number)
                                      .join(LegalDocument))).all()
    ids = {(number, path): i for i, path, number in rows}
    clause, article = ids[("ART-SYNTHETIC", "Điều 9 > Khoản 1")], ids[("ART-SYNTHETIC", "Điều 9")]
    expired = ids[("ART-EXPIRED", "Điều 9")]
    found = await repo.passages_by_id([clause, expired, article, clause], WHEN)
    assert [p.chunk_id for p in found] == [clause, article]
    assert await repo.passages_by_id([], WHEN) == []
