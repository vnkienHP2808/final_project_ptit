from pathlib import Path

import pytest

from app.services.ingestion.chunk import chunk_articles, count_tokens
from app.services.ingestion.clean import clean_legal_text
from app.services.ingestion.extract import IngestionError, extract_text
from app.services.ingestion.structure import parse_structure

FIXTURES = Path(__file__).parent.parent / "fixtures"
SAMPLE = (FIXTURES / "sample_thong_tu.txt").read_text(encoding="utf-8")


# ----------------------------------------------------------------------------- clean


def test_clean_legal_text_normalizes_whitespace() -> None:
    assert clean_legal_text("Điều  1.\n\n\nNội dung") == "Điều 1.\n\nNội dung"


def test_clean_removes_page_numbers_and_joins_broken_lines() -> None:
    raw = "Điều 1. Phạm vi\nThông tư này hướng dẫn việc\náp dụng thuế.\n\n- 3 -\n\nĐiều 2. Đối tượng"
    cleaned = clean_legal_text(raw)
    assert "- 3 -" not in cleaned
    assert "hướng dẫn việc áp dụng thuế." in cleaned
    assert "Điều 2. Đối tượng" in cleaned.splitlines()


def test_clean_normalizes_to_nfc() -> None:
    decomposed = "Điều 1."  # ê followed by a combining grave accent
    assert clean_legal_text(decomposed) == "Điều 1."


# ----------------------------------------------------------------------------- structure


def test_parse_structure_finds_chapters_articles_clauses_points() -> None:
    doc = parse_structure(clean_legal_text(SAMPLE))

    assert [a.number for a in doc.articles] == ["1", "2", "3", "4", "5"]
    art3 = doc.articles[2]
    assert art3.title == "Thuế suất 0%"
    assert art3.chapter == "Chương II. THUẾ SUẤT"
    assert art3.section == "Mục 1. CÁC MỨC THUẾ SUẤT"
    assert [c.number for c in art3.clauses] == ["1", "2", "3"]
    assert [p.letter for p in art3.clauses[1].points] == ["a", "b", "c"]
    assert art3.clauses[1].points[2].text == "Dịch vụ cấp tín dụng."
    assert doc.articles[0].chapter == "Chương I. QUY ĐỊNH CHUNG"


def test_article_without_clauses_keeps_body() -> None:
    doc = parse_structure(clean_legal_text(SAMPLE))
    art1 = doc.articles[0]
    assert art1.clauses == []
    assert art1.body.startswith("Thông tư này hướng dẫn")


def test_document_without_articles_is_kept_as_plain_body() -> None:
    doc = parse_structure("Công văn trả lời về thuế.\nNội dung hướng dẫn chung.")
    assert doc.articles == []
    assert "Nội dung hướng dẫn chung." in doc.preamble


def test_article_full_text_reassembles_heading_clauses_and_points() -> None:
    doc = parse_structure(clean_legal_text(SAMPLE))
    text = doc.articles[2].full_text()
    assert text.startswith("Điều 3. Thuế suất 0%")
    assert "2. Các trường hợp không áp dụng" in text
    assert "b) Dịch vụ tái bảo hiểm ra nước ngoài;" in text


# ----------------------------------------------------------------------------- chunking


def test_chunks_have_parent_article_and_structure_paths() -> None:
    doc = parse_structure(clean_legal_text(SAMPLE))
    chunks = chunk_articles(doc, min_tokens=500, max_tokens=1000)

    parents = [c for c in chunks if c.level == "dieu"]
    children = [c for c in chunks if c.level == "khoan"]
    assert [p.structure_path for p in parents] == ["Điều 1", "Điều 2", "Điều 3", "Điều 4", "Điều 5"]
    assert all(c.parent_key for c in children)
    parent_keys = {p.key for p in parents}
    assert all(c.parent_key in parent_keys for c in children)
    # Small clauses of the same article are merged into one child (below the 500-token minimum).
    art3_children = [c for c in children if c.structure_path.startswith("Điều 3")]
    assert len(art3_children) == 1
    assert art3_children[0].structure_path == "Điều 3 > Khoản 1–3"
    # Every child carries the article heading for retrieval context.
    assert all(c.content.startswith("Điều ") for c in children)


