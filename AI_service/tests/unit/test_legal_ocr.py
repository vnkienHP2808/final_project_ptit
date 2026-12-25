"""Scanned legal PDFs transcribed by the vision model at staging; text files keep the old path (ingestion/ocr.py)."""

import asyncio
import io
from pathlib import Path

import docx
import pypdfium2 as pdfium
import pytest

from app.config import Settings
from app.modules.ingestion.extract import IngestionError
from app.modules.ingestion.ocr import PageText, scanned_images, transcribe_pages
from app.modules.ingestion.pipeline import IngestionPipeline, ingest_report, prepare_chunks
from app.shared.errors import LLMError


def blank_pdf(pages: int) -> bytes:
    """A scan as the extractor sees it: pages without a text layer."""
    pdf = pdfium.PdfDocument.new()
    for _ in range(pages):
        pdf.new_page(595, 842)
    out = io.BytesIO()
    pdf.save(out)
    pdf.close()
    return out.getvalue()


class Gateway:
    def __init__(self, pages: dict[int, str] | None = None, fail_on: int | None = None) -> None:
        self.pages, self.fail_on, self.calls, self.running, self.peak = pages or {}, fail_on, [], 0, 0

    async def structured_completion(self, task, system, user, schema, **kwargs):
        self.calls.append({"task": task, "user": user, "schema": schema, "images": kwargs["images"]})
        self.running += 1
        self.peak = max(self.peak, self.running)
        await asyncio.sleep(0.01)
        self.running -= 1
        page = int(user.split("/")[0].split()[-1])
        if page == self.fail_on:
            raise LLMError("vision model down")
        return PageText(text=self.pages.get(page, ""))


PAGES = {1: "CHÍNH PHỦ\nSố: 441/2026/NĐ-CP\nNGHỊ ĐỊNH\nQuy định chi tiết\nĐiều 1. Phạm vi điều chỉnh\n"
            "1. Nghị định này quy định chi tiết.",
         2: "Điều 2. Hiệu lực thi hành\n1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2027."}


async def test_pages_are_transcribed_one_image_per_call_and_joined_in_order():
    gateway = Gateway(PAGES)
    images = [b"page-1", b"page-2", b"page-3"]
    text = await transcribe_pages(gateway, images, concurrency=2)
    assert text == PAGES[1] + "\n" + PAGES[2] + "\n"  # an empty page adds nothing but its line break
    assert {c["task"] for c in gateway.calls} == {"transcribe_legal_page"}
    assert sorted(c["images"][0] for c in gateway.calls) == images and all(len(c["images"]) == 1 for c in gateway.calls)
    assert any("Trang 2/3" in c["user"] for c in gateway.calls) and gateway.peak <= 2


async def test_one_failed_page_fails_the_document_rather_than_leaving_a_hole():
    with pytest.raises(IngestionError) as error:
        await transcribe_pages(Gateway(PAGES, fail_on=2), [b"1", b"2"], concurrency=4)
    assert error.value.code == "ocr_failed"


async def test_a_scan_with_no_text_at_all_stays_a_scanned_pdf_refusal():
    with pytest.raises(IngestionError) as error:
        await transcribe_pages(Gateway({}), [b"1"], concurrency=1)
    assert error.value.code == "scanned_pdf"


def test_a_scan_longer_than_the_limit_is_refused_before_any_call():
    assert len(scanned_images(blank_pdf(2), max_pages=2)) == 2
    with pytest.raises(IngestionError) as error:
        scanned_images(blank_pdf(3), max_pages=2)
    assert error.value.code == "too_many_scanned_pages"


def pipeline(gateway, **settings) -> IngestionPipeline:
    return IngestionPipeline(None, None, gateway, None, settings=Settings(_env_file=None, **settings))


async def test_a_scanned_pdf_goes_through_the_vision_model_and_the_usual_structure_parser(tmp_path: Path):
    path = tmp_path / "441_2026_ndcp.pdf"
    path.write_bytes(blank_pdf(2))
    gateway = Gateway(PAGES)
    text, pages = await pipeline(gateway)._read(path, None)
    assert pages == 2 and len(gateway.calls) == 2
    prepared = prepare_chunks(text, 500, 1000)
    assert prepared.headings == ["Điều 1. Phạm vi điều chỉnh", "Điều 2. Hiệu lực thi hành"]
    report = ingest_report(prepared, ["VAT"], pages)
    assert "ocr_transcribed:2" in report["warnings"]


async def test_a_file_with_text_never_calls_the_model(tmp_path: Path):
    document = docx.Document()
    document.add_paragraph("Điều 1. Phạm vi điều chỉnh")
    path = tmp_path / "vanban.docx"
    document.save(path)
    gateway = Gateway(PAGES)
    text, pages = await pipeline(gateway)._read(path, None)
    assert "Điều 1" in text and pages == 0 and gateway.calls == []


@pytest.mark.parametrize("settings", [{"legal_ocr_max_pages": 0}, {"model_vision": ""}])
async def test_transcription_turned_off_keeps_the_scanned_pdf_refusal(tmp_path: Path, settings):
    path = tmp_path / "scan.pdf"
    path.write_bytes(blank_pdf(1))
    gateway = Gateway(PAGES)
    with pytest.raises(IngestionError) as error:
        await pipeline(gateway, **settings)._read(path, None)
    assert error.value.code == "scanned_pdf" and gateway.calls == []
