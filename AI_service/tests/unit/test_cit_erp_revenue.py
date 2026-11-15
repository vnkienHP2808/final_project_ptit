"""Prior-year revenue read from the ERP invoices (spec 2026-11-15-cit-revenue-from-invoices, phase 1)."""

from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.auth import Principal
from app.entrypoints.schemas import ChatRequest
from app.modules.calculators.domain.cit import evaluate_cit
from app.modules.tax_qa.api import submit
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.chat import SessionRecord
from app.modules.tax_qa.domain.cit_calculation import (
    calculation_block,
    calculation_known,
    calculation_view,
    erp_revenue,
    erp_revenue_fact,
    may_view_revenue,
    needs_erp_revenue,
)
from app.modules.tax_qa.workflows import graph as graph_module
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import cit_calculation as node_module
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.progress_details import describe
from app.shared.calculation import CitResult
from tests.conftest import FakeLLMGateway
from tests.unit.cit_rule_fixtures import fact, rules
from tests.unit.test_agent_answer import agent_state, turn, verdicts
from tests.unit.test_cit_chat_calculation import COMPUTED, BasisRetrieval, FakeCalculator, calc_deps
from tests.unit.test_product_chat import uow
from tests.unit.test_tax_qa_graph import base_gateway, request, retrieved

INCOME = fact("taxable_income", "Thu nhập tính thuế năm 2026 là 500 triệu đồng", "năm 2026")
UNRELATED = fact("related_party", "không có quan hệ liên kết", value=False)


def erp(amount: str, bound: str = "exact", year: int = 2025):
    return fact("revenue", "", f"năm {year}", fact_id=f"erp:revenue:{year}", amount=amount, bound=bound,
                source="erp_invoices")


# --------------------------------------------------------------------------- calculator reads a given amount

def test_a_given_amount_is_used_without_reading_the_quote():
    result = evaluate_cit([erp("2500000000"), INCOME, UNRELATED], 2026, rules())
    assert result.status == "computed" and result.rate == Decimal("0.15") and result.amount == Decimal(75_000_000)
    assert [i.fact_id for i in result.inputs][0] == "erp:revenue:2025" and "approximate_input" not in result.warnings


def test_a_lower_bound_above_the_top_tier_still_gives_the_standard_rate():
    result = evaluate_cit([erp("60000000000", "lower_inclusive"), INCOME], 2026, rules())
    assert result.status == "computed" and result.rate == Decimal("0.20")


def test_a_lower_bound_inside_the_tiers_leaves_revenue_missing():
    result = evaluate_cit([erp("895030025", "lower_inclusive"), INCOME], 2026, rules())
    assert "revenue" in result.missing_fields and result.rate is None


def test_a_given_amount_of_another_year_is_not_the_prior_year():
    assert "revenue" in evaluate_cit([erp("2500000000", year=2024), INCOME], 2026, rules()).missing_fields


# --------------------------------------------------------------------------- when to read, what the invoices say

def row(amount=2_500_000_000, sales=1200, returns=3, first=(2025, 1, 2), last=(2025, 12, 30)):
    return {"amount": Decimal(amount), "sale_count": sales, "return_count": returns,
            "first_at": datetime(*first, 8, 0) if first else None, "last_at": datetime(*last, 20, 0) if last else None}


def test_only_owner_admin_and_accountant_may_see_revenue():
    assert may_view_revenue(["ACCOUNTANT"]) and may_view_revenue(["ADMIN"])
    assert may_view_revenue(("SALES_STAFF", "OWNER"))
    assert not may_view_revenue(["SALES_STAFF"]) and not may_view_revenue([]) and not may_view_revenue(None)


@pytest.mark.parametrize("given, needed", [
    ([], True),
    ([fact("revenue", "doanh thu năm 2025 là 2,5 tỷ", "năm 2025")], False),
    ([fact("revenue", "doanh thu khoảng 5 tỷ", None)], False),  # assumed_revenue's case: the user's figure wins
    ([fact("revenue", "doanh thu năm 2024 là 2 tỷ", "năm 2024")], True),  # another year is not the prior year's
    ([fact("revenue", "doanh thu năm 2025 là 2,5 tỷ", "năm 2025", superseded=True)], True),
])
def test_the_invoices_are_read_only_when_the_user_gave_no_prior_year_revenue(given, needed):
    assert needs_erp_revenue([*given, INCOME], 2026, 2026) is needed


def test_invoices_covering_january_to_december_are_the_whole_year():
    summary = erp_revenue(row(), 2025)
    assert summary == {"year": 2025, "amount": "2500000000", "sale_count": 1200, "return_count": 3,
                       "first": "02/01/2025", "last": "30/12/2025", "partial": False}
    assert erp_revenue_fact(summary) == {
        "fact_id": "erp:revenue:2025", "field": "revenue", "period": "năm 2025", "assertion": "reported", "quote": "",
        "superseded": False, "amount": "2500000000", "bound": "exact", "source": "erp_invoices"}


