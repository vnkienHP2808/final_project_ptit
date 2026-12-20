"""Report "Cải thiện trợ lý thuế sau đo lần hai", 0 USD checks 23/11: act_02 and the 2027 group failed on one root, the
answer hedging a product's VAT class instead of concluding its usual form (and act_03 writing "Em không thể đề xuất",
after which the action check proposed nothing). Prompt v8 concludes the usual case of an ERP product first; code drops
what the answer says about proposals or changing ERP data."""

from app.modules.tax_qa.workflows.agent_answer import AgentTurn, without_action_talk
from app.prompts.registry import render_prompt
from tests.conftest import FakeLLMGateway
from tests.unit.test_agent_actions_loop import CHECK, NOT_NEEDED, FakeActions, research, state
from tests.unit.test_agent_answer import INVOICE_Q, ToolGateway, answer, st

V8 = {"tax_qa_agent_prompt_version": "v8"}
TALK = answer(statements=[
    st("Em không thể đề xuất đổi thuế suất của sản phẩm sang 10% chỉ từ thông tin hiện có: căn cứ chỉ quy định 10% "
       "cho hàng hóa không thuộc diện 0% hoặc 5%.", ("C1", INVOICE_Q)),
    st("Được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))],
    missing=["Em hiện chưa thể tạo đề xuất cập nhật thuế suất trong ERP.",
             "Nguồn không quy định thủ tục cập nhật thuế suất sản phẩm trong ERP.",
             "Mức thu lệ phí do Hội đồng nhân dân tỉnh quyết định."])


def test_the_filter_drops_proposal_talk_and_keeps_the_law():
    out = without_action_talk(AgentTurn.model_validate({**TALK, "searches": []}))
    assert [s.text for s in out.statements] == [
        "căn cứ chỉ quy định 10% cho hàng hóa không thuộc diện 0% hoặc 5%.", "Được khấu trừ khi có hóa đơn hợp pháp."]
    assert out.statements[0].evidence == out.statements[1].evidence  # the evidence stays with what is left
    assert out.missing == ["Mức thu lệ phí do Hội đồng nhân dân tỉnh quyết định."]


def test_the_filter_keeps_sentences_about_the_rate_itself():
    kept = ["Mức 10% đang khai báo trong ERP chưa đúng, mức áp dụng là 8%.",
            "Không thể xác nhận mức 10% là đúng khi chưa biết thành phần sản phẩm.",
            "Doanh nghiệp đề nghị cơ quan thuế hoàn thuế theo mẫu."]
    turn = AgentTurn.model_validate({**answer(statements=[st(t, ("C1", 1)) for t in kept]), "searches": []})
    assert [s.text for s in without_action_talk(turn).statements] == kept


async def test_v8_filters_the_answer_before_the_action_check_reads_it():
    gateway = ToolGateway([TALK], answer=[NOT_NEEDED])
    out = await research(gateway, state(), actions=FakeActions(), **V8, **CHECK)
    [check] = [c for c in gateway.calls if c["schema"] == "ActionCheck"]
    assert "không thể đề xuất" not in check["user"] and "căn cứ chỉ quy định 10%" in check["user"]
    assert out["agent_turn"]["missing"] == ["Mức thu lệ phí do Hội đồng nhân dân tỉnh quyết định."]


async def test_v7_keeps_the_answer_as_the_model_wrote_it():
    gateway = ToolGateway([TALK], answer=[NOT_NEEDED])
    out = await research(gateway, state(), actions=FakeActions(), tax_qa_agent_prompt_version="v7", **CHECK)
    assert out["agent_turn"]["statements"][0]["text"].startswith("Em không thể đề xuất")


def test_the_v8_prompts_conclude_the_usual_form_of_an_erp_product_first():
    for name in ("agent_answer", "agent_revise"):
        system, _ = render_prompt(name, "v8", fields="", on_date="2027-01-15", company="", question="q", context="",
                                  previous="{}", notes="")
        assert "dạng thông thường của loại" in system and "Chỉ không kết luận khi tên và mô tả" in system


async def test_v8_keeps_the_unflagged_statements_when_the_revision_answers_nothing():
    # 23/11 act_04 run 2: three statements kept, one flagged, the revision returned none -> insufficient_evidence.
    from tests.unit.test_agent_answer import GOOD, WIDE, checked_state, run
    review = {"verdicts": [], "flagged": [{"statement": 2, "text": WIDE["text"], "problem": "x"}], "revised": False}
    kept = [{"text": GOOD["text"], "refs": [["C1", INVOICE_Q]], "quotes": ["q"]},
            {"text": WIDE["text"], "refs": [["C1", INVOICE_Q]], "quotes": ["q"]}]
    empty = answer(statements=[], missing=["Không có nguồn."])
    for version, expected in (("v8", [GOOD["text"]]), ("v7", [])):
        state = checked_state([GOOD, WIDE], agent_review=review, agent_kept=kept)
        out = await run("agent_revise", FakeLLMGateway({"answer": [empty]}), state,
                        tax_qa_agent_prompt_version=version)
        assert [k["text"] for k in out.get("agent_kept", [])] == expected, out


def test_a_label_without_its_number_is_refused_and_the_pattern_reaches_the_provider():
    # 23/11 retail_013: every reference read "label": "C"; code then dropped every statement.
    import json

    import pytest
    from pydantic import ValidationError

    from app.infrastructure.llm.gateway import response_format_for
    from app.modules.tax_qa.workflows.agent_answer import LABEL_PATTERN, AgentAnswer, Ref
    with pytest.raises(ValidationError):
        Ref.model_validate({"label": "C", "quote_index": 1})
    assert Ref.model_validate({"label": "C12", "quote_index": 1}).label == "C12"
    assert json.dumps(LABEL_PATTERN) in json.dumps(response_format_for(AgentAnswer))


async def test_v10_revision_keeps_the_related_gaps_and_the_answer_stays_off_the_expert_list():
    from tests.unit.test_agent_answer import GOOD, WIDE, checked_state, run
    review = {"verdicts": [], "flagged": [{"statement": 2, "text": WIDE["text"], "problem": "x"}], "revised": False}
    state = checked_state([GOOD, WIDE], agent_review=review)
    state["agent_turn"] = {**state["agent_turn"], "missing_related": []}
    revised = {**answer(statements=[GOOD]), "missing_related": ["Kê khai khoản được miễn"]}
    out = await run("agent_revise", FakeLLMGateway({"answer": [revised]}), state, tax_qa_agent_prompt_version="v10")
    assert out["agent_turn"]["missing_related"] == ["Kê khai khoản được miễn"]
    assert out["agent_turn"]["missing"] == []
