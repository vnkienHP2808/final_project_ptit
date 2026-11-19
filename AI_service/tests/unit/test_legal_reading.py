"""Reading view of a legal document (spec 2026-11-19-legal-reader): outline kept at ingestion, the page assembled
from article chunks."""

from datetime import date

from app.modules.ingestion.domain.chunk import chunk_articles
from app.modules.ingestion.domain.outline import build_outline
from app.modules.ingestion.domain.reading import (
    amended_by,
    appendix_items,
    document_numbers,
    focus_span,
    reading_blocks,
    trim_preamble,
)
from app.modules.ingestion.domain.structure import parse_structure

DECREE = """CHÍNH PHỦ
Số: 12/2026/NĐ-CP
CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc
Hà Nội, ngày 5 tháng 1 năm 2026
NGHỊ ĐỊNH
QUY ĐỊNH CHI TIẾT MỘT SỐ ĐIỀU
Căn cứ Luật Tổ chức Chính phủ ngày 18 tháng 02 năm 2025;
Căn cứ Nghị định số 126/2020/NĐ-CP;
Chính phủ ban hành Nghị định quy định chi tiết.
Chương I
QUY ĐỊNH CHUNG
Điều 1. Phạm vi điều chỉnh
Nghị định này quy định chi tiết khoản 2 Điều 3 Nghị định này.
Điều 2. Đối tượng áp dụng
1. Doanh nghiệp.
2. Cơ quan thuế.
Chương II
QUY ĐỊNH CỤ THỂ
Mục 1. KÊ KHAI
Điều 3. Kê khai
1. Người nộp thuế kê khai theo tháng.
2. Người nộp thuế kê khai theo quý.
"""


def parsed():
    return parse_structure(DECREE)


def test_the_outline_keeps_the_preamble_without_the_letterhead_and_pins_each_heading_to_its_article():
    outline = build_outline(parsed())
    assert outline["preamble"] == ["Căn cứ Luật Tổ chức Chính phủ ngày 18 tháng 02 năm 2025;",
                                   "Căn cứ Nghị định số 126/2020/NĐ-CP;",
                                   "Chính phủ ban hành Nghị định quy định chi tiết."]
    assert outline["articles"] == 3
    assert [(h["kind"], h["label"], h["title"], h["index"], h["before"]) for h in outline["headings"]] == [
        ("chapter", "Chương I", "QUY ĐỊNH CHUNG", 0, "Điều 1"),
        ("chapter", "Chương II", "QUY ĐỊNH CỤ THỂ", 2, "Điều 3"),
        ("section", "Mục 1", "KÊ KHAI", 2, "Điều 3"),
    ]


def chunks_of(doc):
    return [{"chunk_id": f"c{i}", "level": c.level, "structure_path": c.structure_path, "order_no": c.order_no,
             "content": c.content, "parent_key": c.parent_key, "key": c.key}
            for i, c in enumerate(chunk_articles(doc, min_tokens=5, max_tokens=60))]


def test_the_page_is_the_article_chunks_with_their_headings_in_front():
    doc = parsed()
    chunks = [c for c in chunks_of(doc) if c["level"] == "dieu"]
    blocks, used = reading_blocks(chunks, build_outline(doc), [])
    assert used
    assert [(b["kind"], b.get("label") or b.get("path")) for b in blocks] == [
        ("chapter", "Chương I"), ("article", "Điều 1"), ("article", "Điều 2"),
        ("chapter", "Chương II"), ("section", "Mục 1"), ("article", "Điều 3")]
    assert blocks[2]["content"] == "Điều 2. Đối tượng áp dụng\n1. Doanh nghiệp.\n2. Cơ quan thuế."


def test_an_outline_that_does_not_fit_the_chunks_is_not_used():
    doc = parsed()
    chunks = [c for c in chunks_of(doc) if c["level"] == "dieu"]
    outline = build_outline(doc)
    blocks, used = reading_blocks(chunks[:2], outline, [])  # one article fewer than parsed
    assert not used and [b["kind"] for b in blocks] == ["article", "article"]
    blocks, used = reading_blocks(chunks, {}, [])  # versions ingested before migration 0013
    assert not used and len(blocks) == 3


