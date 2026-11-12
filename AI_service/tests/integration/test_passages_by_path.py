"""Passages read by (document, structure path) at any level, date-filtered (spec 2026-11-02 §3)."""

from datetime import date

import pytest

from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.models import LegalChunk, LegalDocument

pytestmark = pytest.mark.integration
WHEN = date(2031, 7, 1)


async def seed(session_factory):
    async with session_factory() as session:
        current = LegalDocument(document_number="PIN-SYNTHETIC", title="Synthetic rules", document_type="nghi_dinh",
                                minio_key="test/pin", status="active", effective_from=date(2030, 1, 1))
        expired = LegalDocument(document_number="PIN-EXPIRED", title="Expired rules", document_type="nghi_dinh",
                                minio_key="test/pin-old", status="active", effective_from=date(2029, 1, 1),
                                effective_to=date(2030, 1, 1))
        session.add_all([current, expired])
        await session.flush()
        session.add_all([
            LegalChunk(document_id=current.id, structure_path="Điều 1 > Khoản 1–2", content="Điều 1. Giảm thuế",
                       token_count=10, level="khoan", status="active"),
            LegalChunk(document_id=current.id, structure_path="Phụ lục II (phần 1/3)", content="Phụ lục II. Bia",
                       token_count=10, level="khoan", status="active"),
            LegalChunk(document_id=expired.id, structure_path="Điều 1 > Khoản 1–2", content="Đã hết hiệu lực",
                       token_count=10, level="khoan", status="active"),
        ])
        await session.commit()


async def test_reads_khoan_and_annex_passages_and_skips_expired_ones(session_factory):
    await seed(session_factory)
    repo = PgVectorChunkRepository(session_factory)
    found = await repo.passages_by_path({("PIN-SYNTHETIC", "Điều 1 > Khoản 1–2"),
                                         ("PIN-SYNTHETIC", "Phụ lục II (phần 1/3)"),
                                         ("PIN-EXPIRED", "Điều 1 > Khoản 1–2")}, WHEN)
    assert sorted((p.document_number, p.structure_path) for p in found) == [
        ("PIN-SYNTHETIC", "Phụ lục II (phần 1/3)"), ("PIN-SYNTHETIC", "Điều 1 > Khoản 1–2")]
    assert {p.context_role for p in found} == {"pinned"}
