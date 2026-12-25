"""CIT calculator in chat, phase 2 (plan 2026-11-12-cit-calculator-chat-phase2): relative tax years, an undated
revenue read as the prior year's on a stated condition, and the conditional tier rate."""

from decimal import Decimal

from app.modules.tax_qa.domain.cit_calculation import (
    assumed_revenue,
    calculation_block,
    calculation_known,
    calculation_view,
    cit_facts,
    cit_tax_year,
    guaranteed_statement,
)
from app.shared.calculation import CitResult
from tests.unit.test_cit_chat_calculation import (
    BASIS,
    COMPUTED,
    INCOME,
    ON,
    REVENUE,
    FakeCalculator,
    calculate,
    cit_state,
    fact,
    respond,
    state,
)

PER_YEAR = fact("revenue", "Doanh thu năm của doanh nghiệp khoảng 5 tỷ", "năm", turn="t3")  # feedback, live 12/11
LAST_YEAR = fact("revenue", "Doanh thu năm trước của công ty là 30 tỷ đồng", "năm trước")    # accounting turn 06
CONDITIONAL = CitResult("missing_inputs", conditional_rate=Decimal("0.17"), missing_fields=["related_party"],
                        warnings=["approximate_input"], legal_basis=BASIS[:2], rule_ids=["r1", "r2"])


def test_this_years_income_sets_the_tax_year_and_last_year_does_not():
    this_year = fact("taxable_income", "thu nhập tính thuế năm nay là 500 triệu", "năm nay")
    assert cit_tax_year(cit_facts(state(this_year)), ON) == 2026
    last_year = fact("taxable_income", "thu nhập tính thuế năm trước là 500 triệu", "năm trước")
    assert cit_tax_year(cit_facts(state(last_year)), ON) == 2026  # "năm trước" of what? the question date's year
    assert cit_tax_year(cit_facts(state(fact("taxable_income", "200 triệu", "quý 3 năm 2027"))), ON) == 2026


def test_one_undated_revenue_is_assumed_to_be_the_prior_years():
    facts = cit_facts(state(PER_YEAR))
    assumed, quote = assumed_revenue(facts, 2026, 2026)
    assert quote == PER_YEAR["quote"] and assumed[0]["period"] == "năm 2025"
    assert assumed[0]["assertion"] == "reported" and facts[0]["period"] == "năm"  # the user's facts are not changed


def test_no_assumption_when_the_prior_year_is_given_or_undated_figures_disagree():
    assert assumed_revenue(cit_facts(state(PER_YEAR, REVENUE)), 2026, 2026) is None
    assert assumed_revenue(cit_facts(state(PER_YEAR, LAST_YEAR)), 2026, 2026) is None
    other = fact("revenue", "doanh thu khoảng 2 tỷ", None, turn="t4")
    assert assumed_revenue(cit_facts(state(PER_YEAR, other)), 2026, 2026) is None
    assert assumed_revenue(cit_facts(state(fact("revenue", "doanh thu quý 3 là 2 tỷ", "quý 3"))), 2026, 2026) is None


def test_the_conditional_rate_reaches_the_agent_with_its_condition():
    view = calculation_view(CONDITIONAL, 2026, ["C7", "C8"])
    assert (view["rate"], view["conditional_rate"]) == (None, "17%")
    block = calculation_block(view)
    assert "Thuế suất theo bậc doanh thu: 17%, chỉ áp dụng khi doanh nghiệp không là công ty con" in block
    assert "[C7]" in block and "Thuế suất đã xác định" not in block
    assert "17%" in calculation_known(view)


def test_the_assumption_is_shown_and_qualifies_the_amount():
    view = calculation_view(COMPUTED, 2026, ["C7", "C8", "C9"], assumed=PER_YEAR["quote"])
    assert view["assumption"] == {"quote": PER_YEAR["quote"], "year": 2025}
    block = calculation_block(view)
    assert "coi đó là tổng doanh thu năm 2025" in block
    # only the header (line 1) names the internal part, to tell the agent not to
    assert not any("máy tính" in line.lower() for line in block.splitlines()[2:])
    assert f"nếu \"{PER_YEAR['quote']}\" là tổng doanh thu năm 2025" in view["qualifier"]
    chunks = [{"label": "C9", "quotes": [BASIS[-1].source_quote]}]
    statement = guaranteed_statement(view, [], chunks)
    assert statement["text"].startswith(f"Số thuế TNDN năm 2026 ước tính (nếu \"{PER_YEAR['quote']}\"")


async def test_the_node_computes_again_on_the_assumption():
    first = CitResult("missing_inputs", missing_fields=["taxable_income", "revenue"])
    calculator = FakeCalculator(results=[first, CONDITIONAL])
    out = await calculate(calculator, cit_state(conversation_resolution={"mode": "follow_up",
                                                                         "active_facts": [PER_YEAR]}))
    assert [[f["period"] for f in facts] for facts, _ in calculator.calls] == [["năm"], ["năm 2025"]]
    view = out["cit_calculation"]
    assert view["conditional_rate"] == "17%" and view["assumption"]["year"] == 2025


async def test_the_assumption_is_dropped_when_it_does_not_give_the_revenue():
    first = CitResult("missing_inputs", missing_fields=["taxable_income", "revenue"])
    calculator = FakeCalculator(results=[first, first])
    out = await calculate(calculator, cit_state(conversation_resolution={"mode": "follow_up",
                                                                         "active_facts": [PER_YEAR]}))
    assert out["cit_calculation"]["assumption"] is None and len(calculator.calls) == 2


async def test_no_second_computation_when_the_revenue_was_read():
    calculator = FakeCalculator()
    await calculate(calculator, cit_state(conversation_resolution={"mode": "follow_up",
                                                                   "active_facts": [REVENUE, INCOME]}))
    assert len(calculator.calls) == 1


async def test_the_response_records_the_conditional_rate_and_assumption():
    out = await respond(calculation_view(CONDITIONAL, 2026, ["C7", "C8"], assumed=PER_YEAR["quote"]))
    record = out["citation_check"]["calculator"]
    assert record["conditional_rate"] == "17%" and record["assumption"]["year"] == 2025


def test_the_block_tells_the_agent_not_to_name_the_internal_calculator():
    # feedback 12/11: the answer said "Máy tính đang giả định…", naming an internal part to the user
    for view in (calculation_view(COMPUTED, 2026, ["C7", "C8", "C9"], assumed=PER_YEAR["quote"]),
                 calculation_view(CONDITIONAL, 2026, ["C7", "C8"])):
        header = calculation_block(view).splitlines()[1]
        assert "không nhắc tới code, máy tính" in header
