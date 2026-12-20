"""Lấy chữ từ file nhập sản phẩm (spec 2026-11-27-product-import §7, §10): file tạm xóa ngay, file hỏng có mã lỗi."""

from pathlib import Path

import pytest
from docx import Document

from app.modules.product_import import files, images
from app.modules.product_import.files import upload_text
from app.shared.errors import InvalidInput
from tests.unit.test_ingestion import _minimal_pdf
from tests.unit.test_product_import_images import scanned_pdf

# dài hơn MIN_PDF_TEXT_CHARS (20) để không bị coi là PDF scan
PDF_LINE = "Nuoc suoi Lavie chai 6000 dong"


def code_of(content: bytes, suffix: str) -> str:
    with pytest.raises(InvalidInput) as exc:
        upload_text(content, suffix)
    return exc.value.code


def docx_bytes(tmp_path: Path) -> bytes:
    document = Document()
    document.add_paragraph("BẢNG GIÁ THÁNG 11")
    table = document.add_table(rows=2, cols=3)
    for cell, text in zip(table.rows[0].cells, ["Tên hàng", "ĐVT", "Giá bán"], strict=True):
        cell.text = text
    for cell, text in zip(table.rows[1].cells, ["Nước suối", "chai", "6.000"], strict=True):
        cell.text = text
    path = tmp_path / "gia.docx"
    document.save(path)
    return path.read_bytes()


def test_txt_and_md_are_utf8_with_or_without_bom():
    assert upload_text("Nước suối 6.000đ".encode(), ".md") == "Nước suối 6.000đ"
    assert upload_text(bytes([0xEF, 0xBB, 0xBF]) + "Bánh quy".encode(), ".txt") == "Bánh quy"


def test_text_that_is_not_utf8_is_rejected():
    # "Đường" lưu bằng bảng mã Windows-1258 (Excel máy cũ): không phải UTF-8
    assert code_of(bytes([0xD0, 0xFD, 0xF2, 0x6E, 0x67]), ".txt") == "not_utf8"


def test_docx_keeps_paragraphs_and_table_rows(tmp_path):
    text = upload_text(docx_bytes(tmp_path), ".docx")
    assert "BẢNG GIÁ THÁNG 11" in text
    assert "Nước suối | chai | 6.000" in text


def test_pdf_text_layer_is_read():
    assert PDF_LINE in upload_text(_minimal_pdf(PDF_LINE), ".pdf")


def test_scanned_and_broken_files_get_codes():
    assert code_of(_minimal_pdf(None), ".pdf") == "scanned_pdf"
    assert code_of(b"%PDF-1.4 not really a pdf", ".pdf") == "unreadable_file"
    assert code_of(b"PK not a zip", ".docx") == "unreadable_file"


def test_limits_and_types(monkeypatch):
    assert code_of(b"x", ".doc") == "unsupported_format"
    assert code_of(b"x" * (files.MAX_BYTES + 1), ".txt") == "file_too_large"
    monkeypatch.setattr(files, "MAX_PDF_PAGES", 0)
    assert code_of(_minimal_pdf(PDF_LINE), ".pdf") == "too_many_pages"


def test_a_long_scanned_pdf_gets_the_scanned_page_limit_not_the_text_pdf_message(monkeypatch):
    # PDF scan dài hơn giới hạn PDF chữ (20 trang) trước đây nhận câu "quá 20 trang, dùng file Excel mẫu" của PDF chữ;
    # PDF scan 6–20 trang thì báo "quá 5 trang". Nay cùng là PDF scan thì cùng báo giới hạn trang scan
    monkeypatch.setattr(files, "MAX_PDF_PAGES", 2)
    monkeypatch.setattr(images, "MAX_SCAN_PAGES", 1)
    scan = scanned_pdf(3)
    with pytest.raises(InvalidInput) as exc:
        files.read_upload(scan, ".pdf", vision=True)
    assert exc.value.code == "too_many_scanned_pages"
    with pytest.raises(InvalidInput) as exc:
        files.read_upload(scan, ".pdf", vision=False)
    assert exc.value.code == "scanned_pdf"


def test_docx_that_unzips_too_large_is_rejected(tmp_path, monkeypatch):
    content = docx_bytes(tmp_path)
    monkeypatch.setattr(files, "MAX_DOCX_UNZIPPED_BYTES", 10)
    assert code_of(content, ".docx") == "file_too_large"


def test_temp_folder_is_removed_after_reading_and_after_errors(tmp_path, monkeypatch):
    made: list[Path] = []
    real = files.tempfile.TemporaryDirectory

    def spy(*args, **kwargs):
        folder = real(*args, dir=tmp_path, **kwargs)
        made.append(Path(folder.name))
        return folder

    monkeypatch.setattr(files.tempfile, "TemporaryDirectory", spy)
    upload_text(_minimal_pdf(PDF_LINE), ".pdf")
    code_of(_minimal_pdf(None), ".pdf")
    assert len(made) == 2
    assert not any(folder.exists() for folder in made)


def test_docx_table_keeps_empty_and_repeated_cells_so_price_columns_do_not_shift(tmp_path):
    # review Đợt 3: bảng giá chỉ có giá bán thì ô Giá nhập trống; bỏ ô trống làm giá bán lệch sang cột Giá nhập
    document = Document()
    table = document.add_table(rows=4, cols=4)
    table.cell(0, 0).merge(table.cell(0, 3)).text = "BẢNG GIÁ"  # ô gộp chỉ hiện một lần
    for row, values in zip(table.rows[1:], [["Tên hàng", "ĐVT", "Giá nhập", "Giá bán"],
                                            ["Nước suối", "chai", "", "6.000"],
                                            ["Bánh quy", "gói", "5.000", "5.000"]], strict=True):
        for cell, value in zip(row.cells, values, strict=True):
            cell.text = value
    path = tmp_path / "gia.docx"
    document.save(str(path))

    text = upload_text(path.read_bytes(), ".docx")

    assert text.splitlines() == ["BẢNG GIÁ", "Tên hàng | ĐVT | Giá nhập | Giá bán", "Nước suối | chai |  | 6.000",
                                 "Bánh quy | gói | 5.000 | 5.000"]