def test_a_document_without_articles_is_its_text_in_order():
    chunks = [{"chunk_id": "b", "level": "khoan", "structure_path": "Toàn văn (phần 2/2)", "order_no": 1,
               "content": "phần sau"},
              {"chunk_id": "a", "level": "khoan", "structure_path": "Toàn văn (phần 1/2)", "order_no": 0,
               "content": "BỘ TÀI CHÍNH\nphần đầu"}]
    blocks, used = reading_blocks(chunks, {}, [])
    assert [b["content"] for b in blocks] == ["BỘ TÀI CHÍNH\nphần đầu", "phần sau"] and not used
    assert {b["kind"] for b in blocks} == {"text"}


def relation(paths, kind="amends"):
    return {"document_id": "d2", "document_number": "5/2026/NĐ-CP", "relation_type": kind,
            "effective_from": date(2026, 7, 1), "affected_paths": paths}


def test_an_amendment_marks_only_the_articles_it_names():
    incoming = [relation(["Điều 3 > Khoản 2"]), relation([]), relation(["Điều 31"])]
    assert [a["document_number"] for a in amended_by("Điều 3", incoming)] == ["5/2026/NĐ-CP"]
    assert amended_by("Điều 1", incoming) == []


def test_a_cited_clause_chunk_is_found_in_its_article():
    doc = parsed()
    chunks = chunks_of(doc)
    article = next(c for c in chunks if c["structure_path"] == "Điều 3")
    child = next(c for c in chunks if c["structure_path"].startswith("Điều 3 > Khoản"))
    start, end = focus_span(child["content"], article["content"])
    assert article["content"][start:end].startswith("1. Người nộp thuế kê khai theo tháng.")
    assert focus_span(article["content"], article["content"]) == (0, len(article["content"]))
    assert focus_span("Điều 9. Khác\nkhông có trong điều", article["content"]) is None


def test_the_appendices_are_listed_without_their_text():
    chunks = [{"chunk_id": "p2", "level": "dieu", "structure_path": "Phụ lục II", "order_no": 9,
               "content": "Phụ lục II. MẪU TỜ KHAI\n…"},
              {"chunk_id": "p1", "level": "dieu", "structure_path": "Phụ lục I", "order_no": 5,
               "content": "Phụ lục I. DANH MỤC\n" + "x" * 50},
              {"chunk_id": "d1", "level": "dieu", "structure_path": "Điều 1", "order_no": 0, "content": "Điều 1."}]
    items = appendix_items(chunks, forms={"p2"})
    assert [(i["label"], i["title"], i["is_form"]) for i in items] == [("Phụ lục I", "DANH MỤC", False),
                                                                       ("Phụ lục II", "MẪU TỜ KHAI", True)]
    assert "content" not in items[0] and items[0]["length"] == len(chunks[1]["content"])


def test_document_numbers_in_the_text():
    found = document_numbers(["Căn cứ Nghị định số 126/2020/NĐ-CP ngày 19/10/2020 và Luật số 67/2025/QH15;",
                              "theo 113/VBHN-VPQH, Công văn 5744/CT-CS; ngày 19/10/2020 không phải số hiệu"])
    assert found == {"126/2020/NĐ-CP", "67/2025/QH15", "113/VBHN-VPQH", "5744/CT-CS"}


def test_a_mixed_case_title_line_is_not_repeated_in_the_preamble():
    lines = ["Hướng dẫn Chế độ kế toán doanh nghiệp", "Căn cứ Luật Kế toán;"]
    assert trim_preamble(lines, "Thông tư hướng dẫn chế độ kế toán doanh nghiệp") == ["Căn cứ Luật Kế toán;"]
    assert trim_preamble(lines, "Khác hẳn") == lines
