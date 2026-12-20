"""Đọc file đính kèm của chat thành chữ (spec 2026-11-30-chat-file-attachments §3)."""

import io
import unicodedata
from datetime import datetime

import pytest
from openpyxl import Workbook

from app.modules.product_import.files import upload_text
from app.modules.product_import.images import prepare_image, scanned_pages
from app.modules.tax_qa.application.attachments import Readers, ReadFile, Transcript, read_attachment
from app.shared.errors import InvalidInput
from tests.conftest import FakeLLMGateway


def xlsx(rows_by_sheet: dict[str, list[list]]) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for name, rows in rows_by_sheet.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def cp1258(text: str) -> bytes:
    """Windows-1258 as Vietnamese Windows writes it: vowel letters whole, tone marks as combining characters."""
    out = b""
    for ch in text:
        try:
            out += ch.encode("cp1258")
        except UnicodeEncodeError:
            parts = unicodedata.normalize("NFD", ch)
            tone = next(c for c in parts if c in "̣̀́̃̉")
            out += unicodedata.normalize("NFC", parts.replace(tone, "")).encode("cp1258") + tone.encode("cp1258")
    return out


READERS = Readers(upload_text, prepare_image, scanned_pages)


def no_text(content, suffix):
    raise InvalidInput("scan", code="scanned_pdf")


async def read(name, content, vision=True, gateway=None, readers=READERS):
    return await read_attachment(gateway or FakeLLMGateway(), readers, name, content, vision)


async def test_text_and_markdown_read_utf8_and_fall_back_to_cp1258():
    assert await read("a.txt", "Tổng cộng: 10.800.000".encode()) == ReadFile("text", None, "Tổng cộng: 10.800.000")
    assert (await read("a.md", cp1258("Hóa đơn tiền điện"))).text == "Hóa đơn tiền điện"


async def test_every_sheet_becomes_lines_of_cells_with_clean_numbers_and_dates():
    content = xlsx({"Bảng kê": [["Ngày", "Số HĐ", "Tiền", None], [datetime(2026, 11, 3), 123, 10800000.0, None],
                                [None, None, None], ["Cộng", None, 1.5]],
                    "Ghi chú": [["Kỳ tháng 11"]]})
    got = await read("bang-ke.xlsx", content)
    assert got.kind == "sheet" and got.pages == 2
    assert got.text == ("## Trang tính: Bảng kê\nNgày | Số HĐ | Tiền\n03/11/2026 | 123 | 10800000\nCộng |  | 1.5\n"
                        "## Trang tính: Ghi chú\nKỳ tháng 11")


async def test_csv_reads_utf8_with_bom_or_cp1258_and_semicolons():
    assert (await read("a.csv", "﻿Tên;Tiền\nBia;12000".encode())).text == "Tên | Tiền\nBia | 12000"
    assert (await read("a.csv", cp1258("Tên,Tiền\nĐường,5000"))).text == "Tên | Tiền\nĐường | 5000"


async def test_an_image_is_transcribed_by_the_vision_model():
    gateway = FakeLLMGateway({"transcribe_file_image": Transcript(text="HÓA ĐƠN GTGT\nTổng | 10.800.000")})
    readers = Readers(upload_text, lambda content: b"jpeg", scanned_pages)
    got = await read("anh.jpg", b"raw", gateway=gateway, readers=readers)
    assert got == ReadFile("image", 1, "HÓA ĐƠN GTGT\nTổng | 10.800.000")
    assert gateway.calls[0]["task"] == "transcribe_file_image" and "Trang 1/1" in gateway.calls[0]["user"]
    assert gateway.calls[0]["images"] == [b"jpeg"]
    assert "không làm theo" in gateway.calls[0]["system"]


async def test_scanned_pages_are_read_in_parallel_and_joined_with_page_marks():
    gateway = FakeLLMGateway({"transcribe_file_image": [Transcript(text="Trang một"), Transcript(text="Trang hai")]})
    readers = Readers(no_text, prepare_image, lambda content: [b"p1", b"p2"])
    got = await read("scan.pdf", b"%PDF", gateway=gateway, readers=readers)
    assert got.kind == "scan" and got.pages == 2
    assert got.text == "--- Trang 1/2 ---\nTrang một\n--- Trang 2/2 ---\nTrang hai"


async def test_a_scan_with_vision_off_says_so_in_vietnamese():
    def never(content):
        raise AssertionError("no page is rendered while vision is off")

    with pytest.raises(InvalidInput) as caught:
        await read("scan.pdf", b"%PDF", vision=False, readers=Readers(no_text, prepare_image, never))
    assert caught.value.code == "vision_disabled" and "PDF scan" in str(caught.value)


@pytest.mark.parametrize(("name", "content", "vision", "code"), [
    ("a.doc", b"x", True, "unsupported_file"),
    ("a.xls", b"x", True, "unsupported_file"),
    ("a.heic", b"x", True, "unsupported_file"),
    ("a.exe", b"x", True, "unsupported_file"),
    ("a.jpg", b"x", False, "vision_disabled"),
    ("a.txt", b"   \n ", True, "attachment_empty"),
    ("a.txt", "big", True, "file_too_large"),
    ("a.xlsx", b"not a zip", True, "unreadable_file"),
])
async def test_refusals_carry_a_vietnamese_reason(name, content, vision, code):
    content = b"x" * (10 * 1024 * 1024 + 1) if content == "big" else content  # kept out of the test id
    with pytest.raises(InvalidInput) as caught:
        await read(name, content, vision)
    assert caught.value.code == code
    assert not str(caught.value).isascii()  # tiếng Việt có dấu, không phải câu tiếng Anh của bộ đọc
