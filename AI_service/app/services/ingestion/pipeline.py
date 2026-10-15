"""Luồng 0: ingest one legal document (spec mục 4.2).

MinIO file -> extract -> clean -> structure -> chunk -> tag tax types -> embed children -> store
-> mark active / supersede replaced documents -> publish `legal_document.updated`.
"""

import json
import logging
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import tax_codes
from app.config import Settings, get_settings
from app.models.ai_tables import LegalChunk
from app.repositories import legal as legal_repo
from app.services.ingestion.chunk import ChunkDraft, chunk_articles
from app.services.ingestion.clean import clean_legal_text
from app.services.ingestion.extract import IngestionError, extract_text
from app.services.ingestion.structure import parse_structure
from app.services.llm_gateway import LLMError
from app.tracing import TraceContext

log = logging.getLogger(__name__)

TAG_SYSTEM = (
    "Bạn phân loại văn bản pháp luật thuế Việt Nam. Dựa vào tiêu đề và danh sách tiêu đề điều, "
    "trả về các mã mà văn bản điều chỉnh (có thể nhiều mã): "
    + "; ".join(f"{code} ({tax_codes.DESCRIPTIONS[code]})" for code in tax_codes.ALL_CODES)
    + ". Chỉ dùng OTHER khi không mã nào phù hợp. Chỉ trả về JSON theo schema."
)


class TagResult(BaseModel):
    tax_types: list[str]


class _Gateway(Protocol):
    async def structured_completion(self, task: str, system: str, user: str, schema: type[BaseModel], **kwargs): ...


class _Embedder(Protocol):
    model_name: str

    async def embed_batch(self, texts: list[str]) -> list[list[float]]: ...


Downloader = Callable[[str, Path], Awaitable[Path]]


@dataclass
class PreparedDocument:
    chunks: list[ChunkDraft]
    headings: list[str]
    text: str


def prepare_chunks(raw_text: str, min_tokens: int, max_tokens: int) -> PreparedDocument:
    text = clean_legal_text(raw_text)
    parsed = parse_structure(text)
    chunks = chunk_articles(parsed, min_tokens=min_tokens, max_tokens=max_tokens)
    return PreparedDocument(chunks=chunks, headings=[a.heading() for a in parsed.articles], text=text)


def guess_tax_types(text: str) -> list[str]:
    return tax_codes.guess_codes(text)


async def tag_tax_types(
    gateway: _Gateway | None, title: str, headings: list[str], trace: TraceContext | None = None
) -> list[str]:
    fallback = guess_tax_types(" ".join([title, *headings]))
    if gateway is None:
        return fallback
    user = f"Tiêu đề: {title}\nCác điều:\n" + "\n".join(headings[:40])
    try:
        result = await gateway.structured_completion(
            "tag_document", TAG_SYSTEM, user, TagResult, trace=trace, node_name="tag_tax_types", prompt_version="v1"
        )
    except LLMError as exc:
        log.warning("tax type tagging fell back to keywords: %s", exc)
        return fallback
    return tax_codes.normalize(result.tax_types) or fallback


class IngestionPipeline:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        embedder: _Embedder,
        gateway: _Gateway | None,
        downloader: Downloader,
        redis: Redis | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.embedder = embedder
        self.gateway = gateway
        self.downloader = downloader
        self.redis = redis
        self.settings = settings or get_settings()

    async def run(
        self,
        document_id: str,
        replaces: list[str] | None = None,
        trace: TraceContext | None = None,
        metadata: dict | None = None,
        tax_types: list[str] | None = None,
    ) -> dict:
        """Ingest one stored document. `tax_types` given (e.g. from the corpus catalog) skips LLM tagging."""
        async with self.session_factory() as session:
            document = await legal_repo.get_document(session, document_id)
            if document is None:
                raise IngestionError("document_not_found", f"legal document {document_id} does not exist")
            try:
                if metadata:
                    from datetime import date

                    for key, value in metadata.items():
                        if key in {"issued_date", "effective_from", "effective_to"} and isinstance(value, str):
                            value = date.fromisoformat(value)
                        if key in {
                            "document_number",
                            "title",
                            "document_type",
                            "issuer",
                            "issued_date",
                            "effective_from",
                            "effective_to",
                            "source_type",
                            "minio_key",
                            "uploaded_by",
                        }:
                            setattr(document, key, value)
                with tempfile.TemporaryDirectory() as tmp:
                    path = await self.downloader(document.minio_key, Path(tmp))
                    raw_text = extract_text(path)
                prepared = prepare_chunks(raw_text, self.settings.chunk_min_tokens, self.settings.chunk_max_tokens)
                children = [c for c in prepared.chunks if c.level == "khoan"]
                if not children:
                    raise IngestionError("empty_document", "no text could be chunked from the document")

                if tax_types is None:
                    tax_types = await tag_tax_types(self.gateway, document.title, prepared.headings, trace)
                vectors = await self.embedder.embed_batch([c.content for c in children])
                vector_by_key = {c.key: v for c, v in zip(children, vectors, strict=True)}

                rows = [
                    LegalChunk(
                        id=draft.key,
                        document_id=document.id,
                        parent_chunk_id=draft.parent_key,
                        structure_path=draft.structure_path,
                        level=draft.level,
                        order_no=draft.order_no,
                        content=draft.content,
                        token_count=draft.token_count,
                        tax_types=tax_types,
                        embedding=vector_by_key.get(draft.key),
                        embedding_model=self.embedder.model_name if draft.key in vector_by_key else None,
                        status="active",
                    )
                    for draft in prepared.chunks
                ]
                await legal_repo.replace_chunks(session, document.id, rows)
                document.status = "active"
                document.tax_types = tax_types
                document.chunk_count = len(children)
                document.error = None
                superseded = await legal_repo.supersede(session, document, replaces or [])
                await session.commit()
            except IngestionError as exc:
                await session.rollback()
                await self._mark_failed(document_id, exc.code)
                raise
            except Exception:
                await session.rollback()
                await self._mark_failed(document_id, "ingestion_failed")
                raise

        summary = {
            "document_id": document_id,
            "chunks": len(children),
            "articles": len(prepared.chunks) - len(children),
            "tax_types": tax_types,
            "superseded": superseded,
        }
        await self._publish(summary)
        return summary

    async def _mark_failed(self, document_id: str, code: str) -> None:
        async with self.session_factory() as session:
            document = await legal_repo.get_document(session, document_id)
            if document is not None:
                # A document that was already active keeps serving its previous chunks; only record the error.
                if document.status != "active":
                    document.status = "failed"
                document.error = code
                await session.commit()

    async def _publish(self, summary: dict) -> None:
        if self.redis is None:
            return
        try:
            await self.redis.xadd(
                self.settings.events_stream,
                {
                    "type": "legal_document.updated",
                    "document_id": summary["document_id"],
                    "superseded": json.dumps(summary["superseded"]),
                    "tax_types": json.dumps(summary["tax_types"]),
                },
            )
        except Exception:  # the document is already stored; a lost event only delays the tax re-scan
            log.exception("failed to publish legal_document.updated for %s", summary["document_id"])
