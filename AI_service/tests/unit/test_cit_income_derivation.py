"""Taxable income made from its parts for the period asked (spec 2026-11-15 §10, phase 2)."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

from app.modules.calculators.domain.cit import evaluate_cit
from app.modules.calculators.domain.income import read_income_parts
from app.modules.tax_qa.domain.cit_calculation import calculation_block, calculation_known
from app.modules.tax_qa.domain.cit_income import Span, asked_span, derivation, income_fact
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.progress_details import describe
from tests.conftest import FakeLLMGateway
from tests.unit.cit_rule_fixtures import fact, rules
from tests.unit.test_agent_answer import agent_state
from tests.unit.test_cit_chat_calculation import BasisRetrieval, calc_deps
from tests.unit.test_tax_qa_graph import retrieved

Q3 = Span(2026, (7, 9))
PRIOR = fact("revenue", "Doanh thu năm 2025 là 30 tỷ đồng", "năm 2025")
UNRELATED = fact("related_party", "không có quan hệ liên kết", value=False)


def parts_of(*facts, span=Q3):
    return read_income_parts(list(facts), span.year, span.months, 2026)


# --------------------------------------------------------------------------- the period asked and its parts

def test_the_span_comes_from_the_question_else_the_tax_year():
    assert asked_span(["Thuế TNDN quý 3/2025 bao nhiêu?"], 2026) == Span(2025, (7, 9))
    assert asked_span(["Tháng 7, 8, 9 phải nộp bao nhiêu?"], 2026) == Span(2026, (7, 9))
    assert asked_span(["Thuế TNDN năm nay bao nhiêu?"], 2026) == Span(2026)


def test_parts_of_the_span_are_read_and_other_periods_are_not():
    found, unclear = parts_of(
        PRIOR,
        fact("revenue", "doanh thu quý 3 là 8 tỷ", "quý 3"),
        fact("cost", "chi phí được trừ quý 3 là 5 tỷ", "quý 3"),
        fact("cost", "chi phí quý 2 là 9 tỷ", "quý 2"),
        fact("other_income", "không có thu nhập khác"),
    )
    assert unclear == [] and {k: Decimal(v["value"]) for k, v in found.items()} == {
        "revenue": Decimal(8_000_000_000), "cost": Decimal(5_000_000_000), "other_income": Decimal(0)}


def test_an_unreadable_or_conflicting_part_is_asked_again():
    _, unclear = parts_of(fact("cost", "chi phí quý 3 khoảng hơn 5 tỷ", "quý 3"))
    assert unclear == ["cost"]
    _, unclear = parts_of(fact("cost", "chi phí quý 3 là 5 tỷ", "quý 3"),
                          fact("cost", "chi phí quý 3 là 6 tỷ", "quý 3"))
    assert unclear == ["cost"]


def test_the_income_is_revenue_less_costs_plus_other_less_exempt_and_losses():
    found, unclear = parts_of(fact("revenue", "doanh thu quý 3 là 8 tỷ", "quý 3"),
                              fact("cost", "chi phí quý 3 là 5 tỷ", "quý 3"),
                              fact("other_income", "thu nhập khác 200 triệu", "quý 3"),
                              fact("loss_carried", "lỗ năm trước chuyển sang 1 tỷ"))
    view = derivation(found, unclear, Q3, None)
    assert view["income"] == "2200000000" and view["assumed_zero"] == ["exempt_income"] and view["missing"] == []


def _view(income, status="missing_inputs", steps=(), amount=None):
    return {"status": status, "tax_year": 2026, "rate": None, "conditional_rate": None, "amount": amount,
            "steps": list(steps), "rate_source": None, "missing": ["taxable_income"], "expert_reasons": [],
            "warnings": [], "qualifier": "", "assumption": None, "rule_ids": [], "provisional_source": None,
            "income_derivation": income}


def test_without_costs_the_parts_are_asked_once_with_the_invoice_revenue():
    invoices = {"amount": "820000000", "sale_count": 100, "return_count": 0, "first": "01/07/2026",
                "last": "30/09/2026", "partial": False, "used": True, "year": 2026}
    view = derivation({}, [], Q3, invoices)
    assert view["missing"] == ["cost"] and view["revenue"]["source"] == "erp_invoices" and "income" not in view
    block = calculation_block(_view(view))
    assert "tổng chi phí được trừ quý 3/2026" in block and "820.000.000 đồng" in block
    assert "hỏi một lần" in block and "không có" in block


def test_partial_invoices_are_offered_and_the_revenue_is_asked():
    invoices = {"amount": "300000000", "sale_count": 10, "return_count": 0, "first": "01/09/2026",
                "last": "30/09/2026", "partial": True, "used": False, "year": 2026}
    view = derivation({}, [], Q3, invoices)
    assert view["missing"] == ["revenue", "cost"]
    assert "chỉ có từ 01/09/2026 đến 30/09/2026" in calculation_block(_view(view))


# --------------------------------------------------------------------------- the calculator gets the derived income

def test_a_derived_income_is_computed_like_the_users_own():
    found, unclear = parts_of(fact("revenue", "doanh thu quý 3 là 8 tỷ", "quý 3"),
                              fact("cost", "chi phí quý 3 là 5 tỷ", "quý 3"))
    view = derivation(found, unclear, Q3, None)
    result = evaluate_cit([PRIOR, UNRELATED, income_fact(view, 2026)], 2026, rules())
    assert result.status == "computed" and result.rate == Decimal("0.17") and result.amount == Decimal(510_000_000)


def test_costs_above_revenue_are_a_loss_and_no_tax():
    found, unclear = parts_of(fact("revenue", "doanh thu quý 3 là 2 tỷ", "quý 3"),
                              fact("cost", "chi phí quý 3 là 3 tỷ", "quý 3"))
    view = derivation(found, unclear, Q3, None)
    assert view["income"] == "-1000000000"
    result = evaluate_cit([PRIOR, UNRELATED, income_fact(view, 2026)], 2026, rules())
    assert result.status == "computed" and result.amount == 0 and "loss_no_tax" in result.warnings


# --------------------------------------------------------------------------- the node

class SpanRevenue:
    def __init__(self, row=None):
        self.row, self.calls = row, []

    async def annual_revenue(self, year):
        self.calls.append((year, 1, 12))
        return {"amount": Decimal(0), "sale_count": 0, "return_count": 0, "first_at": None, "last_at": None}

    async def revenue_between(self, year, first, last):
        self.calls.append((year, first, last))
        return self.row


def chat_fact(field, quote, period, turn="t1"):
    return {"fact_id": f"{field}-{turn}-{period}", "source_turn_id": turn, "field": field, "period": period,
            "assertion": "reported", "quote": quote, "superseded_by": None, "replaces_fact_ids": []}


def chat_state(*facts, question="Thuế TNDN quý 3/2026 phải tạm nộp bao nhiêu?", roles=("ACCOUNTANT",)):
    return agent_state(tax_type="CIT", question=question, on_date=date(2026, 11, 15), user_roles=list(roles),
                       conversation_resolution={"mode": "follow_up", "active_facts": list(facts)})


ARTICLE_7 = ("Điều 7. Xác định thu nhập tính thuế Thu nhập tính thuế = Thu nhập chịu thuế - Thu nhập được miễn thuế "
             "+ Các khoản lỗ được kết chuyển. Thu nhập chịu thuế = Doanh thu - Các khoản chi được trừ + Các khoản thu "
             "nhập khác")


class Article7Retrieval(BasisRetrieval):
    """Every pinned path is found: the seed rules' passages and Điều 7."""

    async def passages_by_path(self, targets, on_date):
        self.basis_asked = targets
        out = []
        for document, path in sorted(targets):
            content = ARTICLE_7 if path == "Điều 7" else f"{path}. Nội dung của {document}"
            passage = retrieved(f"{document}|{path}", .9, path=path, content=content)
            out.append(replace(passage, document_number=document, parent_chunk_id=None, document_type="luat",
                               context_role="retrieved"))
        return out


