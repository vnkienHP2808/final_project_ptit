# ruff: noqa: E501 (fixture lines are copied from the real documents)
"""Parser regressions found on the real corpus (snippets cut from NĐ 174/2025, NĐ 70/2025 and VBHN texts)."""

from app.services.ingestion.chunk import chunk_articles, count_tokens
from app.services.ingestion.clean import clean_legal_text
from app.services.ingestion.structure import parse_structure

# NĐ 174/2025/NĐ-CP: two articles, signature, then three appendices with tables and forms.
ND_174 = """NGHỊ ĐỊNH
Quy định chính sách giảm thuế giá trị gia tăng theo Nghị quyết số 204/2025/QH15
Điều 1. Giảm thuế giá trị gia tăng
1. Giảm thuế giá trị gia tăng đối với các nhóm hàng hóa, dịch vụ đang áp dụng mức thuế suất 10%, trừ nhóm hàng hóa, dịch vụ sau:
a) Viễn thông, hoạt động tài chính, ngân hàng, chứng khoán, bảo hiểm. Chi tiết tại Phụ lục I ban hành kèm theo Nghị định này.
b) Sản phẩm hàng hóa và dịch vụ chịu thuế tiêu thụ đặc biệt (trừ xăng). Chi tiết tại Phụ lục II ban hành kèm theo Nghị định này.
2. Mức giảm thuế giá trị gia tăng:
a) Cơ sở kinh doanh tính thuế theo phương pháp khấu trừ được áp dụng mức thuế suất 8%.
Điều 2. Điều khoản thi hành
1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025 đến hết ngày 31 tháng 12 năm 2026.
2. Các bộ theo chức năng, nhiệm vụ chỉ đạo các cơ quan liên quan triển khai tuyên truyền, hướng dẫn
CÔNG BÁO/Số 895 + 896/Ngày 15-7-2025 5
3. Trong quá trình thực hiện nếu phát sinh vướng mắc giao Bộ Tài chính hướng dẫn, giải quyết.
4. Các Bộ trưởng, Thủ trưởng cơ quan ngang bộ chịu trách nhiệm thi hành Nghị định này./.
TM. CHÍNH PHỦ
KT. THỦ TƯỚNG
PHÓ THỦ TƯỚNG
Hồ Đức Phớc
6 CÔNG BÁO/Số 895 + 896/Ngày 15-7-2025
Phụ lục I
DANH MỤC HÀNG HÓA, DỊCH VỤ
KHÔNG ĐƯỢC GIẢM THUẾ SUẤT THUẾ GIÁ TRỊ GIA TĂNG
(Kèm theo Nghị định số 174/2025/NĐ-CP ngày 30 tháng 6 năm 2025 của Chính phủ)
Tên sản phẩm Nội dung Mã số HS
1 2 3 4 5 6 7
68202 682020 6820200 bất động sản, quyền sử dụng đất
Ghi chú:
- Mã số HS ở cột (10) chỉ để tra cứu.
Phụ lục II
DANH MỤC HÀNG HÓA, DỊCH VỤ CHỊU THUẾ TIÊU THỤ ĐẶC BIỆT
KHÔNG ĐƯỢC GIẢM THUẾ GIÁ TRỊ GIA TĂNG
1. Hàng hóa:
a) Thuốc lá điếu, xì gà;
b) Rượu;
Điều 3. Thuốc lá
Phụ lục III
(Kèm theo Nghị định số 174/2025/NĐ-CP ngày 30 tháng 6 năm 2025 của Chính phủ)
Mẫu số 01
GIẢM THUẾ GIÁ TRỊ GIA TĂNG THEO NGHỊ QUYẾT SỐ 204/2025/QH15
"""

