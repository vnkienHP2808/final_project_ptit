"""Metadata suggested from a legal document's own text for the upload form (ingestion/domain/header.py)."""

from datetime import date

import pytest

from app.modules.ingestion.domain.header import from_filename, from_text

DECREE = """2 CÔNG BÁO/Số 895 + 896/Ngày 15-7-2025
VĂN BẢN QUY PHẠM PHÁP LUẬT
CHÍNH PHỦ
CHÍNH PHỦ CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc
Số: 174/2025/NĐ-CP Hà Nội, ngày 30 tháng 6 năm 2025
NGHỊ ĐỊNH
Quy định chính sách giảm thuế giá trị gia tăng theo Nghị quyết
số 204/2025/QH15 ngày 17 tháng 6 năm 2025 của Quốc hội
Căn cứ Luật Tổ chức Chính phủ ngày 18 tháng 02 năm 2025;
Điều 1. Giảm thuế giá trị gia tăng
1. Giảm thuế đối với các nhóm hàng hóa.
Điều 2. Điều khoản thi hành
1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025 đến hết ngày 31 tháng 12 năm 2026.
"""

LETTER = """BỘ TÀI CHÍNH
CỤC THUẾ
_______
Số: 5744/CT-CS
V/v chính sách thuế giá trị gia tăng
đối với hàng hóa nhập khẩu | CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc
Hà Nội, ngày 04 tháng 12 năm 2025
Kính gửi: Công ty TNHH ABC.
Nghị định số 181/2025/NĐ-CP có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025.
"""

AMENDING_LAW = """QUỐC HỘI
Luật số: 149/2025/QH15
LUẬT
SỬA ĐỔI, BỔ SUNG MỘT SỐ ĐIỀU CỦA LUẬT THUẾ GIÁ TRỊ GIA TĂNG
Căn cứ Hiến pháp nước Cộng hòa xã hội chủ nghĩa Việt Nam;
Điều 1. Sửa đổi khoản 2 Điều 18 như sau:
“2. Luật này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025.”
Điều 2. Hiệu lực thi hành
Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.
Luật này được Quốc hội khóa XV thông qua ngày 11 tháng 12 năm 2025.
"""


def test_a_decree_header_gives_every_field_in_the_corpus_style():
    assert from_text(DECREE) == {
        "document_number": "174/2025/NĐ-CP",
        "document_type": "nghi_dinh",
        "title": "Nghị định quy định chính sách giảm thuế giá trị gia tăng theo Nghị quyết số 204/2025/QH15 ngày 17 "
                 "tháng 6 năm 2025 của Quốc hội",
        "issuer": "Chính phủ",
        "issued_date": date(2025, 6, 30),
        "effective_from": date(2025, 7, 1),
        "effective_to": date(2027, 1, 1),  # "đến hết ngày 31/12/2026", stored exclusive
    }


def test_a_letter_takes_the_most_specific_issuer_its_subject_and_its_own_date():
    fields = from_text(LETTER)
    assert fields["document_number"] == "5744/CT-CS" and fields["document_type"] == "cong_van"
    assert fields["issuer"] == "Cục Thuế"
    assert fields["title"] == "Về chính sách thuế giá trị gia tăng đối với hàng hóa nhập khẩu"
    # the decree's effect sentence quoted in the body is not the letter's: a letter applies from its date
    assert fields["issued_date"] == fields["effective_from"] == date(2025, 12, 4)


def test_an_amending_law_takes_its_own_effect_clause_not_a_quoted_one():
    fields = from_text(AMENDING_LAW)
    assert fields["title"] == "Luật Sửa đổi, bổ sung một số điều của luật thuế giá trị gia tăng"
    assert fields["issued_date"] == date(2025, 12, 11)  # "thông qua ngày …" when the header has no date
    assert fields["effective_from"] == date(2026, 1, 1)


def test_a_consolidated_text_suggests_no_effective_date():
    text = ("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\nLUẬT\nTHUẾ GIÁ TRỊ GIA TĂNG\n"
            "Luật Thuế giá trị gia tăng số 48/2024/QH15, có hiệu lực kể từ ngày 01 tháng 7 năm 2025\nChương I\n…\n"
            "XÁC THỰC VĂN BẢN HỢP NHẤT\nSố: 114/VBHN-VPQH\nHà Nội, ngày 20 tháng 5 năm 2026")
    fields = from_text(text)
    assert fields["document_number"] == "114/VBHN-VPQH" and fields["document_type"] == "van_ban_hop_nhat"
    assert fields["title"] == "Văn bản hợp nhất Luật Thuế giá trị gia tăng"
    assert fields["issuer"] == "Văn phòng Quốc hội" and fields["issued_date"] == date(2026, 5, 20)
    assert "effective_from" not in fields


@pytest.mark.parametrize(("line", "issuer"), [
    ("THUẾ TỈNH HÀ TĨNH", "Thuế tỉnh Hà Tĩnh"),
    ("THUẾ THÀNH PHỐ HÀ NỘI", "Thuế Thành phố Hà Nội"),
    ("CHI CỤC THUẾ KHU VỰC I", "Chi cục Thuế khu vực I"),
])
def test_tax_offices_are_written_as_the_corpus_writes_them(line, issuer):
    assert from_text(f"BỘ TÀI CHÍNH\n{line}\nSố: 12/HTI-QLDN\nV/v hóa đơn")["issuer"] == issuer


def test_unreadable_fields_are_left_out_not_guessed():
    assert from_text("Một trang không có tiêu đề văn bản.") == {}


def test_the_file_name_gives_number_type_issuer_and_signing_date():
    assert from_filename("441_2026_ndcp_14122026-signed.signed.pdf") == {
        "document_number": "441/2026/NĐ-CP", "document_type": "nghi_dinh", "issuer": "Chính phủ",
        "issued_date": date(2026, 12, 14)}
    assert from_filename("69_2025_TT-BTC.pdf")["document_number"] == "69/2025/TT-BTC"
    assert from_filename("114_VBHN-VPQH.docx")["document_type"] == "van_ban_hop_nhat"
    assert from_filename("48_2024_QH15.pdf")["issuer"] == "Quốc hội"
    assert from_filename("bao-cao-thue.pdf") == {}
    assert "issued_date" not in from_filename("1_2026_ndcp_31022026.pdf")  # no such day


def test_a_number_in_the_text_wins_over_the_file_name_hint():
    assert from_text(DECREE, "999/2025/NĐ-CP")["document_number"] == "174/2025/NĐ-CP"
    assert from_text("LUẬT\nTHUẾ GIÁ TRỊ GIA TĂNG", "96/VBHN-VPQH")["document_type"] == "van_ban_hop_nhat"
