"""A partial ERP match is a hint only when the question names the product (spec 2026-11-16 §2): screenshot 15/11,
"tính", "quý", "đóng", "siêu" pulled bottled water, biscuits and glasses into a tax question."""

from app.modules.tax_qa.domain.product_resolution import plausible_partial, resolve_candidates


def product(pid, name, *skus):
    return {"id": pid, "name": name, "variants": [{"sku": s} for s in skus]}


SHOP = [
    product(1, "Nước tinh khiết Aquafina", "DU-02-1"),
    product(2, "Bánh quy Cosy", "BK-01-1"),
    product(3, "Cá viên đông lạnh", "CB-05-1"),
    product(4, "Máy tính Casio fx-580VN X", "VP-09-1"),
    product(5, "Ly thủy tinh", "GD-08-1"),
    product(6, "Ấm siêu tốc inox 1,8L", "DG-02-1"),
    product(7, "Ly thủy tinh Ocean", "DM-SKU-085-1"),
    product(8, "Bút nhớ dòng Stabilo", "DM-SKU-100-1"),
    product(9, "Nước khoáng thiên nhiên Lavie", "DU-01-1"),
    product(10, "Sách kế toán", "SK-01-1"),
]
SCREENSHOT = ("bạn thử tính thuế GTGT, TNCN và TNDN mà doanh nghiệp siêu thị này của tôi phải đóng trong quý 3 "
              "(tháng 7, tháng 8, tháng 9) giúp tôi xem")


def kept(question):
    return [p["id"] for p in SHOP if plausible_partial(question, p)]


def test_the_screenshot_question_names_no_product():
    assert kept(SCREENSHOT) == []
    assert resolve_candidates(SCREENSHOT, SHOP) == ([], None)


def test_a_question_without_accents_keeps_no_common_syllable_match():
    assert kept("tinh thue gtgt quy 3 sieu thi phai dong bao nhieu") == []


def test_a_brand_word_or_two_consecutive_name_words_name_the_product():
    assert kept("thuế GTGT của nước Lavie là bao nhiêu") == [9]
    assert kept("máy tính Casio chịu thuế mấy phần trăm") == [4]
    assert kept("thuế suất ly thủy tinh") == [5, 7]
    assert kept("aquafina thuế bao nhiêu") == [1]
    assert kept("thue banh quy cosy") == [2]


def test_a_single_common_word_is_not_enough():
    assert kept("toàn bộ chi phí kế toán được trừ") == []
    assert kept("nước uống có chịu thuế không") == []


def test_ambiguous_partial_matches_still_offer_the_plausible_ones():
    selected, resolution = resolve_candidates("thuế ly thủy ocean hay ly thủy thường", SHOP)
    assert selected == [] and resolution["status"] == "ambiguous"
    assert [c["id"] for c in resolution["candidates"]] == [5, 7]
    assert [p["id"] for p in resolve_candidates("thuế ly thủy tinh", SHOP)[0]] == [5]  # full name: matched