# NĐ 70/2025/NĐ-CP: an amending decree quoting new articles 34a and 34b of NĐ 123/2020 inside Điều 1.
ND_70 = """Điều 1. Sửa đổi, bổ sung một số điều của Nghị định số 123/2020/NĐ-CP
1. Bổ sung điểm e vào khoản 1 Điều 2 như sau:
“e) Nhà cung cấp ở nước ngoài không có cơ sở thường trú tại Việt Nam.”
2. Bổ sung Điều 34a và Điều 34b vào sau Điều 34 như sau:
“Điều 34a. Xử lý chứng từ điện tử đã lập
Trường hợp chứng từ điện tử đã lập sai thì tổ chức khấu trừ thuế thực hiện xử lý.
Điều 34b. Trách nhiệm của tổ chức, cá nhân khấu trừ thuế thu nhập cá nhân,
tổ chức thu thuế, phí, lệ phí khi sử dụng chứng từ điện tử
1. Quản lý tên và mật khẩu của các tài khoản đã được cơ quan quản lý thuế cấp.
2. Tạo lập chứng từ khấu trừ thuế thu nhập cá nhân điện tử.
3. Chuyển dữ liệu chứng từ điện tử đến cơ quan quản lý thuế
a) Chuyển dữ liệu chứng từ khấu trừ thuế thu nhập cá nhân điện tử
5. Chấp hành sự thanh tra, kiểm tra của cơ quan quản lý thuế.”
3. Sửa đổi, bổ sung khoản 1 Điều 35 như sau:
“1. Cơ quan quản lý thuế tạo biên lai theo hình thức đặt in.”
Điều 2. Sửa đổi, bổ sung một số mẫu tại Phụ lục ban hành kèm theo Nghị định số 123/2020/NĐ-CP
1. Bổ sung Mẫu số 01/BK-ĐCTT vào Phụ lục IA.
Điều 3. Hiệu lực và trách nhiệm thi hành
1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 6 năm 2025.
"""

# VBHN: inserted article "Điều 5a", repealed article kept as "(được bãi bỏ)", closing authentication block.
VBHN = """Điều 5. Đối tượng không chịu thuế
1. Sản phẩm trồng trọt chưa chế biến.
Điều 5a. Hàng hóa không phải kê khai
1. Hàng hóa xuất khẩu tại chỗ.
Điều 6. (được bãi bỏ)
Điều 7. Giá tính thuế
1. Giá bán chưa có thuế giá trị gia tăng.
2. Chính phủ quy định chi tiết Điều này.
VĂN PHÒNG QUỐC HỘI
Số: 114/VBHN-VPQH | XÁC THỰC VĂN BẢN HỢP NHẤT
Hà Nội, ngày 20 tháng 5 năm 2026
CHỦ NHIỆM
Lê Quang Mạnh
"""

# TT 18/2026/TT-BTC: forms attached after the signature without a "Phụ lục" heading.
TT_18 = """Điều 9. Hiệu lực thi hành
1. Thông tư này có hiệu lực từ ngày ký.
Nơi nhận:
- Văn phòng Chính phủ;
- Lưu: VT, CT.
KT. BỘ TRƯỞNG
THỨ TRƯỞNG
Cao Anh Tuấn
Mẫu số: 01/TB-ĐĐKD
(Kèm theo Thông tư số 18/2026/TT-BTC ngày 05/3/2026 của Bộ trưởng Bộ Tài chính)
THÔNG BÁO VỀ VIỆC ĐĂNG KÝ ĐỊA ĐIỂM KINH DOANH
1. Tên người nộp thuế:
Mẫu số: 02/TB-ĐĐKD
(Kèm theo Thông tư số 18/2026/TT-BTC ngày 05/3/2026 của Bộ trưởng Bộ Tài chính)
THÔNG BÁO THAY ĐỔI
"""


def _numbers(text: str) -> list[str]:
    return [a.number for a in parse_structure(clean_legal_text(text)).articles]


# ----------------------------------------------------------------------------- appendices and signature


def test_appendices_after_signature_are_separate_units() -> None:
    doc = parse_structure(clean_legal_text(ND_174))
    assert [a.number for a in doc.articles] == ["1", "2"]
    assert [a.label for a in doc.appendices] == ["Phụ lục I", "Phụ lục II", "Phụ lục III"]
    assert doc.appendices[0].title.startswith("DANH MỤC HÀNG HÓA, DỊCH VỤ KHÔNG ĐƯỢC GIẢM")
    assert "bất động sản, quyền sử dụng đất" in doc.appendices[0].body
    # Inside an appendix nothing is parsed as an article, even a line that looks like one.
    assert "Điều 3. Thuốc lá" in doc.appendices[1].body


def test_last_clause_keeps_only_its_own_text() -> None:
    doc = parse_structure(clean_legal_text(ND_174))
    last = doc.articles[-1].clauses[-1]
    assert last.number == "4"
    for leaked in ("TM. CHÍNH PHỦ", "Hồ Đức Phớc", "Phụ lục I", "DANH MỤC", "68202"):
        assert leaked not in last.full_text()


def test_appendix_mentioned_inside_a_sentence_is_not_a_heading() -> None:
    doc = parse_structure(clean_legal_text(ND_174))
    point_a = doc.articles[0].clauses[0].points[0]
    assert "Chi tiết tại Phụ lục I ban hành kèm theo Nghị định này." in point_a.text


