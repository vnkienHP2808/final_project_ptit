"""Thinking-panel lines made by code from node results (plan 2026-11-14-chat-thinking-steps)."""

from app.modules.tax_qa.workflows.progress_details import describe, documents, listing

DRAFT = "Thuế suất GTGT của nước uống đóng chai là 10%"


def test_intent_names_the_tax_only_for_a_tax_question():
    assert describe("classify_intent", {}, {"intent": "tax_question", "tax_type": "VAT"}) == [
        "Câu hỏi về thuế giá trị gia tăng"]
    assert describe("classify_intent", {}, {"intent": "conversation", "tax_type": None}) == []
    assert describe("classify_intent", {}, {"intent": "tax_question", "tax_type": "OTHER"}) == []


def test_rewrite_counts_parts_only_when_there_are_several():
    assert describe("rewrite_query", {}, {"request_units": [{}, {}]}) == ["Tách thành 2 ý cần trả lời"]
    assert describe("rewrite_query", {}, {"request_units": [{}]}) == []


def test_products_are_named():
    state = {"selected_products": [{"name": f"SP{i}"} for i in range(1, 6)]}
    assert describe("bind_task_context", state, {}) == ["Sản phẩm đang hỏi: SP1, SP2, SP3 và 2 sản phẩm khác"]
    assert describe("bind_task_context", {}, {}) == []


def test_retrieve_counts_candidates_and_says_when_none_was_found():
    assert describe("retrieve", {}, {"candidates": [object()] * 12}) == ["Tìm được 12 đoạn văn bản liên quan"]
    assert describe("retrieve", {}, {"candidates": []}) == ["Chưa tìm thấy đoạn văn bản phù hợp"]
    assert describe("retrieve", {}, {"response": {"status": "error"}}) == []


def test_documents_keep_first_order_and_listing_folds_the_rest():
    chunks = [{"document_number": n} for n in ("A", "B", "A", "", "C", "D")]
    assert documents(chunks) == ["A", "B", "C", "D"]
    assert documents(chunks, already=[{"document_number": "A"}]) == ["B", "C", "D"]
    assert listing(["A", "B", "C", "D", "E"]) == "A, B, C và 2 văn bản khác"


def test_later_searches_report_only_new_passages():
    state = {"context_chunks": [{"chunk_id": "1", "document_number": "A"}]}
    result = {"context_chunks": [*state["context_chunks"], {"chunk_id": "2", "document_number": "B"}]}
    assert describe("retrieve_branches", state, result) == ["Đọc thêm 1 đoạn từ B"]
    assert describe("repair_retrieval", state, {"context_chunks": state["context_chunks"]}) == []


def test_research_counts_statements_but_never_shows_them():
    lines = describe("agent_research", {}, {"agent_turn": {"statements": [{"text": DRAFT}] * 3,
                                                           "clarification": None}})
    assert lines == ["Soạn xong bản nháp gồm 3 ý"]
    assert describe("agent_research", {}, {"agent_turn": {"statements": [], "clarification": "Hỏi?"}}) == [
        "Thiếu một dữ kiện quyết định, sẽ hỏi lại"]


def test_check_reports_quote_matches_and_the_checker_verdict_without_draft_text():
    kept = [{"text": DRAFT}] * 3
    result = {"agent_kept": kept, "agent_dropped": [{"text": DRAFT, "reason": "quote"}],
              "agent_review": {"verdicts": [{}], "flagged": [{"statement": 1, "text": DRAFT, "problem": "sai"}],
                               "uncovered": ["Lavie"]}}
    lines = describe("agent_check", {}, result)
    assert lines == ["Đối chiếu trích dẫn: 3/4 ý khớp câu trong văn bản", "Bộ kiểm tra đánh dấu 1 ý cần sửa",
                     "Còn 1 sản phẩm chưa được nhắc tới"]
    assert not any(DRAFT in line or "10%" in line for line in lines)
    ok = describe("agent_check", {}, {"agent_kept": kept, "agent_dropped": [],
                                      "agent_review": {"verdicts": [{}], "flagged": []}})
    assert ok == ["Đối chiếu trích dẫn: 3/3 ý khớp câu trong văn bản", "Bộ kiểm tra: các ý đều có căn cứ"]
    failed = describe("agent_check", {}, {"agent_kept": kept, "agent_review": {"failed": True, "flagged": []}})
    assert failed[-1] == "Bộ kiểm tra chưa chạy được"


def test_revise_vat_and_cit_lines():
    assert describe("agent_revise", {}, {"agent_review": {"revised": True}}) == [
        "Đã sửa lại câu trả lời theo góp ý của bước kiểm tra"]
    assert describe("agent_revise", {}, {"agent_review": {"revise_skipped": "time_budget"}}) == [
        "Không kịp sửa trong thời gian cho phép"]
    assert describe("pin_vat_rules", {}, {"vat_rules": {"labels": ["C9"]}}) == [
        "Gắn quy định thuế suất GTGT áp cho sản phẩm"]
    assert describe("pin_vat_rules", {}, {}) == []
    assert describe("cit_calculate", {}, {"cit_calculation": {"tax": "75000000"}}) == [
        "Tính thuế TNDN bằng công thức theo biểu thuế suất trong kho luật"]
    assert describe("cit_calculate", {}, {}) == []


def test_unknown_nodes_and_non_dict_results_give_nothing():
    assert describe("agent_respond", {}, {"response": {}}) == []
    assert describe("retrieve", {}, None) == []
