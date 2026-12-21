"""Read a file the reviewer is about to upload and suggest its metadata (domain/header.py). Nothing is stored.

A PDF is read page by page and only as far as needed: the header is on the first pages, the effective-date sentence
in the last article, before the appendices. A long gazette PDF is never read whole for a suggestion.
"""

import re
import tempfile
from pathlib import Path

from app.infrastructure.documents import MIN_PDF_TEXT_CHARS
from app.modules.ingestion.domain.header import ON_SIGNING, from_filename, from_text, headed_effect
from app.modules.ingestion.extract import SUPPORTED, IngestionError, extract_text

HEADER_PAGES = 3
MAX_PAGES = 120  # past this the effective date is left to the reviewer rather than reading a whole gazette
TAIL_PAGES = 2  # a consolidated text is authenticated (number, date) on its last page


def _effect_found(text: str) -> bool:
    """The effect clause under its heading, or "có hiệu lực từ ngày ký": reading can stop there."""
    flat = re.sub(r"\s+", " ", text)
    return bool(ON_SIGNING.search(flat) or headed_effect(flat))


def pdf_text(path: Path) -> str:
    """The first pages, then page by page until the effective-date sentence, plus the last pages."""
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        total = len(pdf.pages)
        pages: list[str] = []
        for index in range(min(total, MAX_PAGES)):
            pages.append(pdf.pages[index].extract_text() or "")
            if index + 1 >= HEADER_PAGES and _effect_found("\n".join(pages[-2:])):
                break
        if len("".join(pages[:HEADER_PAGES]).strip()) < MIN_PDF_TEXT_CHARS:
            raise IngestionError("scanned_pdf", "PDF has no text layer (scanned image); OCR is not supported")
        tail = [pdf.pages[i].extract_text() or "" for i in range(max(len(pages), total - TAIL_PAGES), total)]
    return "\n".join(pages + tail)


def _page_count(path: Path) -> int | None:
    import pdfplumber

    try:
        with pdfplumber.open(path) as pdf:
            return len(pdf.pages)
    except Exception:  # noqa: BLE001 - unreadable: the upload reports it
        return None


def inspect_document(filename: str | None, content: bytes, ocr_max_pages: int = 0) -> dict:
    """Suggested fields plus how they were found: `source` is "text", "filename" (scanned PDF or unreadable file:
    only what the file name carries) or "none"; `readable` False means the upload would fail as it is. A scan is
    readable when the vision model will transcribe it at staging (ocr_max_pages > 0 and the scan is not longer);
    it is not transcribed here, so choosing a file costs nothing."""
    suffix = Path(filename or "").suffix.lower()
    if suffix not in SUPPORTED:
        return {"fields": {}, "source": "none", "readable": False, "reason": "unsupported_format"}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"upload{suffix}"
        path.write_bytes(content)
        try:
            text = pdf_text(path) if suffix == ".pdf" else extract_text(path)
        except IngestionError as exc:
            fields = from_filename(filename)
            reason, readable = exc.code, False
            if exc.code == "scanned_pdf" and ocr_max_pages:
                pages = _page_count(path)
                readable = pages is not None and pages <= ocr_max_pages
                reason = "scanned_pdf" if readable else "too_many_scanned_pages"
            return {"fields": fields, "source": "filename" if fields else "none", "readable": readable,
                    "reason": reason}
        except Exception:  # noqa: BLE001 - a broken file: the reviewer fills the form, the upload reports the error
            fields = from_filename(filename)
            return {"fields": fields, "source": "filename" if fields else "none", "readable": False,
                    "reason": "unreadable"}
    named = from_filename(filename)
    fields = {**named, **from_text(text, named.get("document_number"))}
    return {"fields": fields, "source": "text" if fields else "none", "readable": True, "reason": None}

