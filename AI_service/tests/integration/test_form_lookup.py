from datetime import date

from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.models import LegalChunk, LegalDocument
from app.modules.tax_qa.domain.forms import form_lookup


async def test_forms_without_embeddings_use_the_same_validity_and_explicit_regime_filters(session_factory):
    async with session_factory() as db:
        for number, starts in [
            ("99/2025/TT-BTC", date(2026, 1, 1)),
            ("133/2016/TT-BTC", date(2016, 1, 1)),
            ("FUTURE", date(2031, 1, 1)),
        ]:
            doc = LegalDocument(
                document_number=number,
                title="Synthetic form source",
                document_type="thong_tu",
                minio_key="test/" + number,
                status="active",
                effective_from=starts,
            )
            db.add(doc)
            await db.flush()
            db.add(
                LegalChunk(
                    document_id=doc.id,
                    structure_path="Phụ lục I",
                    level="bieu_mau",
                    content="PHIẾU NHẬP KHO\nMẫu số 01 - VT\nHướng dẫn mẫu thử nghiệm.",
                    token_count=20,
                    status="active",
                    effective_from=starts,
                )
            )
        await db.commit()
    repo = PgVectorChunkRepository(session_factory)
    rows = await repo.form_search(form_lookup("Mẫu 01-VT theo TT133", []), date(2026, 10, 26))
    assert len(rows) == 1 and rows[0].document_number == "133/2016/TT-BTC"
    assert rows[0].context_role == "form" and rows[0].effective_from == "2016-01-01"
    rows = await repo.form_search(form_lookup("Phiếu nhập kho", []), date(2025, 12, 31))
    assert {r.document_number for r in rows} == {"133/2016/TT-BTC"}