def test_consolidated_text_authentication_block_is_dropped() -> None:
    doc = parse_structure(clean_legal_text(VBHN))
    last = doc.articles[-1].clauses[-1]
    assert last.full_text() == "2. Chính phủ quy định chi tiết Điều này."
    assert doc.appendices == []


def test_forms_after_signature_become_appendices() -> None:
    doc = parse_structure(clean_legal_text(TT_18))
    assert [a.label for a in doc.appendices] == ["Mẫu số: 01/TB-ĐĐKD", "Mẫu số: 02/TB-ĐĐKD"]
    assert "Nơi nhận" not in doc.articles[0].full_text()
    assert "THÔNG BÁO VỀ VIỆC ĐĂNG KÝ" in doc.appendices[0].full_text()


# ----------------------------------------------------------------------------- quoted articles and clauses


def test_article_quoted_in_an_amending_decree_is_not_a_real_article() -> None:
    assert _numbers(ND_70) == ["1", "2", "3"]


def test_quoted_article_stays_inside_the_amending_clause() -> None:
    article = parse_structure(clean_legal_text(ND_70)).articles[0]
    assert [c.number for c in article.clauses] == ["1", "2", "3"]
    amending = article.clauses[1]
    assert "Điều 34b. Trách nhiệm của tổ chức" in amending.full_text()
    assert "1. Quản lý tên và mật khẩu" in amending.full_text()
    assert "5. Chấp hành sự thanh tra" in amending.full_text()


def test_inserted_and_repealed_articles_of_a_consolidated_text_are_kept() -> None:
    assert _numbers(VBHN) == ["5", "5a", "6", "7"]


# ----------------------------------------------------------------------------- Công báo page headers


def test_cong_bao_page_headers_are_removed_and_sentences_rejoined() -> None:
    raw = (
        "2. Các bộ theo chức năng, nhiệm vụ chỉ đạo các cơ quan liên quan triển khai tuyên truyền, hướng dẫn\n"
        "CÔNG BÁO/Số 895 + 896/Ngày 15-7-2025 5\n"
        "3. Trong quá trình thực hiện nếu phát sinh vướng mắc.\n"
        "b) Đối với cơ sở kinh doanh khi lập hóa đơn bán hàng ghi rõ số tiền ở\n"
        "4 CÔNG BÁO/Số 895 + 896/Ngày 15-7-2025 dòng “Cộng tiền hàng hóa, dịch vụ” ghi theo số đã giảm.\n"
        "CÔNG BÁO/Số 107 + 108/Ngày 29-01-2019 17 phải có chữ ký và dấu xác nhận.\n"
        "18 CÔNG BÁO/Số 107 + 108/Ngày 29-01-2019 2. Khoản tiếp theo.\n"
        "CÔNG BÁO/Số 161 + 162 ngày 29-3-2011 63\n"
    )
    cleaned = clean_legal_text(raw)
    assert "CÔNG BÁO" not in cleaned
    assert "ghi rõ số tiền ở dòng “Cộng tiền hàng hóa, dịch vụ” ghi theo số đã giảm." in cleaned
    assert "dấu xác nhận" in cleaned
    assert "\n2. Khoản tiếp theo." in cleaned
    assert "\n3. Trong quá trình" in cleaned


# ----------------------------------------------------------------------------- chunking


def test_appendix_is_chunked_under_its_own_path() -> None:
    table = "\n".join(f"{6820000 + i} Sản phẩm số {i} thuộc nhóm hàng hóa không được giảm thuế" for i in range(400))
    text = ND_174.replace("68202 682020 6820200 bất động sản, quyền sử dụng đất", table)
    chunks = chunk_articles(parse_structure(clean_legal_text(text)), min_tokens=200, max_tokens=400)
    appendix = [
        c for c in chunks if c.structure_path.startswith("Phụ lục I") and not c.structure_path.startswith("Phụ lục II")
    ]
    parents = [c for c in appendix if c.level == "dieu"]
    children = [c for c in appendix if c.level == "khoan"]
    assert len(parents) == 1 and parents[0].structure_path == "Phụ lục I"
    assert len(children) > 3
    assert all(c.parent_key == parents[0].key for c in children)
    assert all(c.token_count <= 400 for c in children)
    assert all(c.content.startswith("Phụ lục I. DANH MỤC HÀNG HÓA") for c in children)
    assert children[0].structure_path == f"Phụ lục I (phần 1/{len(children)})"
    # No appendix text leaks into article chunks.
    assert not any("Sản phẩm số" in c.content for c in chunks if c.structure_path.startswith("Điều"))
    assert count_tokens(parents[0].content) > 400


