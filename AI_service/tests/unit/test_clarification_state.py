"""The field a clarification waits for is structured state; the template text is only read for old sessions."""

from app.modules.tax_qa.domain.clarification import QUESTIONS, asked_field, asking
from app.modules.tax_qa.domain.query import answered_product_field, focused_request
from app.modules.tax_qa.domain.task_context import task_for_turn


def saved(field, content="Trà xanh bên anh là lá trà chỉ sơ chế hay đã chế biến?"):
    task = {"root_turn_ids": ["u1"], "entity_refs": [], "pending_field": field}
    return {"role": "assistant", "content": content,
            "conversation_state": {"requests": [{"turn_id": "u1", "question": "q", "task": task}]}}


def test_saved_frame_names_the_field_whatever_the_wording():
    assert asked_field(saved("product_form")) == "product_form"


def test_saved_frame_without_a_field_is_not_pending_even_if_it_quotes_a_template():
    assert asked_field(saved(None, content=QUESTIONS["tax_method"])) is None


def test_session_saved_before_frames_is_read_from_the_template():
    legacy = {"role": "assistant", "content": "Em cần làm rõ. " + QUESTIONS["business_type"]}
    assert asked_field(legacy) == "business_type"
    assert asked_field({"role": "assistant", "content": "Câu trả lời thường."}) is None


def test_unknown_saved_field_is_ignored():
    assert asked_field(saved("not_a_field")) is None


def test_task_frame_takes_the_field_from_the_result_not_the_text():
    result = {"status": "needs_clarification", "clarification": "Câu hỏi viết riêng cho trường hợp này?",
              "clarification_field": "product_form"}
    assert task_for_turn("u2", [], {}, result)["pending_field"] == "product_form"


def test_task_frame_still_reads_results_built_from_a_template():
    assert task_for_turn("u2", [], {}, {"clarification": QUESTIONS["revenue"]})["pending_field"] == "revenue"


def test_asking_returns_text_and_field():
    assert asking("revenue") == {"clarification": QUESTIONS["revenue"], "clarification_field": "revenue"}


def test_product_reply_follows_a_reworded_saved_question():
    state = {"question": "đã sao vò", "history": [{"role": "user", "content": "Trà xanh thuế GTGT bao nhiêu?"},
                                                 saved("product_form")]}
    assert answered_product_field(state, "product_form") is (answered_product_field(
        {**state, "history": [state["history"][0], {"role": "assistant", "content": QUESTIONS["product_form"]}]},
        "product_form"))
    assert focused_request(state)["clarification_field"] == "product_form"
