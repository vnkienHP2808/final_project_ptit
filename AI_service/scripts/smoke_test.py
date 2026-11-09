"""Smoke test with REAL models through OpenRouter (costs a few cents).

Runs in-process against the AI database configured in .env (`alembic upgrade head` first):
1. checks the embedding dimension the provider actually returns for dimensions=1024;
2. ingests the fictional sample Thông tư (tests/fixtures/sample_thong_tu.txt) as a new document;
3. asks three questions through the tax Q&A graph and checks every citation points at a stored chunk.

Usage: uv run python scripts/smoke_test.py
"""

import asyncio
import shutil
import sys
import tempfile
import time
from datetime import date
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.db import get_session_factory  # noqa: E402
from app.graphs.tax_qa.nodes import TaxQADeps  # noqa: E402
from app.models.ai_tables import LegalChunk, LegalDocument  # noqa: E402
from app.redis_client import get_redis  # noqa: E402
from app.services.chat import ChatService  # noqa: E402
from app.services.embedding import EmbeddingService  # noqa: E402
from app.services.ingestion.pipeline import IngestionPipeline  # noqa: E402
from app.services.llm_gateway import LLMGateway, make_client  # noqa: E402
from app.services.reranker import get_reranker  # noqa: E402
from app.services.retrieval import RetrievalService  # noqa: E402

QUESTIONS = [
    "Hàng hóa xuất khẩu áp dụng thuế suất GTGT bao nhiêu và cần điều kiện gì?",
    "Dịch vụ cấp tín dụng có được áp dụng thuế suất 0% không?",
    "Mức phạt chậm nộp tờ khai thuế thu nhập cá nhân là bao nhiêu?",
]


def make_docx(target: Path) -> Path:
    from docx import Document

    document = Document()
    for line in (ROOT / "tests/fixtures/sample_thong_tu.txt").read_text(encoding="utf-8").splitlines():
        document.add_paragraph(line)
    document.save(target)
    return target


async def main() -> int:
    settings = get_settings()
    if not settings.openrouter_api_key:
        print("OPENROUTER_API_KEY is not set (put it in .env). Aborting before any paid call.")
        return 2

    session_factory = get_session_factory()
    redis = get_redis()
    embedder = EmbeddingService(settings, redis=redis)

    if settings.embedding_provider == "openrouter":
        raw = await make_client(settings).embeddings.create(
            model=settings.model_embedding, input=["kiểm tra số chiều"], dimensions=settings.embedding_dim
        )
        returned = len(raw.data[0].embedding)
        note = "OK" if returned == settings.embedding_dim else "will be truncated to 1024 (Matryoshka)"
        print(f"[1] embedding dimension returned by {settings.model_embedding}: {returned} -> {note}")
    else:
        probe = EmbeddingService(settings)  # no cache, so the timings are real
        started = time.perf_counter()
        first = await probe.embed_query("kiểm tra số chiều")
        load_s = time.perf_counter() - started
        started = time.perf_counter()
        await probe.embed_query("Hàng hóa xuất khẩu áp dụng thuế suất bao nhiêu?")
        query_ms = (time.perf_counter() - started) * 1000
        print(
            f"[1] local {embedder.model_name}: {len(first)} dims, first call (incl. model load) {load_s:.1f}s, "
            f"one query {query_ms:.0f} ms"
        )
    gateway = LLMGateway(settings)

    with tempfile.TemporaryDirectory() as tmp:
        source = make_docx(Path(tmp) / "smoke.docx")

        async def local_download(key: str, dest: Path) -> Path:
            target = dest / Path(key).name
            shutil.copy(source, target)
            return target

        async with session_factory() as session:
            document = LegalDocument(
                document_number=f"99/2099/TT-TEST-{uuid4().hex[:6]}",
                title="Thông tư mẫu hướng dẫn thuế giá trị gia tăng (smoke test)",
                document_type="thong_tu",
                minio_key="smoke/smoke.docx",
                effective_from=date(2026, 1, 1),
            )
            session.add(document)
            await session.commit()
        pipeline = IngestionPipeline(session_factory, embedder, gateway, local_download, redis, settings)
        summary = await pipeline.run(document.id)
        print(f"[2] ingested {document.document_number}: {summary}")

    retrieval = RetrievalService(session_factory, embedder, get_reranker(settings), settings)
    chat = ChatService(session_factory, TaxQADeps(gateway=gateway, retrieval=retrieval, settings=settings))
    failures = 0
    for index, question in enumerate(QUESTIONS, start=1):
        result = await chat.ask(f"smoke-{uuid4().hex[:8]}", question, {"tax_method": "khấu trừ"}, "smoke")
        print(
            f"\n[3.{index}] {question}\n  intent={result['intent']} confidence={result['confidence']}"
            f" needs_expert={result['needs_expert']}"
        )
        print(f"  answer: {result['answer'][:400]}")
        if result.get("clarification"):
            print(f"  clarification: {result['clarification']}")
        async with session_factory() as session:
            for citation in result["citations"]:
                exists = await session.get(LegalChunk, citation["chunk_id"]) is not None
                failures += not exists
                print(f"  cite {citation['document_number']} {citation['structure_path']} stored={exists}")
    print("\nSMOKE TEST", "PASSED" if failures == 0 else f"FAILED ({failures} dangling citations)")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
