"""Luồng 0: ingest one legal document (spec mục 4.2).

MinIO file -> extract -> clean -> structure -> chunk -> tag tax types -> embed children -> store
-> mark active / supersede replaced documents -> publish `legal_document.updated`.

A reviewer's upload that is a scanned PDF (no text layer) is transcribed by the vision model first (ocr.py, 21/12/2026);
every other file is extracted as before.
"""

import logging
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from app import tax_codes
from app.config import Settings, get_settings
from app.modules.ingestion.domain.chunk import ChunkDraft, chunk_articles
from app.modules.ingestion.domain.clean import clean_legal_text
from app.modules.ingestion.domain.outline import build_outline
from app.modules.ingestion.domain.structure import parse_structure
from app.modules.ingestion.extract import IngestionError, extract_text
from app.modules.ingestion.ocr import scanned_images, transcribe_pages
from app.modules.ingestion.ports import EventPublisher, UnitOfWorkFactory
from app.shared.errors import LLMError
from app.shared.tracing import TraceContext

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
    outline: dict = field(default_factory=dict)  # preamble and Chương/Mục for the reading view


def prepare_chunks(raw_text: str, min_tokens: int, max_tokens: int) -> PreparedDocument:
    text = clean_legal_text(raw_text)
    parsed = parse_structure(text)
    chunks = chunk_articles(parsed, min_tokens=min_tokens, max_tokens=max_tokens)
    return PreparedDocument(chunks=chunks, headings=[a.heading() for a in parsed.articles], text=text,
                            outline=build_outline(parsed))