class RuleCalculator:
    """The real evaluation over the seed rules (no database)."""

    def __init__(self):
        self.calls = []

    async def compute(self, facts, tax_year, current_year=None):
        self.calls.append(facts)
        return evaluate_cit(facts, tax_year, rules(), current_year)

    def income_parts(self, facts, year, months, current_year):
        return read_income_parts(facts, year, months, current_year)


async def run(state, reader=None, **settings):
    calculator = RuleCalculator()
    deps = calc_deps(FakeLLMGateway({}), Article7Retrieval(), calculator,
                     **{"tax_qa_cit_income_parts_enabled": True, "tax_qa_cit_erp_revenue_enabled": True, **settings})
    deps.revenue_reader = reader
    return await make_nodes(deps, None)["cit_calculate"](state), calculator


QUARTER_FACTS = (chat_fact("revenue", "Doanh thu năm 2025 là 30 tỷ đồng", "năm 2025"),
                 chat_fact("related_party", "không có quan hệ liên kết", ""),
                 chat_fact("cost", "chi phí được trừ quý 3 là 5 tỷ", "quý 3", turn="t2"))


async def test_the_node_estimates_a_quarter_from_invoices_and_the_users_costs():
    reader = SpanRevenue({"amount": Decimal(8_000_000_000), "sale_count": 900, "return_count": 2,
                          "first_at": datetime(2026, 7, 1, 8), "last_at": datetime(2026, 9, 30, 20)})
    out, _ = await run(chat_state(*QUARTER_FACTS), reader)
    view = out["cit_calculation"]
    assert reader.calls == [(2026, 7, 9)]
    assert view["status"] == "computed" and view["amount"] == "510.000.000 đồng" and view["rate"] == "17%"
    assert view["steps"][0]["label"] == "Xác định thu nhập tính thuế quý 3/2026"
    assert view["steps"][0]["result"] == "3.000.000.000 đồng" and view["steps"][0]["source"]
    block = calculation_block(view)
    assert "TẠM TÍNH" in block and "bằng 0 vì người dùng chưa nêu" in block and "theo hóa đơn trên hệ thống" in block
    assert "không tự đặt ra công thức" not in block
    assert "8.000.000.000 đồng" in calculation_known(view)
    assert "Tính thu nhập tính thuế quý 3/2026 từ doanh thu và chi phí" in describe("cit_calculate", {}, out)