def test_invoices_from_august_only_are_a_lower_bound():
    summary = erp_revenue(row(895_030_025, first=(2025, 8, 1), last=(2025, 11, 14)), 2025)
    assert summary["partial"] and erp_revenue_fact(summary)["bound"] == "lower_inclusive"


def test_no_invoice_gives_nothing():
    assert erp_revenue(row(0, sales=0, returns=0, first=None, last=None), 2025) is None


# --------------------------------------------------------------------------- what the agent is told

RATE_ONLY = CitResult("missing_inputs", Decimal("0.15"), None, [], ["taxable_income"], [], "reported", [], [], [], [])


def view_with(erp, result=RATE_ONLY):
    return calculation_view(result, 2026, [], erp=erp)


def test_used_invoices_are_named_with_their_source_and_an_invitation_to_correct():
    view = view_with({**erp_revenue(row(), 2025), "used": True})
    block = calculation_block(view)
    assert "hóa đơn trên hệ thống" in block and "2.500.000.000 đồng" in block and "1.200 hóa đơn bán" in block
    assert "chưa gồm VAT" in block and "mời người dùng" in block
    assert view["qualifier"] == "theo doanh thu hóa đơn trên hệ thống"
    known = calculation_known(view)
    assert "2.500.000.000 đồng" in known and "1.200" in known and "02/01/2025" in known


def test_partial_invoices_are_offered_for_reference_when_the_rate_is_still_unknown():
    unknown = CitResult("missing_inputs", None, None, [], ["revenue"], [], "reported", [], [], [], [])
    summary = erp_revenue(row(895_030_025, first=(2025, 8, 1), last=(2025, 11, 14)), 2025)
    block = calculation_block(view_with({**summary, "used": False}, unknown))
    assert "chỉ có từ 01/08/2025 đến 14/11/2025" in block and "895.030.025 đồng" in block
    assert "không dùng để chọn thuế suất" in block


def test_a_user_without_the_right_is_told_so_and_no_revenue_is_shown():
    unknown = CitResult("missing_inputs", None, None, [], ["revenue"], [], "reported", [], [], [], [])
    view = view_with({"denied": True}, unknown)
    block = calculation_block(view)
    assert "không có quyền xem doanh thu" in block and "đồng" not in block
    assert calculation_known(view) == ""


# --------------------------------------------------------------------------- the node

class FakeRevenue:
    def __init__(self, result=None, fail=None):
        self.result, self.fail, self.years = result if result is not None else row(), fail, []

    async def annual_revenue(self, year):
        self.years.append(year)
        if self.fail:
            raise self.fail
        return self.result


NO_REVENUE = CitResult("missing_inputs", None, None, [], ["revenue"], [], "reported", [], [], [], [])
CHAT_INCOME = {"fact_id": "taxable_income-t2", "source_turn_id": "t2", "field": "taxable_income", "period": "năm 2026",
               "assertion": "reported", "quote": "Thu nhập tính thuế năm 2026 là 500 triệu đồng",
               "superseded_by": None, "replaces_fact_ids": []}


def chat_state(*facts, roles=("ACCOUNTANT",)):
    return agent_state(tax_type="CIT", user_roles=list(roles),
                       conversation_resolution={"mode": "follow_up", "active_facts": list(facts or [CHAT_INCOME])})


async def run_node(calculator, reader, state=None, **settings):
    deps = calc_deps(FakeLLMGateway({}), BasisRetrieval(), calculator,
                     **{"tax_qa_cit_erp_revenue_enabled": True, **settings})
    deps.revenue_reader = reader
    return await make_nodes(deps, None)["cit_calculate"](state or chat_state())


async def test_the_node_reads_the_prior_years_invoices_when_the_user_gave_no_revenue():
    calculator, reader = FakeCalculator(results=[NO_REVENUE, COMPUTED]), FakeRevenue()
    out = await run_node(calculator, reader)
    assert reader.years == [2025]
    added = calculator.calls[1][0][-1]
    assert added["fact_id"] == "erp:revenue:2025" and added["amount"] == "2500000000" and added["bound"] == "exact"
    view = out["cit_calculation"]
    assert view["status"] == "computed" and view["erp_revenue"]["used"] is True
    assert "theo doanh thu hóa đơn trên hệ thống" in view["qualifier"]
    assert describe("cit_calculate", {}, out)[-1] == "Lấy doanh thu 2025 từ 1.200 hóa đơn trên hệ thống"