def ingest_report(prepared: PreparedDocument, tax_types: list[str], ocr_pages: int = 0) -> dict:
    """What the reviewer checks before publishing (spec 4.2 ingest_report)."""
    parents = [c for c in prepared.chunks if c.level == "dieu"]
    articles = sum(1 for c in parents if c.structure_path.startswith("Điều "))
    children = [c for c in prepared.chunks if c.level == "khoan"]
    warnings = []
    if ocr_pages:
        warnings.append(f"ocr_transcribed:{ocr_pages}")  # read from images: numbers and dates need checking
    if not articles:
        warnings.append("no_article_structure")
    split = sum(1 for c in prepared.chunks if "(phần " in c.structure_path)
    if split:
        warnings.append(f"split_oversized_units:{split}")
    return {
        "articles": articles,
        "appendices": len(parents) - articles,
        "clauses": sum(1 for c in children if " > Khoản " in c.structure_path),
        "forms": sum(1 for c in prepared.chunks if c.level == "bieu_mau"),
        "chunks": len(children),
        "tax_types": list(tax_types),
        "warnings": warnings,
    }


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
        uow_factory: UnitOfWorkFactory,
        embedder: _Embedder,
        gateway: _Gateway | None,
        downloader: Downloader,
        publisher: EventPublisher | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.uow_factory = uow_factory
        self.embedder = embedder
        self.gateway = gateway
        self.downloader = downloader
        self.publisher = publisher
        self.settings = settings or get_settings()

    async def run(
        self,
        document_id: str,
        replaces: list[str] | None = None,
        trace: TraceContext | None = None,
        metadata: dict | None = None,
        tax_types: list[str] | None = None,
        *,
        mode: str = "publish",
        version_id: str | None = None,
    ) -> dict:
        """Ingest one stored document. `tax_types` given (e.g. from the corpus catalog) skips LLM tagging.

        mode="publish" (CLI catalog, legacy jobs): searchable as soon as it commits. mode="stage": the reviewer's
        draft `version_id` is chunked and embedded as `staged`; it reaches chat only when the reviewer publishes it.
        """
        if mode == "stage":
            return await self._stage(document_id, version_id, trace, tax_types)
        if mode != "publish":
            raise ValueError(f"Unknown ingestion mode: {mode}")
        async with self.uow_factory() as uow:
            document = await uow.get(document_id)
            if document is None:
                raise IngestionError("document_not_found", f"legal document {document_id} does not exist")
            try:
                if metadata:
                    document = await uow.apply_metadata(document_id, metadata)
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

                await uow.replace_chunks(
                    document.id, prepared.chunks, tax_types, vector_by_key, self.embedder.model_name,
                    outline=prepared.outline,
                )
                await uow.activate(document.id, tax_types, len(children))
                superseded = await uow.supersede(document.id, replaces or [])
                await uow.commit()
            except IngestionError as exc:
                await uow.rollback()
                await self._mark_failed(document_id, exc.code)
                raise
            except Exception:
                await uow.rollback()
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
        async with self.uow_factory() as uow:
            await uow.mark_failed(document_id, code)
            await uow.commit()

    async def _stage(self, document_id: str, version_id: str | None, trace, tax_types) -> dict:
        if not version_id:
            raise IngestionError("version_required", "stage mode needs a version_id")
        async with self.uow_factory() as uow:
            version = await uow.get_version(version_id)
            if version is None or version.document_id != document_id:
                raise IngestionError("version_not_found", f"version {version_id} of {document_id} does not exist")
            if version.review_status != "ingesting":
                # A redelivered job after the version was staged, failed or rejected: nothing to redo.
                return {"document_id": document_id, "version_id": version_id, "skipped": version.review_status}
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    path = await self.downloader(version.minio_key, Path(tmp))
                    raw_text, ocr_pages = await self._read(path, trace)
                prepared = prepare_chunks(raw_text, self.settings.chunk_min_tokens, self.settings.chunk_max_tokens)
                children = [c for c in prepared.chunks if c.level == "khoan"]
                if not children:
                    raise IngestionError("empty_document", "no text could be chunked from the document")
                if tax_types is None and version.metadata.get("tax_types"):
                    tax_types = list(version.metadata["tax_types"])
                if tax_types is None:
                    tax_types = await tag_tax_types(
                        self.gateway, version.metadata.get("title", ""), prepared.headings, trace
                    )
                vectors = await self.embedder.embed_batch([c.content for c in children])
                vector_by_key = {c.key: v for c, v in zip(children, vectors, strict=True)}
                staged = await uow.stage_chunks(
                    version_id, document_id, prepared.chunks, tax_types, vector_by_key, self.embedder.model_name
                )
                report = ingest_report(prepared, tax_types, ocr_pages)
                if not staged or not await uow.finish_staging(version_id, report, outline=prepared.outline):
                    # Rejected or failed (stale rule) while this job was running: leave it so.
                    await uow.rollback()
                    now = await uow.get_version(version_id)
                    return {"document_id": document_id, "version_id": version_id,
                            "skipped": now.review_status if now else "deleted"}
                await uow.commit()
            except IngestionError as exc:
                await uow.rollback()
                await self._mark_version_failed(version_id, exc.code)
                raise
            except Exception:
                await uow.rollback()
                await self._mark_version_failed(version_id, "ingestion_failed")
                raise
        return {"document_id": document_id, "version_id": version_id, "mode": "stage", **report}

    async def _read(self, path: Path, trace: TraceContext | None) -> tuple[str, int]:
        """(text, pages transcribed). Text files as before; a scanned PDF through the vision model when it is
        configured and the scan is within legal_ocr_max_pages, else the scanned_pdf refusal stands."""
        try:
            return extract_text(path), 0
        except IngestionError as exc:
            limit = self.settings.legal_ocr_max_pages
            if exc.code != "scanned_pdf" or not limit or self.gateway is None or not self.settings.model_vision:
                raise
        images = scanned_images(path.read_bytes(), limit)
        text = await transcribe_pages(self.gateway, images, self.settings.legal_ocr_concurrency, trace)
        return text, len(images)

    async def _mark_version_failed(self, version_id: str, code: str) -> None:
        async with self.uow_factory() as uow:
            await uow.mark_version_failed(version_id, code)
            await uow.commit()

    async def _publish(self, summary: dict) -> None:
        if self.publisher is not None:
            await self.publisher.publish(summary)