async def test_a_user_without_the_right_is_asked_for_the_quarters_revenue():
    reader = SpanRevenue()
    out, _ = await run(chat_state(*QUARTER_FACTS, roles=("SALES_STAFF",)), reader)
    view = out["cit_calculation"]
    assert reader.calls == [] and view["income_derivation"]["missing"] == ["revenue"]
    assert "không có quyền xem doanh thu" in calculation_block(view)


async def test_the_users_own_taxable_income_wins():
    income = chat_fact("taxable_income", "Thu nhập tính thuế năm 2026 là 500 triệu đồng", "năm 2026")
    out, _ = await run(chat_state(*QUARTER_FACTS, income), SpanRevenue())
    assert "income_derivation" not in out["cit_calculation"]


async def test_the_flag_off_keeps_the_old_turn():
    out, _ = await run(chat_state(*QUARTER_FACTS), SpanRevenue(), tax_qa_cit_income_parts_enabled=False)
    assert "income_derivation" not in out["cit_calculation"]


async def test_a_year_from_the_users_figures_only():
    facts = (*QUARTER_FACTS[:2], chat_fact("revenue", "doanh thu năm 2026 là 40 tỷ", "năm 2026", turn="t2"),
             chat_fact("cost", "chi phí được trừ năm 2026 là 36 tỷ", "năm 2026", turn="t2"),
             chat_fact("loss_carried", "không có lỗ được kết chuyển", "", turn="t2"))
    out, _ = await run(chat_state(*facts, question="Vậy thuế TNDN năm 2026 bao nhiêu?"), None)
    view = out["cit_calculation"]
    assert view["amount"] == "680.000.000 đồng"
    assert view["income_derivation"]["assumed_zero"] == ["other_income", "exempt_income"]
    assert "TẠM TÍNH" not in calculation_block(view)


async def test_article_7_is_pinned_even_when_the_rate_passages_used_the_budget():
    reader = SpanRevenue({"amount": Decimal(8_000_000_000), "sale_count": 900, "return_count": 2,
                          "first_at": datetime(2026, 7, 1, 8), "last_at": datetime(2026, 9, 30, 20)})
    out, _ = await run(chat_state(*QUARTER_FACTS), reader, tax_qa_cit_calculator_max_tokens=60)
    step = out["cit_calculation"]["steps"][0]
    pinned = {c["label"]: c for c in out["context_chunks"]}
    assert step["source"] and pinned[step["source"]]["structure_path"] == "Điều 7"


async def test_while_the_figures_are_asked_the_question_cites_article_7():
    empty = {"amount": Decimal(0), "sale_count": 0, "return_count": 0, "first_at": None, "last_at": None}
    out, _ = await run(chat_state(*QUARTER_FACTS[:2]), SpanRevenue(empty))
    income = out["cit_calculation"]["income_derivation"]
    assert income["missing"] == ["revenue", "cost"] and income["source"]
    assert f"[{income['source']}]" in calculation_block(out["cit_calculation"])