def test_long_clause_is_split_by_points_then_respects_max_tokens() -> None:
    doc = parse_structure(clean_legal_text(SAMPLE))
    chunks = chunk_articles(doc, min_tokens=5, max_tokens=80)
    art3 = [c for c in chunks if c.level == "khoan" and c.structure_path.startswith("Điều 3")]
    paths = [c.structure_path for c in art3]
    assert "Điều 3 > Khoản 1" in paths
    assert any(p.startswith("Điều 3 > Khoản 2 > Điểm") for p in paths)
    assert all(c.token_count <= 80 for c in art3)


def test_sentence_split_when_single_unit_exceeds_max() -> None:
    long_body = " ".join(f"Câu thứ {i} nói về nghĩa vụ kê khai thuế giá trị gia tăng." for i in range(60))
    doc = parse_structure(f"Điều 7. Kê khai\n{long_body}")
    chunks = [c for c in chunk_articles(doc, min_tokens=50, max_tokens=120) if c.level == "khoan"]
    assert len(chunks) > 1
    assert all(c.token_count <= 120 for c in chunks)
    assert chunks[0].structure_path.startswith("Điều 7 (phần 1/")


def test_document_without_articles_is_chunked_as_full_text() -> None:
    doc = parse_structure("Công văn số 1/CV-TEST.\nDoanh nghiệp được khấu trừ thuế đầu vào khi có hóa đơn hợp lệ.")
    chunks = chunk_articles(doc, min_tokens=500, max_tokens=1000)
    assert len(chunks) == 1
    assert chunks[0].structure_path == "Toàn văn"
    assert chunks[0].parent_key is None


def test_count_tokens_is_positive() -> None:
    assert count_tokens("Thuế giá trị gia tăng") > 0


# ----------------------------------------------------------------------------- extraction


def test_extract_docx_reads_paragraphs_and_tables(tmp_path: Path) -> None:
    from docx import Document

    path = tmp_path / "sample.docx"
    document = Document()
    document.add_paragraph("Điều 1. Phạm vi")
    document.add_paragraph("1. Nội dung khoản một.")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Nước sạch"
    table.rows[0].cells[1].text = "5%"
    document.add_paragraph("Điều 2. Hiệu lực")
    document.save(path)

    text = extract_text(path)
    lines = text.splitlines()
    assert lines[0] == "Điều 1. Phạm vi"
    assert "Nước sạch | 5%" in lines
    assert lines.index("Nước sạch | 5%") < lines.index("Điều 2. Hiệu lực")


def test_extract_html_drops_scripts_and_navigation(tmp_path: Path) -> None:
    path = tmp_path / "law.html"
    path.write_text(
        "<html><head><script>var x=1;</script></head><body><nav>Menu</nav>"
        "<p>Điều 1. Phạm vi</p><p>1. Khoản một.</p></body></html>",
        encoding="utf-8",
    )
    text = extract_text(path)
    assert "var x" not in text and "Menu" not in text
    assert "Điều 1. Phạm vi" in text.splitlines()


def _minimal_pdf(text: str | None) -> bytes:
    """Hand-built single-page PDF; `None` produces a page without any text layer (like a scan)."""
    stream = b"" if text is None else f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def test_extract_pdf_text_layer(tmp_path: Path) -> None:
    path = tmp_path / "law.pdf"
    path.write_bytes(_minimal_pdf("Dieu 1. Pham vi dieu chinh"))
    assert "Dieu 1. Pham vi dieu chinh" in extract_text(path)


def test_scanned_pdf_without_text_layer_fails_explicitly(tmp_path: Path) -> None:
    path = tmp_path / "scan.pdf"
    path.write_bytes(_minimal_pdf(None))
    with pytest.raises(IngestionError) as exc:
        extract_text(path)
    assert exc.value.code == "scanned_pdf"


def test_unsupported_format_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "law.xlsx"
    path.write_bytes(b"x")
    with pytest.raises(IngestionError) as exc:
        extract_text(path)
    assert exc.value.code == "unsupported_format"
