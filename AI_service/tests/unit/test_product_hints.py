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


def test_an_answered_agent_turn_offers_the_picker():
    picker = offered_picker(HINTS, {}, {"status": "answered"}, agent=True)
    assert picker == {"status": "ambiguous", "matched_by": "partial", "products": [], "candidates": HINTS,
                      "more_candidates": False}


def test_the_older_path_offers_it_only_when_it_asked_for_the_product():
    assert offered_picker(HINTS, {}, {"status": "answered"}, agent=False) is None
    asked = {"status": "needs_clarification", "clarification_field": "product"}
    assert offered_picker(HINTS, {}, asked, agent=False)["candidates"] == HINTS


def test_no_picker_when_bound_failed_or_without_hints():
    assert offered_picker(HINTS, {"selected_products": [{"id": 9}]}, {"status": "answered"}, agent=True) is None
    assert offered_picker(HINTS, {"product_resolution": {"status": "matched"}}, {"status": "answered"},
                          agent=True) is None
    assert offered_picker(HINTS, {}, {"status": "error"}, agent=True) is None
    assert offered_picker([], {}, {"status": "answered"}, agent=True) is None


def test_more_than_ten_candidates_are_cut_and_flagged():
    many = [{"id": n, "name": f"Sản phẩm {n}", "skus": []} for n in range(1, 13)]
    picker = offered_picker(many, {}, {"status": "answered"}, agent=True)
    assert len(picker["candidates"]) == 10 and picker["more_candidates"] is True