def test_unbalanced_quote_before_an_article_does_not_swallow_the_document() -> None:
    text = "Căn cứ Nghị quyết “về giảm thuế\nĐiều 1. Phạm vi\n1. Khoản một.\n2. Khoản hai.\nĐiều 2. Hiệu lực\n1. Có hiệu lực."
    doc = parse_structure(text)
    assert [a.number for a in doc.articles] == ["1", "2"]
    assert [c.number for c in doc.articles[0].clauses] == ["1", "2"]


def test_quoted_appendix_heading_inside_an_amendment_is_text() -> None:
    text = (
        "Điều 1. Sửa đổi Phụ lục I như sau:\n1. Thay thế Phụ lục I như sau:\n“Danh mục mới gồm:\n"
        "Phụ lục I\nDANH MỤC HÀNG HÓA\n- Hàng A.”\n2. Khoản hai.\nĐiều 2. Hiệu lực\n1. Có hiệu lực."
    )
    doc = parse_structure(text)
    assert doc.appendices == []
    assert [a.number for a in doc.articles] == ["1", "2"]
    assert "DANH MỤC HÀNG HÓA" in doc.articles[0].clauses[0].full_text()


# ----------------------------------------------------------------------------- recovering from source defects


def test_missing_article_heading_does_not_drop_the_following_articles() -> None:
    """NĐ 125/2020 prints "Điều 29 Xử phạt..." without the period: it is still read as Điều 29."""
    text = (
        "Điều 28. Xử phạt hành vi sử dụng hóa đơn không hợp pháp\n1. Phạt tiền.\n"
        "Điều 29 Xử phạt hành vi vi phạm quy định về lập, gửi thông báo\n1. Phạt cảnh cáo.\n"
        "Điều 30. Xử phạt hành vi vi phạm quy định về chuyển dữ liệu\n1. Phạt tiền.\n"
        "Điều 31. Thẩm quyền\n1. Cục trưởng."
    )
    assert _numbers(text) == ["28", "29", "30", "31"]


def test_isolated_out_of_sequence_article_is_still_rejected() -> None:
    text = (
        "Điều 1. Sửa đổi\n1. Bổ sung như sau:\nĐiều 34b. Trách nhiệm\n2. Khoản hai.\nĐiều 2. Hiệu lực\n1. Có hiệu lực."
    )
    assert _numbers(text) == ["1", "2"]


def test_unclosed_quote_ends_at_the_next_article() -> None:
    """NĐ 141/2026 opens “5. Sử dụng hóa đơn điện tử and never closes the quotation."""
    text = (
        "Điều 1. Sửa đổi Nghị định số 68/2026/NĐ-CP\n1. Sửa đổi khoản 5 như sau:\n“5. Sử dụng hóa đơn điện tử\n"
        "a) Hộ kinh doanh sử dụng hóa đơn.\nĐiều 2. Bổ sung khoản 15 Điều 4\n1. Bổ sung như sau.\n"
        "Điều 3. Hiệu lực thi hành\n1. Có hiệu lực."
    )
    assert _numbers(text) == ["1", "2", "3"]


def test_missing_clause_number_does_not_drop_the_following_clauses() -> None:
    text = "Điều 5. Đối tượng\nNội dung mở đầu:\n2. Khoản hai.\n3. Khoản ba.\n4. Khoản bốn.\nĐiều 6. Hiệu lực\n1. Có hiệu lực."
    doc = parse_structure(text)
    assert [c.number for c in doc.articles[0].clauses] == ["2", "3", "4"]


def test_gazette_section_header_is_not_a_signature() -> None:
    """TT 156/2013: "PHẦN VĂN BẢN QUY PHẠM PHÁP LUẬT / BỘ TÀI CHÍNH" repeats inside the gazette issue."""
    text = (
        "Điều 1. Phạm vi\n1. Khoản một.\nPHẦN VĂN BẢN QUY PHẠM PHÁP LUẬT\nBỘ TÀI CHÍNH\n2. Khoản hai.\n"
        "Điều 2. Hiệu lực\n1. Có hiệu lực.\nKT. BỘ TRƯỞNG\nTHỨ TRƯỞNG"
    )
    doc = parse_structure(text)
    assert [a.number for a in doc.articles] == ["1", "2"]
    assert [c.number for c in doc.articles[0].clauses] == ["1", "2"]
    assert "THỨ TRƯỞNG" not in doc.articles[1].full_text()


