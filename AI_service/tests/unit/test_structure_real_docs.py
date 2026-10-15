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
    """NĐ 125/2020 prints "Điều 29 Xử phạt..." without the period: Điều 29 is merged, Điều 30 onwards is kept."""
    text = (
        "Điều 28. Xử phạt hành vi sử dụng hóa đơn không hợp pháp\n1. Phạt tiền.\n"
        "Điều 29 Xử phạt hành vi vi phạm quy định về lập, gửi thông báo\n1. Phạt cảnh cáo.\n"
        "Điều 30. Xử phạt hành vi vi phạm quy định về chuyển dữ liệu\n1. Phạt tiền.\n"
        "Điều 31. Thẩm quyền\n1. Cục trưởng."
    )
    assert _numbers(text) == ["28", "30", "31"]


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
