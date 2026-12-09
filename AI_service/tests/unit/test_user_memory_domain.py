"""Per-account memory, pure rules (research 2026-11-17 §4.2): address pairs read from the user's own words and applied
to every text the user sees; notes kept only with a verbatim quote."""

import pytest

from app.modules.tax_qa.domain.memory import (
    DEFAULT_ADDRESS,
    address_lead,
    apply_address,
    detect_address,
    memory_block,
    quote_in,
)


@pytest.mark.parametrize(("text", "pair"), [
    ("tao hỏi mày, thuế GTGT quý 3 bao nhiêu?", {"user": "mày", "self": "tao"}),
    ("Mày tính giúp tao thuế quý 3 đi", {"user": "mày", "self": "tao"}),
    ("Bố hỏi con, thuế TNDN năm nay thế nào?", {"user": "bố", "self": "con"}),
    ("Anh muốn hỏi em về hóa đơn điều chỉnh", {"user": "anh", "self": "em"}),
    ("Chị cần biết hạn nộp tờ khai", {"user": "chị", "self": "em"}),
    ("Ông hỏi cháu cái này", {"user": "ông", "self": "cháu"}),
    ("từ giờ gọi tôi là chị nhé", {"user": "chị", "self": "em"}),
    ("Gọi tôi là sếp, xưng em", {"user": "sếp", "self": "em"}),
    ("thôi xưng hô bình thường đi", DEFAULT_ADDRESS),
])
def test_detect_address_reads_the_pair_from_the_users_words(text, pair):
    assert detect_address(text) == pair


@pytest.mark.parametrize("text", [
    "Thuế GTGT quý 3 của doanh nghiệp là bao nhiêu?",
    "Tôi muốn hỏi về thuế TNCN",  # "tôi" is neutral: keep whatever was set
    "Chị Lan bên kế toán gửi hóa đơn chưa?",  # a third person, not the user
    "Anh Quốc xuất khẩu hàng sang Anh có được khấu trừ không?",
])
def test_detect_address_ignores_neutral_or_third_person_words(text):
    assert detect_address(text) is None


def test_apply_address_rewrites_the_default_terms_only():
    text = "Em tìm thấy 2 sản phẩm. Anh/chị chọn đúng sản phẩm; em sẽ tính tiếp cho anh/chị."
    assert apply_address(text, {"user": "mày", "self": "tao"}) == (
        "Tao tìm thấy 2 sản phẩm. Mày chọn đúng sản phẩm; tao sẽ tính tiếp cho mày.")
    assert apply_address(text, {"user": "bố", "self": "con"}) == (
        "Con tìm thấy 2 sản phẩm. Bố chọn đúng sản phẩm; con sẽ tính tiếp cho bố.")
    assert apply_address(text, {"user": "chị", "self": "em"}) == (
        "Em tìm thấy 2 sản phẩm. Chị chọn đúng sản phẩm; em sẽ tính tiếp cho chị.")
    assert apply_address(text, DEFAULT_ADDRESS) == text
    assert apply_address(text, None) == text
    # "em" that is not the assistant (a word, a third person) stays
    assert apply_address("Hàng cho em bé", {"user": "mày", "self": "tao"}) == "Hàng cho em bé"


def test_memory_block_lists_address_notes_and_expert_cases():
    block = memory_block({"address": {"user": "bố", "self": "con"}, "notes": ["Người dùng muốn câu trả lời ngắn"],
                          "cases": [{"question": "Hóa đơn trả hàng?", "corrected_answer": "Lập hóa đơn điều chỉnh giảm",
                                     "reason": "Không lập hóa đơn mới"}]})
    assert "«bố»" in block and "«con»" in block
    assert "- Người dùng muốn câu trả lời ngắn" in block
    assert "Lập hóa đơn điều chỉnh giảm" in block and "Không lập hóa đơn mới" in block
    assert "Căn cứ chuyên gia đã dẫn" not in block  # a case whose passages are not in NGUỒN names none
    assert memory_block(None) == ""


def test_a_case_names_the_labels_of_the_passages_its_expert_cited():
    """CASE_STORE_20261127: the passages an expert cited join NGUỒN; the case says which labels they are."""
    block = memory_block({"cases": [{"question": "Hóa đơn trả hàng?", "corrected_answer": "Lập hóa đơn điều chỉnh giảm",
                                     "labels": ["C3", "C5"]}]})
    assert "Căn cứ chuyên gia đã dẫn, đã có trong NGUỒN: [C3], [C5]" in block


def test_quote_must_be_the_users_own_words():
    assert quote_in("Công ty có  2 chi nhánh", "Nhớ giúp là công ty có 2 chi nhánh ở Hà Nội")
    assert not quote_in("công ty có 3 chi nhánh", "Nhớ giúp là công ty có 2 chi nhánh")
    assert not quote_in("", "bất kỳ")


def test_a_remembered_address_shows_even_in_an_impersonal_answer():
    answer = "Hạn nộp hồ sơ khai thuế GTGT tháng 9/2026 là ngày 20/10/2026. [C1]"
    assert address_lead(answer, {"user": "mày", "self": "tao"}) == "Tao trả lời mày nhé.\n\n" + answer
    assert address_lead(answer, {"user": "bố", "self": "con"}).startswith("Con trả lời bố nhé.")
    assert address_lead(answer, DEFAULT_ADDRESS) == answer
    already = "Mày nộp trước ngày 20/10/2026 nhé. [C1]"
    assert address_lead(already, {"user": "mày", "self": "tao"}) == already

