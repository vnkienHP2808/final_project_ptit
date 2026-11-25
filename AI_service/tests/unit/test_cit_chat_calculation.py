"""CIT calculator in chat (plan 2026-11-12-cit-calculator-chat): code computes the amount, the agent explains it."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.modules.tax_qa.domain.cit_calculation import (
    calculation_block,
    calculation_known,
    calculation_view,
    cit_applies,
    cit_facts,
    cit_tax_year,
    guaranteed_statement,
)
from app.modules.tax_qa.workflows import graph as graph_module
from app.modules.tax_qa.workflows.agent_answer import quoted_chunks
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import cit_calculation as node_module
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.shared.calculation import CalculationStep, CalculatorUnavailable, CitResult, LegalBasis, UsedInput
from app.shared.errors import RetrievalError
from tests.conftest import FakeLLMGateway
from tests.unit.test_agent_answer import INVOICE_Q, agent_deps, agent_state, chunk, st, turn, verdicts
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, request, retrieved

ON = date(2026, 11, 12)


def fact(field, quote, period=None, assertion="reported", turn="t1", fact_id=None, superseded_by=None):
    return {"fact_id": fact_id or f"{field}-{turn}", "source_turn_id": turn, "field": field, "period": period,
            "assertion": assertion, "quote": quote, "superseded_by": superseded_by, "replaces_fact_ids": []}


def state(*facts, tax_type="CIT", units=(), **extra):
    return {"on_date": ON, "tax_type": tax_type, "request_units": list(units), "current_turn_id": "t2",
            "conversation_resolution": {"mode": "follow_up", "active_facts": list(facts)}, **extra}


REVENUE = fact("revenue", "Tổng doanh thu năm 2025 là 2,5 tỷ đồng", "năm 2025")
INCOME = fact("taxable_income", "Thu nhập tính thuế năm 2026 là 500 triệu đồng", "năm 2026", turn="t2")


# --------------------------------------------------------------------------- facts, year, when to run

def test_facts_keep_cit_fields_and_the_users_words():
    facts = cit_facts(state(REVENUE, INCOME, fact("product_form", "lá trà phơi khô")))
    assert [f["field"] for f in facts] == ["revenue", "taxable_income"]
    assert facts[0] == {"fact_id": "revenue-t1", "field": "revenue", "period": "năm 2025", "assertion": "reported",
                        "quote": REVENUE["quote"], "superseded": False, "superseded_by": None}


def test_a_replaced_fact_is_marked_superseded():
    facts = cit_facts(state({**REVENUE, "superseded_by": "x"}))
    assert facts[0]["superseded"] is True


def test_periods_are_passed_as_the_user_wrote_them():
    # The calculator reads explicit years only and refuses the rest (spec 2026-10-29 §6): code never rewrites them.
    relative = fact("revenue", "Doanh thu năm trước là 30 tỷ đồng", "năm trước")
    assert cit_facts(state(relative))[0]["period"] == "năm trước"


def test_flag_facts_split_from_one_turn_are_read_together():
    split = [fact("related_party", "Công ty không phải là công ty con", fact_id="a"),
             fact("related_party", "không có quan hệ liên kết", fact_id="b")]
    facts = cit_facts(state(REVENUE, *split))
    joined = "Công ty không phải là công ty con, không có quan hệ liên kết"
    assert [(f["field"], f["quote"]) for f in facts] == [("revenue", REVENUE["quote"]), ("related_party", joined)]
    # Another turn, or a replaced fact, stays apart: a correction is not merged into what it corrects.
    other = fact("related_party", "có quan hệ liên kết", turn="t2", fact_id="c")
    assert len(cit_facts(state(*split, other))) == 2
    assert len(cit_facts(state(split[0], {**split[1], "superseded_by": "z"}))) == 2


def test_tax_year_comes_from_taxable_income_else_the_question_date():
    assert cit_tax_year(cit_facts(state(REVENUE, INCOME)), ON) == 2026
    assert cit_tax_year(cit_facts(state(fact("taxable_income", "500 triệu"))), ON) == 2026
    # A revenue year never sets it: "năm nay doanh thu tăng lên 55 tỷ" asks about this year, not the next.
    this_year = fact("revenue", "Nếu năm 2026 doanh thu 55 tỷ", "năm 2026")
    assert cit_tax_year(cit_facts(state(this_year)), ON) == 2026
    # Two income years: the latest the user gave wins (a follow-up with new figures).
    later = fact("taxable_income", "thu nhập tính thuế năm 2027 là 800 triệu", "năm 2027", turn="t3")
    assert cit_tax_year(cit_facts(state(INCOME, later)), ON) == 2027


def test_runs_only_for_cit_with_a_figure():
    assert cit_applies(state(REVENUE))
    assert cit_applies(state(INCOME, tax_type=None, units=[{"tax_type": "CIT"}]))
    assert not cit_applies(state(REVENUE, tax_type="VAT"))
    assert not cit_applies(state(fact("related_party", "không có quan hệ liên kết")))
    assert not cit_applies({"on_date": ON, "tax_type": "CIT"})


# --------------------------------------------------------------------------- the result shown to the agent

BASIS = [LegalBasis("d1", "113/VBHN-VPQH", "Điều 10", "k10", "Thuế suất 15% áp dụng đối với doanh nghiệp có tổng "
                    "doanh thu năm không quá 03 tỷ đồng."),
         LegalBasis("d2", "19/VBHN-BTC", "Điều 11 > Khoản 4", "k11", "không áp dụng đối với công ty con"),
         LegalBasis("d1", "113/VBHN-VPQH", "Điều 11", "k12", "Số thuế thu nhập doanh nghiệp phải nộp trong kỳ tính "
                    "thuế được tính bằng thu nhập tính thuế nhân với thuế suất")]
STEPS = [CalculationStep("Xác định thuế suất", "f", "2.500.000.000 đồng", "15%", 0),
         CalculationStep("Điều kiện loại trừ", "f", "không", "không loại trừ", 1),
         CalculationStep("Tính số thuế", "f", "500.000.000 đồng × 15%", "75.000.000 đồng", 2)]
COMPUTED = CitResult("computed", Decimal("0.15"), Decimal(75000000),
                     [UsedInput("revenue-t1", "revenue", 2025, Decimal(2500000000))], [], [], "reported", ["r1"],
                     BASIS, STEPS, ["incentives_not_considered"])
LABELS = ["C7", "C8", "C9"]


def test_the_view_names_each_step_with_its_label_and_formats_numbers():
    view = calculation_view(COMPUTED, 2026, LABELS)
    assert view["status"] == "computed" and view["rate"] == "15%" and view["amount"] == "75.000.000 đồng"
    assert view["steps"][2] == {"label": "Tính số thuế", "substituted": "500.000.000 đồng × 15%",
                                "result": "75.000.000 đồng", "source": "C9", "quote": BASIS[2].source_quote}


def test_the_block_tells_the_agent_to_use_these_numbers_only():
    block = calculation_block(calculation_view(COMPUTED, 2026, LABELS))
    assert "KẾT QUẢ TÍNH THUẾ TNDN BẰNG CODE" in block and "không tự tính" in block
    assert "500.000.000 đồng × 15% = 75.000.000 đồng [C9]" in block and "Năm tính thuế: 2026" in block
    assert calculation_block(None) == ""


def test_missing_inputs_are_named_for_the_year_asked():
    view = calculation_view(CitResult("missing_inputs", Decimal("0.17"), None, missing_fields=[
        "taxable_income", "revenue", "related_party"], legal_basis=BASIS[:1]), 2026, ["C7"])
    block = calculation_block(view)
    assert "thu nhập tính thuế năm 2026" in block and "tổng doanh thu năm 2025" in block
    assert "quan hệ liên kết" in block and "17%" in block and "Số thuế" not in block


def test_a_calculation_that_established_nothing_is_not_shown():
    # The reader refused the user's figures: its "missing" would make the agent ask for what was already given.
    view = calculation_view(CitResult("missing_inputs", None, None, missing_fields=["taxable_income", "revenue"]),
                            2026, [])
    assert calculation_block(view) == ""
    expert = calculation_view(CitResult("needs_expert", expert_reasons=["new_business"]), 2026, [])
    assert "mới thành lập" in calculation_block(expert)


def test_assumed_or_approximate_inputs_are_labelled():
    view = calculation_view(COMPUTED.__class__(**{**COMPUTED.__dict__, "basis": "hypothetical",
                                                  "warnings": ["approximate_input"]}), 2026, LABELS)
    assert "theo giả định" in view["qualifier"] and "ước lượng" in view["qualifier"]


def test_the_calculators_numbers_count_as_known():
    known = calculation_known(calculation_view(COMPUTED, 2026, LABELS))
    assert "75.000.000 đồng" in known and "2.500.000.000 đồng" in known


# --------------------------------------------------------------------------- the amount is always shown

CHUNKS = [{"label": "C9", "quotes": ["Điều 11. Phương pháp tính thuế",
                                     "1. Số thuế thu nhập doanh nghiệp phải nộp trong kỳ tính thuế được tính bằng thu "
                                     "nhập tính thuế nhân với thuế suất, trừ trường hợp quy định tại khoản 2."]}]


def test_code_adds_the_amount_when_no_statement_states_it():
    view = calculation_view(COMPUTED, 2026, LABELS)
    added = guaranteed_statement(view, [{"text": "Thuế suất là 15%.", "refs": [["C7", 1]], "quotes": ["q"]}], CHUNKS)
    assert added == {"text": "Số thuế TNDN năm 2026 ước tính: 500.000.000 đồng × 15% = 75.000.000 đồng.",
                     "refs": [["C9", 2]], "quotes": [CHUNKS[0]["quotes"][1]]}


def test_no_statement_is_added_when_the_answer_states_the_amount():
    view = calculation_view(COMPUTED, 2026, LABELS)
    kept = [{"text": "Số thuế phải nộp là 75 triệu đồng.", "refs": [["C9", 2]], "quotes": ["q"]}]
    assert guaranteed_statement(view, kept, CHUNKS) is None


def test_no_statement_without_a_computed_amount_or_a_citable_source():
    missing = calculation_view(CitResult("missing_inputs", None, None, missing_fields=["taxable_income"]), 2026, [])
    assert guaranteed_statement(missing, [], CHUNKS) is None
    assert guaranteed_statement(calculation_view(COMPUTED, 2026, LABELS), [], []) is None


# --------------------------------------------------------------------------- node, agent and graph (flag on)

FORMULA = ("Điều 11. Phương pháp tính thuế\n1. Số thuế thu nhập doanh nghiệp phải nộp trong kỳ tính thuế được tính "
           "bằng thu nhập tính thuế nhân với thuế suất, trừ trường hợp quy định tại khoản 2 Điều này.")


class FakeCalculator:
    """Returns `result`, or each of `results` in turn; records (facts, tax_year) and the current_year passed."""

    def __init__(self, result=COMPUTED, fail=None, results=None):
        self.result, self.fail, self.calls, self.current_years = result, fail, [], []
        self.results = list(results or [])

    async def compute(self, facts, tax_year, current_year=None):
        self.calls.append((facts, tax_year))
        self.current_years.append(current_year)
        if self.fail:
            raise self.fail
        return self.results.pop(0) if self.results else self.result


def basis_passage(document, path):
    quote = next(b.source_quote for b in BASIS if b.structure_path == path)
    text = FORMULA if path == "Điều 11" else f"{path}. {quote}"
    return replace(retrieved(f"{document}|{path}", .9, path=path, content=text), document_number=document,
                   parent_chunk_id=None, document_type="luat", context_role="retrieved")


class BasisRetrieval(FakeRetrieval):
    def __init__(self, candidates=(), fail=False):
        super().__init__(list(candidates))
        self.basis_fail, self.basis_asked = fail, None

    async def passages_by_path(self, targets, on_date):
        self.basis_asked = targets
        if self.basis_fail:
            raise RetrievalError("down")
        return [basis_passage(document, path) for document, path in targets]


def calc_deps(gateway, retrieval, calculator, **settings):
    d = agent_deps(gateway, retrieval, **{"tax_qa_cit_calculator_enabled": True, **settings})
    d.cit_calculator = calculator
    return d


def cit_state(**extra):
    return agent_state(**{"tax_type": "CIT",
                          "conversation_resolution": {"mode": "follow_up", "active_facts": [REVENUE, INCOME]},
                          **extra})


async def calculate(calculator, state=None, retrieval=None, **settings):
    nodes = make_nodes(calc_deps(FakeLLMGateway({}), retrieval or BasisRetrieval(), calculator, **settings), None)
    return await nodes["cit_calculate"](state or cit_state())


async def test_the_node_computes_from_the_facts_and_pins_each_steps_source():
    calculator = FakeCalculator()
    out = await calculate(calculator)
    facts, year = calculator.calls[0]
    assert calculator.current_years == [2026]  # the question date's year: relative periods are read
    assert year == 2026 and [f["field"] for f in facts] == ["revenue", "taxable_income"]
    view = out["cit_calculation"]
    assert view["status"] == "computed" and [s["source"] for s in view["steps"]] == ["C2", "C3", "C4"]
    pinned = out["context_chunks"][1:]
    assert [c["label"] for c in pinned] == ["C2", "C3", "C4"] and {c["context_role"] for c in pinned} == {"pinned"}


@pytest.mark.parametrize("state", [cit_state(tax_type="VAT"), agent_state(tax_type="CIT")])
async def test_no_calculation_without_a_cit_figure(state):
    calculator = FakeCalculator()
    assert await calculate(calculator, state) == {} and calculator.calls == []


async def test_the_flag_off_or_no_calculator_does_nothing():
    calculator = FakeCalculator()
    assert await calculate(calculator, tax_qa_cit_calculator_enabled=False) == {} and calculator.calls == []
    assert await calculate(None) == {}


@pytest.mark.parametrize("error", [CalculatorUnavailable("db"), ValueError("bad rule row"), TimeoutError()])
async def test_a_failed_calculation_leaves_the_turn_as_without_the_flag(error):
    assert await calculate(FakeCalculator(fail=error)) == {}


async def test_a_failed_lookup_keeps_the_result_without_citable_steps():
    out = await calculate(FakeCalculator(), retrieval=BasisRetrieval(fail=True))
    assert out["cit_calculation"]["amount"] == "75.000.000 đồng" and "context_chunks" not in out
    assert {s["source"] for s in out["cit_calculation"]["steps"]} == {None}


async def test_a_source_already_in_context_is_not_pinned_twice():
    context = [chunk("C1"), {**chunk("C2", content=FORMULA, chunk_id="k2", path="Điều 11"),
                             "document_number": "113/VBHN-VPQH"}]
    out = await calculate(FakeCalculator(), cit_state(context_chunks=context))
    assert out["cit_calculation"]["steps"][2]["source"] == "C2"
    assert [c["label"] for c in out["context_chunks"][2:]] == ["C3", "C4"]


VIEW = calculation_view(COMPUTED, 2026, ["C7", "C8", "C9"])
AMOUNT = st("Số thuế phải nộp là 75.000.000 đồng.", ("C1", INVOICE_Q))


async def test_the_agent_sees_the_result_and_may_state_its_amount():
    gateway = FakeLLMGateway({"answer": [turn(statements=[AMOUNT])], "verify": [verdicts(True), verdicts(True)]})
    nodes = make_nodes(calc_deps(gateway, BasisRetrieval(), FakeCalculator()), None)
    state = cit_state(cit_calculation=VIEW)
    out = await nodes["agent_research"](state)
    assert "KẾT QUẢ TÍNH THUẾ TNDN BẰNG CODE" in gateway.calls[0]["user"]
    checked = await nodes["agent_check"]({**state, **out})
    assert [k["text"] for k in checked["agent_kept"]] == [AMOUNT["text"]]
    # The same figure without the calculator is the model's own arithmetic: removed.
    plain = await nodes["agent_check"]({**agent_state(), **out})
    assert plain["agent_kept"] == [] and plain["agent_dropped"][0]["reason"] == "amount_not_in_quotes"


def respond_state(view, statements):
    chunks = quoted_chunks([chunk("C1"), chunk("C9", content=FORMULA, chunk_id="k12", path="Điều 11")])
    kept = [{"text": s["text"], "refs": [["C1", INVOICE_Q]], "quotes": [chunks[0]["quotes"][INVOICE_Q - 1]]}
            for s in statements]
    return agent_state(agent_chunks=chunks, agent_turn=turn(statements=statements), agent_kept=kept,
                       agent_dropped=[], agent_searches=[], cit_calculation=view,
                       agent_review={"verdicts": [], "flagged": [], "revised": False})


async def respond(view, statements=()):
    nodes = make_nodes(calc_deps(FakeLLMGateway({}), BasisRetrieval(), FakeCalculator()), None)
    return (await nodes["agent_respond"](respond_state(view, list(statements))))["response"]


RATE = st("Thuế suất áp dụng là 15%.", ("C1", INVOICE_Q))


async def test_the_answer_always_states_the_computed_amount():
    out = await respond(VIEW, [RATE])
    assert out["status"] == "answered"
    assert out["answer"].endswith("500.000.000 đồng × 15% = 75.000.000 đồng. [C9]")
    assert "k12" in {c["chunk_id"] for c in out["citations"]}
    assert out["citation_check"]["calculator"]["statement_added"] is True
    stated = await respond(VIEW, [AMOUNT])
    assert stated["answer"].count("75.000.000") == 1
    assert stated["citation_check"]["calculator"]["statement_added"] is False


async def test_a_calculation_needing_an_expert_says_why():
    view = calculation_view(CitResult("needs_expert", expert_reasons=["related_party_condition"]), 2026, [])
    out = await respond(view, [RATE])
    assert out["needs_expert"] is True and any("quan hệ liên kết" in c for c in out["caveats"])
    assert "75.000.000" not in out["answer"]


async def test_without_the_calculation_the_response_is_unchanged():
    out = await respond(None, [RATE])
    assert "calculator" not in out["citation_check"]


async def test_the_graph_calculates_even_when_the_search_finds_nothing(monkeypatch):
    def applies(state):  # the rewrite that files facts is outside this test
        return True

    monkeypatch.setattr(graph_module, "cit_applies", applies)
    monkeypatch.setattr(node_module, "cit_applies", applies)
    monkeypatch.setattr(node_module, "cit_facts", lambda state: [])
    gateway = base_gateway(answer=turn(statements=[]), verify=verdicts(True))
    calculator = FakeCalculator()
    result = await run_tax_qa(request("Tính thuế TNDN năm 2026 giúp tôi"),
                              calc_deps(gateway, BasisRetrieval(), calculator))
    assert calculator.calls and result["status"] == "answered"
    assert "75.000.000 đồng" in result["answer"]
    agent_user = next(c["user"] for c in gateway.calls if c["schema"] == "AgentTurn")
    assert "KẾT QUẢ TÍNH THUẾ TNDN BẰNG CODE" in agent_user and "nhân với thuế suất" in agent_user


async def test_the_graph_without_a_cit_figure_never_calls_the_calculator():
    gateway = base_gateway(answer=lambda user: turn(statements=[]), verify=verdicts(True))
    calculator = FakeCalculator()
    await run_tax_qa(request(), calc_deps(gateway, BasisRetrieval([retrieved("chunk-a", .8)]), calculator))
    assert calculator.calls == []