# ----------------------------------------------------------------------------- blank forms


def test_blank_forms_are_told_apart_from_content_appendices() -> None:
    doc = parse_structure(clean_legal_text(ND_174))
    assert [a.is_form for a in doc.appendices] == [False, False, True]  # tables I, II; Mẫu số 01 in III
    assert all(a.is_form for a in parse_structure(clean_legal_text(TT_18)).appendices)


def test_explanatory_appendix_with_form_in_title_is_kept() -> None:
    text = "Điều 1. Phạm vi\n1. Nội dung.\nKT. BỘ TRƯỞNG\nPHỤ LỤC 3\nDANH MỤC BIỂU MẪU, GIẢI THÍCH NỘI DUNG VÀ PHƯƠNG PHÁP LẬP\n1. Cách lập."
    assert parse_structure(text).appendices[0].is_form is False


def test_form_chunks_are_stored_but_not_retrievable() -> None:
    chunks = chunk_articles(parse_structure(clean_legal_text(ND_174)))
    forms = [c for c in chunks if c.structure_path.startswith("Phụ lục III")]
    tables = [c for c in chunks if c.structure_path.startswith("Phụ lục I") and c.level != "dieu"]
    assert forms and {c.level for c in forms} == {"dieu", "bieu_mau"}
    assert tables and {c.level for c in tables if not c.structure_path.startswith("Phụ lục III")} == {"khoan"}


# ----------------------------------------------------------------------------- article heading variants


def test_bare_article_heading_takes_its_title_from_the_next_line() -> None:
    """Luật 71/2014, 106/2016: "Điều 1" alone on a line, the title below it."""
    text = (
        "LUẬT\nSỬA ĐỔI, BỔ SUNG MỘT SỐ ĐIỀU CỦA CÁC LUẬT VỀ THUẾ\nĐiều 1\n"
        "Sửa đổi, bổ sung một số điều của Luật thuế thu nhập doanh nghiệp.\n"
        "1. Khoản 2 Điều 3 được sửa đổi, bổ sung như sau:\n“2. Thu nhập khác bao gồm thu nhập từ chuyển nhượng vốn.”\n"
        "2. Khoản 1 Điều 4 được sửa đổi như sau:\n“1. Thu nhập từ thực hiện hợp đồng nghiên cứu khoa học.”\n"
        "Điều 2\nSửa đổi, bổ sung một số điều của Luật thuế giá trị gia tăng.\n1. Khoản 1 Điều 5 được sửa đổi.\n"
        "Điều 6\nHiệu lực thi hành\n1. Luật này có hiệu lực từ ngày 01 tháng 01 năm 2015."
    )
    doc = parse_structure(text)
    assert [a.number for a in doc.articles] == ["1", "2"]
    assert doc.articles[0].title == "Sửa đổi, bổ sung một số điều của Luật thuế thu nhập doanh nghiệp."
    assert [c.number for c in doc.articles[0].clauses] == ["1", "2"]


def test_quoted_article_is_not_taken_as_the_first_article() -> None:
    text = (
        "Quốc hội ban hành Luật sửa đổi.\n“Điều 61. Quy định chuyển tiếp\nNội dung.”\nĐiều 1\nSửa đổi Luật.\n1. Khoản."
    )
    assert [a.number for a in parse_structure(text).articles] == ["1"]


def test_article_heading_without_period_is_accepted_in_sequence() -> None:
    text = (
        "Điều 28. Xử phạt hành vi sử dụng hóa đơn\n1. Phạt tiền.\n"
        "Điều 29 Xử phạt hành vi vi phạm quy định về lập, gửi thông báo\n1. Phạt cảnh cáo.\n"
        "Điều 30. Xử phạt hành vi vi phạm quy định về chuyển dữ liệu\n1. Phạt tiền.\n"
    )
    doc = parse_structure(text)
    assert [a.number for a in doc.articles] == ["28", "29", "30"]
    assert doc.articles[1].title == "Xử phạt hành vi vi phạm quy định về lập, gửi thông báo"


def test_wrapped_reference_line_is_not_an_article() -> None:
    """NĐ 70/2025: a sentence broken before "Điều 2 Nghị định này..." must stay text."""
    text = (
        "Điều 1. Sửa đổi\n1. Hóa đơn lập theo quy định tại\nĐiều 2 Nghị định này. Hóa đơn phải ghi đầy đủ nội dung.\n"
        "2. Khoản hai.\nĐiều 2. Hiệu lực\n1. Có hiệu lực."
    )
    assert [a.number for a in parse_structure(text).articles] == ["1", "2"]


