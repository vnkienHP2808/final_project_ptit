"""A CIT amount asked for a named period with no figure yet (feedback 15/11: "thuế TNDN năm nay bao nhiêu" computed
nothing): with phase 2 the calculator runs and asks for the figures, showing the period's invoices to the roles
allowed."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from app.modules.tax_qa.domain.cit_calculation import amount_asked, calculation_block, cit_tax_year, tax_year_asked
from app.modules.tax_qa.domain.cit_income import DENIED_ANSWER
from app.modules.tax_qa.workflows import graph as graph_module
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import cit_calculation as node_module
from tests.unit.test_agent_answer import turn, verdicts
from tests.unit.test_cit_chat_calculation import calc_deps
from tests.unit.test_cit_income_derivation import Article7Retrieval, RuleCalculator, chat_fact, chat_state, run
from tests.unit.test_tax_qa_graph import base_gateway, request, retrieved

ON = date(2026, 11, 15)


def asked(question, tax_type="CIT", units=()):
    return amount_asked({"question": question, "tax_type": tax_type, "on_date": ON, "request_units": list(units)})


@pytest.mark.parametrize("question", [
    "Thuế TNDN năm nay bao nhiêu?",
    "thuế thu nhập doanh nghiệp năm 2026 công ty phải nộp bao nhiêu",
    "Năm nay doanh nghiệp phải đóng bao nhiêu tiền thuế TNDN?",
    "Tính giúp thuế TNDN năm ngoái",
    "TNDN quý 4 nộp bao nhiêu",
])
def test_an_amount_asked_for_a_period_runs_the_calculator(question):
    assert asked(question)


@pytest.mark.parametrize("question", [
    "Thuế suất TNDN năm 2026 là bao nhiêu?",  # a rate, not an amount
    "Thuế TNDN năm 2026 là bao nhiêu %?",
    "Thuế TNDN phải nộp bao nhiêu?",  # no period named
    "Thuế TNDN năm nay có gì mới?",  # no amount asked
])
def test_a_rate_or_a_question_without_a_period_does_not(question):
    assert not asked(question)


def test_only_a_cit_turn():
    assert not asked("Thuế GTGT năm nay phải nộp bao nhiêu?", tax_type="VAT")
    assert asked("Năm nay phải nộp bao nhiêu?", tax_type=None,
                 units=[{"tax_type": "CIT", "query": "thuế TNDN năm nay phải nộp bao nhiêu"}])


def test_the_year_after_the_tax_name_is_the_tax_year():
    assert tax_year_asked(["Thuế TNDN năm 2025 phải nộp bao nhiêu?"], 2026) == 2025
    assert tax_year_asked(["thuế thu nhập doanh nghiệp phải nộp năm ngoái"], 2026) == 2025
    assert tax_year_asked(["Thuế TNDN năm nay bao nhiêu"], 2026) == 2026
    # a revenue year is not the tax year; two different years name none
    assert tax_year_asked(["Doanh thu năm 2025 là 30 tỷ, thuế TNDN bao nhiêu?"], 2026) is None
    assert tax_year_asked(["thuế TNDN năm 2025 và thuế TNDN năm 2026"], 2026) is None
    # the user's taxable income year still wins
    income = [{"field": "taxable_income", "superseded": False, "period": "năm 2027"}]
    assert cit_tax_year(income, ON, 2025) == 2027 and cit_tax_year([], ON, 2025) == 2025


class YearRevenue:
    """Invoices of 2026 from September only; none in 2025."""

    def __init__(self):
        self.calls = []

    async def annual_revenue(self, year):
        self.calls.append(year)
        if year != 2026:
            return {"amount": Decimal(0), "sale_count": 0, "return_count": 0, "first_at": None, "last_at": None}
        return {"amount": Decimal(11_786_890_935), "sale_count": 1200, "return_count": 5,
                "first_at": datetime(2026, 9, 1, 8), "last_at": datetime(2026, 11, 2, 20)}

    async def revenue_between(self, year, first, last):
        raise AssertionError("an annual question reads the annual revenue")


async def test_an_accountant_asking_this_years_tax_gets_the_invoices_and_is_asked_the_figures():
    reader = YearRevenue()
    out, _ = await run(chat_state(question="Thuế TNDN năm nay bao nhiêu?"), reader)
    view = out["cit_calculation"]
    assert reader.calls == [2025, 2026] and view["tax_year"] == 2026
    income = view["income_derivation"]
    assert income["span"] == "năm 2026" and income["missing"] == ["revenue", "cost"]
    block = calculation_block(view)
    assert "11.786.890.935 đồng" in block and "chỉ có từ 01/09/2026 đến 02/11/2026" in block
    # asked once: the rate's inputs the user never mentioned come with the income's parts (live 15/11)
    assert "hỏi thêm để chọn thuế suất: tổng doanh thu năm 2025" in block
    assert "statement hỏi lại số liệu" in block


async def test_a_rate_input_the_user_gave_is_not_asked_again():
    facts = (chat_fact("revenue", "doanh thu năm ngoái chừng hơn 30 tỷ", "năm ngoái"),
             chat_fact("related_party", "không có quan hệ liên kết", ""))
    out, _ = await run(chat_state(*facts, question="Thuế TNDN năm nay bao nhiêu?"), YearRevenue())
    assert out["cit_calculation"]["income_derivation"]["also_asked"] == []


async def test_a_user_without_the_right_is_only_asked():
    reader = YearRevenue()
    out, _ = await run(chat_state(question="Thuế TNDN năm nay bao nhiêu?", roles=("HR_STAFF",)), reader)
    assert reader.calls == []
    assert "không có quyền xem doanh thu" in calculation_block(out["cit_calculation"])


async def test_the_year_named_after_the_tax_is_computed():
    facts = (chat_fact("revenue", "Doanh thu năm 2024 là 30 tỷ đồng", "năm 2024"),
             chat_fact("related_party", "không có quan hệ liên kết", ""),
             chat_fact("revenue", "doanh thu năm 2025 là 12 tỷ", "năm 2025", turn="t2"),
             chat_fact("cost", "chi phí được trừ năm 2025 là 10 tỷ", "năm 2025", turn="t2"))
    out, _ = await run(chat_state(*facts, question="Thuế TNDN năm 2025 phải nộp bao nhiêu?"), None)
    view = out["cit_calculation"]
    assert view["tax_year"] == 2025 and view["income_derivation"]["span"] == "năm 2025"
    assert view["amount"] == "340.000.000 đồng" and view["rate"] == "17%"


async def test_with_the_flag_off_the_turn_is_unchanged():
    out, _ = await run(chat_state(question="Thuế TNDN năm nay bao nhiêu?"), YearRevenue(),
                       tax_qa_cit_income_parts_enabled=False)
    assert out == {}


# --------------------------------------------------------------------------- no right to the revenue, no figure yet

async def test_a_user_without_the_right_and_no_figure_gets_the_denial_and_the_list_from_code():
    out, _ = await run(chat_state(question="Thuế TNDN năm nay bao nhiêu?", roles=("HR_STAFF",)), YearRevenue())
    reply = out["response"]
    assert reply["status"] == "needs_clarification" and reply["citations"] == []
    assert reply["answer"].startswith(DENIED_ANSWER)
    assert "Nếu anh/chị muốn tính thuế TNDN năm 2026 theo cách thông thường" in reply["answer"]
    assert "- doanh thu năm 2026 (chưa gồm VAT);" in reply["answer"]
    assert "- tổng doanh thu năm 2025 (năm trước liền kề, dùng để chọn thuế suất)." in reply["answer"]
    assert reply["clarification"] in reply["answer"] and reply["clarification_field"] == "details"


async def test_a_quarter_is_a_provisional_estimate():
    out, _ = await run(chat_state(question="Thuế TNDN quý 3 phải tạm nộp bao nhiêu?", roles=()), YearRevenue())
    assert "muốn tạm tính thuế TNDN quý 3/2026" in out["response"]["answer"]


async def test_with_a_figure_or_the_right_the_agent_answers():
    cost = chat_fact("cost", "chi phí được trừ năm 2026 là 9 tỷ", "năm 2026")
    out, _ = await run(chat_state(cost, question="Thuế TNDN năm nay bao nhiêu?", roles=("HR_STAFF",)), YearRevenue())
    assert "response" not in out
    out, _ = await run(chat_state(question="Thuế TNDN năm nay bao nhiêu?"), YearRevenue())
    assert "response" not in out
    # the invoices not read at all (flag off): nothing to deny
    out, _ = await run(chat_state(question="Thuế TNDN năm nay bao nhiêu?", roles=()), YearRevenue(),
                       tax_qa_cit_erp_revenue_enabled=False)
    assert "response" not in out


async def test_the_graph_ends_with_that_reply_without_a_model_answer(monkeypatch):
    monkeypatch.setattr(graph_module, "amount_asked", lambda state: True)
    monkeypatch.setattr(node_module, "amount_asked", lambda state: True)
    monkeypatch.setattr(node_module, "cit_facts", lambda state: [])
    gateway = base_gateway(answer=turn(statements=[]), verify=verdicts(True))
    deps = calc_deps(gateway, Article7Retrieval([retrieved("chunk-a", .8)]), RuleCalculator(),
                     tax_qa_cit_erp_revenue_enabled=True, tax_qa_cit_income_parts_enabled=True)
    deps.revenue_reader = YearRevenue()
    result = await run_tax_qa({**request("Thuế TNDN năm nay bao nhiêu?"), "user_roles": ["HR_STAFF"]}, deps)
    assert result["status"] == "needs_clarification" and result["answer"].startswith(DENIED_ANSWER)
    assert not any(c["schema"] == "AgentTurn" for c in gateway.calls)