async def test_partial_invoices_that_set_no_rate_are_kept_for_reference_only():
    reader = FakeRevenue(row(895_030_025, first=(2025, 8, 1), last=(2025, 11, 14)))
    out = await run_node(FakeCalculator(results=[NO_REVENUE, NO_REVENUE]), reader)
    erp = out["cit_calculation"]["erp_revenue"]
    assert erp["used"] is False and erp["partial"] is True
    assert describe("cit_calculate", {}, out)[-1] == "Hóa đơn năm 2025 chưa đủ cả năm, sẽ hỏi lại doanh thu"


async def test_a_user_without_the_right_never_has_the_invoices_read():
    calculator, reader = FakeCalculator(results=[NO_REVENUE]), FakeRevenue()
    out = await run_node(calculator, reader, chat_state(roles=("SALES_STAFF",)))
    assert reader.years == [] and len(calculator.calls) == 1
    assert out["cit_calculation"]["erp_revenue"] == {"denied": True}
    assert "2.500.000.000" not in str(out)


async def test_the_users_own_revenue_wins_and_the_invoices_are_not_read():
    revenue = {**CHAT_INCOME, "fact_id": "revenue-t1", "field": "revenue", "period": "năm 2025",
               "quote": "doanh thu năm 2025 thực ra 3,2 tỷ"}
    reader = FakeRevenue()
    out = await run_node(FakeCalculator(results=[NO_REVENUE]), reader, chat_state(revenue, CHAT_INCOME))
    assert reader.years == [] and "erp_revenue" not in out["cit_calculation"]


@pytest.mark.parametrize("reader", [FakeRevenue(fail=OSError("down")), FakeRevenue(fail=TimeoutError()),
                                    FakeRevenue(row(0, sales=0, returns=0, first=None, last=None)), None])
async def test_a_failed_or_empty_read_leaves_the_turn_as_before(reader):
    calculator = FakeCalculator(results=[NO_REVENUE])
    out = await run_node(calculator, reader)
    assert len(calculator.calls) == 1 and "erp_revenue" not in out["cit_calculation"]


async def test_the_flag_off_reads_nothing():
    calculator, reader = FakeCalculator(results=[NO_REVENUE]), FakeRevenue()
    out = await run_node(calculator, reader, tax_qa_cit_erp_revenue_enabled=False)
    assert reader.years == [] and "erp_revenue" not in out["cit_calculation"]


# --------------------------------------------------------------------------- the asker's roles reach the graph

async def test_the_jwt_roles_reach_the_workflow():
    workflow = AsyncMock(return_value={"answer": "ok", "needs_expert": False, "confidence": 0.5,
                                      "intent": "tax_question", "trace_id": "t", "_conversation_state": {}})
    database = uow()
    database.chat.get_or_create_session.return_value = SessionRecord("s", None, "Title", "active", {})
    service = ChatService(lambda: database, workflow, 4)
    principal = Principal("ai-service", ("ACCOUNTANT", "OWNER"))  # a service token: no idempotency store needed
    await submit(ChatRequest(session_id="s", question="Thuế TNDN năm nay?"), None, principal,
                 SimpleNamespace(), service, None)
    assert workflow.call_args.args[0]["user_roles"] == ["ACCOUNTANT", "OWNER"]


@pytest.mark.parametrize("roles, told", [(["ACCOUNTANT"], "hóa đơn trên hệ thống: 2.500.000.000 đồng"),
                                         ([], "không có quyền xem doanh thu")])
async def test_the_graph_reads_the_invoices_for_the_askers_roles_only(monkeypatch, roles, told):
    income = fact("taxable_income", "Thu nhập tính thuế năm 2026 là 500 triệu đồng", "năm 2026")
    monkeypatch.setattr(graph_module, "cit_applies", lambda state: True)
    monkeypatch.setattr(node_module, "cit_applies", lambda state: True)
    monkeypatch.setattr(node_module, "cit_facts", lambda state: [income])
    gateway = base_gateway(answer=turn(statements=[]), verify=verdicts(True))
    reader = FakeRevenue()
    retrieval = BasisRetrieval([retrieved("chunk-a", .8)])  # a passage found, so the agent answers
    deps = calc_deps(gateway, retrieval, FakeCalculator(results=[NO_REVENUE, COMPUTED]),
                     tax_qa_cit_erp_revenue_enabled=True)
    deps.revenue_reader = reader
    await run_tax_qa({**request("Thuế TNDN năm 2026 của công ty bao nhiêu?"), "user_roles": roles}, deps)
    assert reader.years == ([2025] if roles else [])
    agent_user = next(c["user"] for c in gateway.calls if c["schema"] == "AgentTurn")
    assert told in agent_user