def test_article_whose_label_was_lost_in_extraction_is_inferred() -> None:
    """VBHN 111 (Word auto-numbering) and NĐ 126/2020 (PDF) keep only the title line of one article."""
    text = (
        "Điều 4. Người nộp thuế\n1. Tổ chức sản xuất.\n2. Tổ chức xuất khẩu.\n"
        "Chương II\nCĂN CỨ TÍNH THUẾ\nCăn cứ và phương pháp tính thuế\n1. Căn cứ tính thuế:\na) Giá tính thuế.\n"
        "2. Phương pháp tính thuế.\nĐiều 6. Giá tính thuế\n1. Giá bán ra.\nĐiều 7. Thời điểm\n1. Khi bán."
    )
    doc = parse_structure(text)
    assert [a.number for a in doc.articles] == ["4", "5", "6", "7"]
    inferred = doc.articles[1]
    assert inferred.title == "Căn cứ và phương pháp tính thuế"
    assert inferred.inferred
    assert inferred.chapter == "Chương II. CĂN CỨ TÍNH THUẾ"
    assert [c.number for c in inferred.clauses] == ["1", "2"]
    assert [c.number for c in doc.articles[0].clauses] == ["1", "2"]


def test_official_letter_stops_at_its_recipients_list() -> None:
    text = (
        "Kính gửi: Công ty A.\nCục Thuế trả lời như sau: doanh nghiệp được khấu trừ thuế.\n"
        "Nơi nhận:\n- Như trên;\n- Lưu: VT, QLDN.\nKT. TRƯỞNG THUẾ CƠ SỞ\nChu Văn A"
    )
    doc = parse_structure(text)
    assert doc.articles == []
    assert doc.preamble.endswith("được khấu trừ thuế.")


# ----------------------------------------------------------------------------- HTML extraction


def test_html_inline_links_stay_inside_their_sentence(tmp_path) -> None:
    """TT 89/2026 (HTML): every hyperlinked reference became its own line, producing fake "Điều 42" headings."""
    from app.services.ingestion.extract import extract_text

    path = tmp_path / "tt.html"
    path.write_text(
        "<html><body><p>Điều 5. Nhiệm vụ của cơ quan thuế</p>\n<p>1. Thực hiện theo\n quy định tại "
        '<a href="#d42">Điều 42</a> và <a href="#d43"><b>Điều 43 Thông tư này</b></a>.</p>'
        "<p>Dòng một<br>Dòng hai</p><table><tr><td>Mã</td><td>Tên</td></tr><tr><td>01</td><td>Gạo</td></tr></table>"
        "</body></html>",
        encoding="utf-8",
    )
    lines = extract_text(path).splitlines()
    assert "1. Thực hiện theo quy định tại Điều 42 và Điều 43 Thông tư này." in lines
    assert "Dòng một" in lines and "Dòng hai" in lines
    assert "01 | Gạo" in lines


def test_letter_quoting_a_law_article_has_no_articles() -> None:
    text = "Kính gửi: Công ty A.\nCăn cứ quy định:\nĐiều 23. Khấu trừ thuế\n1. Thuế đầu vào được khấu trừ.\nCục Thuế trả lời."
    assert parse_structure(text).articles == []


def test_undecodable_pdf_glyphs_are_removed() -> None:
    assert clean_legal_text("Hộ chiếu (cid:13) Khác (cid:0)") == "Hộ chiếu Khác"


def test_saved_page_noise_and_rule_lines_are_dropped() -> None:
    raw = (
        "html\nCông văn 3514/CT-CS - Về hóa đơn\n"
        "Toan van cong van lay tu trang toan van cua luatvietnam.vn (nguon tham khao).\n"
        "BỘ TÀI CHÍNH\n_______\nSố: 3514/CT-CS\nCục Thuế trả lời như sau.\nĐang theo dõi\nNơi nhận:\n- Như trên;"
    )
    cleaned = clean_legal_text(raw).splitlines()
    assert "html" not in cleaned and "Đang theo dõi" not in cleaned and "_______" not in cleaned
    assert not any(line.lower().startswith("toan van") for line in cleaned)
    assert "Số: 3514/CT-CS" in cleaned and "Cục Thuế trả lời như sau." in cleaned
