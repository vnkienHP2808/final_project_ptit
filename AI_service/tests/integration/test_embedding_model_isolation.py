"""Vectors from different embedding models must never be compared; re-embedding switches the corpus over."""

from datetime import date

import pytest
from sqlalchemy import select

from app.config import Settings
from app.models.ai_tables import LegalChunk, LegalDocument
from app.services.reembed import reembed_corpus
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService
from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration


async def _chunks(session_factory, model: str, texts: list[str]) -> str:
    embedder = FakeEmbeddingService(model_name=model)
    async with session_factory() as session:
        document = LegalDocument(
            document_number=model, title=model, document_type="thong_tu", minio_key="x.docx", status="active"
        )
        session.add(document)
        await session.flush()
        for i, (text, vector) in enumerate(zip(texts, await embedder.embed_batch(texts), strict=True)):
            session.add(
                LegalChunk(
                    document_id=document.id,
                    structure_path=f"Điều {i}",
                    content=text,
                    token_count=10,
                    embedding=vector,
                    embedding_model=model,
                )
            )
        await session.commit()
        return document.id


async def test_pipeline_records_the_embedding_model(session_factory, tmp_path) -> None:
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    async with session_factory() as session:
        rows = (await session.execute(select(LegalChunk.level, LegalChunk.embedding_model))).all()
    assert {m for level, m in rows if level == "khoan"} == {"fake/embedding"}
    assert {m for level, m in rows if level == "dieu"} == {None}  # parents are not embedded


async def test_retrieval_only_uses_chunks_of_the_active_model(session_factory) -> None:
    await _chunks(session_factory, "model-a", ["thuế suất xuất khẩu A1", "thuế suất xuất khẩu A2"])
    await _chunks(session_factory, "model-b", ["thuế suất xuất khẩu B1"])
    service = RetrievalService(
        session_factory, FakeEmbeddingService(model_name="model-a"), settings=Settings(_env_file=None)
    )
    results = await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"], on_date=date.today())
    assert {r.document_number for r in results} == {"model-a"}


async def test_reembed_switches_every_child_chunk_to_the_new_model(session_factory) -> None:
    await _chunks(session_factory, "model-a", [f"nội dung {i}" for i in range(5)])
    new = FakeEmbeddingService(model_name="model-b", dim=1024)

    changed = await reembed_corpus(session_factory, new, batch_size=2)

    assert changed == 5
    async with session_factory() as session:
        assert set(await session.scalars(select(LegalChunk.embedding_model))) == {"model-b"}
    assert await reembed_corpus(session_factory, new, batch_size=2) == 0  # idempotent
