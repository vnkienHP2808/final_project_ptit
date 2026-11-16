"""A product named only in part (feedback 12/11, "nước Lavie"): the ERP candidates reach the agent as unconfirmed
hints, and the answer offers them as a picker so the user can confirm one and get the answer for that product."""

from app.modules.tax_qa.domain.products import candidate_context, offered_picker

HINTS = [{"id": 9, "name": "Nước khoáng thiên nhiên Lavie", "skus": ["LAVIE-500"]}]


def test_the_agent_sees_the_candidates_as_unconfirmed():
    block = candidate_context({"product_candidates": HINTS})
    assert "Nước khoáng thiên nhiên Lavie" in block and "LAVIE-500" in block
    assert "CHƯA được người dùng xác nhận" in block and "nếu" in block


def test_no_hint_block_once_a_product_is_chosen_or_without_candidates():
    assert candidate_context({"product_candidates": HINTS, "selected_products": [{"id": 9}]}) == ""
    assert candidate_context({"product_candidates": []}) == ""
    assert candidate_context({}) == ""


LAVIE_ANSWER = {"status": "answered",
                "answer": "Nếu sản phẩm anh/chị hỏi là Nước khoáng thiên nhiên Lavie thì áp dụng 8% [C1]."}


def test_an_agent_answer_naming_a_candidate_offers_the_picker():
    picker = offered_picker(HINTS, {}, LAVIE_ANSWER, agent=True)
    assert picker == {"status": "ambiguous", "matched_by": "partial", "products": [], "candidates": HINTS,
                      "more_candidates": False}


def test_an_agent_answer_that_ignores_the_candidates_offers_no_picker():
    """14/11 demo: "nhân viên" matched "Ca phe nhan xuat khau" in part; the answer on PIT never named it, yet the
    picker was attached and the next question was held as a reply to it."""
    hints = [{"id": 8, "name": "Ca phe nhan xuat khau", "skus": ["TEST-COFFEE-EXPORT"]}]
    pit = {"status": "answered", "answer": "Nhân viên ký hợp đồng dưới 03 tháng thì khấu trừ 10% [C1]."}
    assert offered_picker(hints, {}, pit, agent=True) is None
    assert offered_picker(HINTS, {}, {"status": "answered"}, agent=True) is None


def test_only_the_candidates_the_answer_names_are_offered_accents_ignored():
    hints = [*HINTS, {"id": 4, "name": "Banh quy bo", "skus": ["TEST-COOKIE-001"]},
             {"id": 6, "name": "Sach ke toan", "skus": []}]
    answer = {"status": "needs_clarification", "answer": "Nếu sản phẩm anh/chị hỏi là Bánh quy bơ thì 8% [C1]."}
    assert [c["id"] for c in offered_picker(hints, {}, answer, agent=True)["candidates"]] == [4]
    by_sku = {"status": "answered", "answer": "Mã TEST-COOKIE-001 là bánh quy [C1]."}
    assert [c["id"] for c in offered_picker(hints, {}, by_sku, agent=True)["candidates"]] == [4]


def test_the_older_path_offers_it_only_when_it_asked_for_the_product():
    assert offered_picker(HINTS, {}, {"status": "answered"}, agent=False) is None
    asked = {"status": "needs_clarification", "clarification_field": "product"}
    assert offered_picker(HINTS, {}, asked, agent=False)["candidates"] == HINTS


def test_no_picker_when_bound_failed_or_without_hints():
    assert offered_picker(HINTS, {"selected_products": [{"id": 9}]}, LAVIE_ANSWER, agent=True) is None
    assert offered_picker(HINTS, {"product_resolution": {"status": "matched"}}, LAVIE_ANSWER, agent=True) is None
    assert offered_picker(HINTS, {}, {**LAVIE_ANSWER, "status": "error"}, agent=True) is None
    assert offered_picker([], {}, LAVIE_ANSWER, agent=True) is None


def test_more_than_ten_candidates_are_cut_and_flagged():
    many = [{"id": n, "name": f"Sản phẩm số {n}", "skus": []} for n in range(1, 13)]
    answer = {"status": "answered", "answer": " ".join(f"Sản phẩm số {n};" for n in range(1, 13))}
    picker = offered_picker(many, {}, answer, agent=True)
    assert len(picker["candidates"]) == 10 and picker["more_candidates"] is True
