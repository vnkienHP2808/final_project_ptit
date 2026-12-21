"""Scanned legal PDFs (no text layer) read by the vision model when a reviewer's upload is staged (21/12/2026).

A PDF with text, DOCX and HTML never come here: extract.py reads them as before. A scan is drawn page by page
(infrastructure/page_images.render_pages: JPEG, long side 2,000 px, no metadata), each page transcribed verbatim
(`transcribe_legal_page` prompt), and the pages joined in order, so the rest of the pipeline (clean, structure, chunk,
embed) is the one every other file goes through. The model can misread a number or a date: the version stays a draft
and its report says the text was transcribed, for the reviewer to check against the scan before publishing.
"""

import asyncio

from pydantic import BaseModel, ConfigDict, Field

from app.infrastructure.page_images import render_pages
from app.modules.ingestion.extract import IngestionError
from app.prompts.registry import render_prompt
from app.shared.errors import InvalidInput, LLMError
from app.shared.tracing import TraceContext

TASK = "transcribe_legal_page"
PROMPT_VERSION = "v1"


class PageText(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=30_000)


def scanned_images(content: bytes, max_pages: int) -> list[bytes]:
    try:
        return render_pages(content, max_pages)
    except InvalidInput as exc:
        raise IngestionError(exc.code, str(exc)) from exc


async def transcribe_pages(gateway, images: list[bytes], concurrency: int,
                           trace: TraceContext | None = None) -> str:
    """Every page's text in page order. One failed page fails the whole document: a text with a hole would be
    chunked and published as if complete."""
    total = len(images)
    gate = asyncio.Semaphore(concurrency)

    async def page(index: int) -> str:
        system, user = render_prompt(TASK, PROMPT_VERSION, page=index + 1, total=total)
        async with gate:
            result = await gateway.structured_completion(TASK, system, user, PageText, trace=trace,
                                                         node_name=TASK, prompt_version=PROMPT_VERSION,
                                                         images=[images[index]])
        return result.text.strip()

    try:
        texts = await asyncio.gather(*(page(i) for i in range(total)))
    except LLMError as exc:
        raise IngestionError("ocr_failed", f"a scanned page could not be transcribed: {exc}") from exc
    if not any(texts):
        raise IngestionError("scanned_pdf", "the vision model found no text on the scanned pages")
    return "\n".join(texts)
