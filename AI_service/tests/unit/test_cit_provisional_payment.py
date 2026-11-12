"""Quarterly provisional payment (plan 2026-11-12-cit-calculator-chat-phase2 step 5b): the calculator computes no
quarterly number; a CIT turn about a quarter or a month gets the passage the rule store names, pinned for the agent."""

from dataclasses import replace

from app.modules.calculators.domain.cit import evaluate_cit
from app.modules.calculators.domain.rules import PROVISIONAL_PAYMENT
from app.modules.tax_qa.domain.cit_calculation import (
    calculation_block,
    calculation_view,
    cit_applies,
    part_of_year_asked,
)
from app.shared.calculation import CitResult, LegalBasis
from tests.unit.cit_rule_fixtures import rules
from tests.unit.test_cit_chat_calculation import (
    COMPUTED,
    INCOME,
    REVENUE,
    BasisRetrieval,
    FakeCalculator,
    basis_passage,
    calculate,
    cit_state,
    retrieved,
    state,
)
from tests.unit.test_cit_rules import base

QUOTE = ("Người nộp thuế phải tự xác định số thuế, khoản thu khác tạm nộp hằng quý nhưng tổng số thuế, khoản thu khác "
         "đã tạm nộp của 04 quý không được thấp hơn 80% số thuế, khoản thu khác phải nộp theo quyết toán năm của "
         "người nộp thuế tự kê khai")
PROVISIONAL = LegalBasis("d252", "252/2026/NĐ-CP", "Điều 24", "k24", QUOTE)
QUARTER = "Bạn xem thử tính trong quý 3 (tháng 7, tháng 8, tháng 9) thì phải ước tính đóng bao nhiêu thuế TNDN?"


# ---------------------------------------------------------------- calculator: the passage rides along, no number
def test_the_rule_stores_passage_comes_with_every_status():
    for facts in (base(), [f for f in base() if f["field"] != "revenue"], []):
        result = evaluate_cit(facts, 2026, rules())
        assert result.provisional_basis is not None and result.provisional_basis.structure_path == "Điều 24"
    computed = evaluate_cit(base(), 2026, rules())
    assert PROVISIONAL_PAYMENT not in {s.label for s in computed.steps}
    assert "row:" + PROVISIONAL_PAYMENT not in computed.rule_ids  # never a step of the computation


def test_no_passage_without_a_usable_row():
    without = [r for r in rules() if r.rule_key != PROVISIONAL_PAYMENT]
    assert evaluate_cit(base(), 2026, without).provisional_basis is None
    flagged = rules({PROVISIONAL_PAYMENT: ("source_version_changed",)})
    result = evaluate_cit(base(), 2026, flagged)
    assert result.provisional_basis is None and result.status == "computed"  # the computation does not use it
    later = [replace(r, period_from=2027) if r.rule_key == PROVISIONAL_PAYMENT else r for r in rules()]
    assert evaluate_cit(base(), 2026, later).provisional_basis is None


# ---------------------------------------------------------------- tax_qa: which turns are about part of a year
def test_part_of_a_year_is_read_from_the_question_or_a_unit():
    assert part_of_year_asked({"question": QUARTER})
    # feedback 12/11 turn 3: the question names no quarter, the unit rewritten with the conversation does
    follow_up = {"question": "Doanh thu năm của doanh nghiệp khoảng 5 tỷ",
                 "request_units": [{"query": "ước tính thuế TNDN phải đóng trong quý 3 của doanh nghiệp có doanh thu "
                                             "năm khoảng 5 tỷ"}]}
    assert part_of_year_asked(follow_up)
    assert not part_of_year_asked({"question": "Doanh thu năm của doanh nghiệp khoảng 5 tỷ"})
    assert not part_of_year_asked({"question": "thuế TNDN năm 2026 là bao nhiêu", "request_units": [{"query": None}]})


def test_a_cit_turn_about_a_quarter_runs_without_a_figure():
    assert cit_applies(state(question=QUARTER))
    assert not cit_applies(state())
    assert not cit_applies(state(question=QUARTER, tax_type="VAT"))
    assert cit_applies(state(REVENUE))  # unchanged


# ---------------------------------------------------------------- the block
def test_the_block_points_at_the_passage_and_states_no_rule_itself():
    alone = calculation_view(CitResult("missing_inputs", missing_fields=["taxable_income", "revenue"]), 2026, [],
                             provisional="C5")
    block = calculation_block(alone)
    assert "[C5]" in block and "Tạm nộp theo quý" in block
    assert "80%" not in block and "còn thiếu" not in block  # the rule comes from the passage; nothing else shown
    computed = calculation_block(calculation_view(COMPUTED, 2026, ["C7", "C8", "C9"], provisional="C10"))
    assert "Số thuế: 75.000.000 đồng" in computed and "[C10]" in computed and "cả năm" in computed
    assert "Tạm nộp" not in calculation_block(calculation_view(COMPUTED, 2026, ["C7", "C8", "C9"]))
    assert calculation_block(calculation_view(CitResult("missing_inputs"), 2026, [])) == ""


# ---------------------------------------------------------------- the node
class ProvisionalRetrieval(BasisRetrieval):
    async def passages_by_path(self, targets, on_date):
        self.basis_asked = targets
        return [replace(retrieved("252|Điều 24", .9, path="Điều 24", content="Điều 24. " + QUOTE),
                        document_number=document, parent_chunk_id=None, document_type="nghi_dinh",
                        context_role="retrieved")
                if document == "252/2026/NĐ-CP" else basis_passage(document, path) for document, path in targets]


async def test_a_quarter_turn_pins_the_passage_last():
    calculator = FakeCalculator(result=replace(COMPUTED, provisional_basis=PROVISIONAL))
    out = await calculate(calculator, cit_state(question=QUARTER), ProvisionalRetrieval())
    view = out["cit_calculation"]
    assert [s["source"] for s in view["steps"]] == ["C2", "C3", "C4"] and view["provisional_source"] == "C5"
    pinned = out["context_chunks"][-1]
    assert (pinned["label"], pinned["document_number"], pinned["context_role"]) == ("C5", "252/2026/NĐ-CP", "pinned")


async def test_without_a_figure_only_the_passage_is_given():
    empty = CitResult("missing_inputs", missing_fields=["taxable_income", "revenue"], provisional_basis=PROVISIONAL)
    out = await calculate(FakeCalculator(result=empty),
                          cit_state(question=QUARTER, conversation_resolution={"mode": "new_topic",
                                                                               "active_facts": []}),
                          ProvisionalRetrieval())
    assert out["cit_calculation"]["provisional_source"] == "C2"
    assert [c["label"] for c in out["context_chunks"][1:]] == ["C2"]


async def test_a_whole_year_turn_does_not_pin_it():
    calculator = FakeCalculator(result=replace(COMPUTED, provisional_basis=PROVISIONAL))
    retrieval = ProvisionalRetrieval()
    out = await calculate(calculator, cit_state(), retrieval)
    assert out["cit_calculation"]["provisional_source"] is None
    assert ("252/2026/NĐ-CP", "Điều 24") not in retrieval.basis_asked
    assert [f["field"] for f in calculator.calls[0][0]] == [REVENUE["field"], INCOME["field"]]


async def test_a_failed_lookup_leaves_no_label():
    calculator = FakeCalculator(result=replace(COMPUTED, provisional_basis=PROVISIONAL))
    out = await calculate(calculator, cit_state(question=QUARTER), BasisRetrieval(fail=True))
    assert out["cit_calculation"]["provisional_source"] is None
    assert "Tạm nộp" not in calculation_block(out["cit_calculation"])
