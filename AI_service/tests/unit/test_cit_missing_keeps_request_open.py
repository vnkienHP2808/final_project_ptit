"""live 15/11 (CIT_ERP_REVENUE_20261115 p3_k_t2): "Thuế TNDN năm nay bao nhiêu?" got an answer asking for the year's
figures, but that turn was saved answered with no pending field, so its request was closed. The user's reply with
the figures was then refused by the rewrite validator whenever the model picked the original question as the work
("only a related request that has not been answered yet may be continued") and the turn failed."""

from app.modules.tax_qa.domain.task_context import open_requests, task_for_turn
from app.modules.tax_qa.workflows.nodes import make_nodes
from tests.unit.test_agent_actions_loop import TOOLS, ToolGateway, respond_state
from tests.unit.test_agent_answer import agent_deps

# a company whose profile is filled: period_clarification then lists nothing for a yearly CIT question
COMPANY = {"business_type": "Công ty TNHH", "industry": "Bán lẻ"}


def calculation(status: str) -> dict:
    return {"status": status, "tax_year": 2026, "rate": None, "conditional_rate": None, "amount": None, "steps": [],
            "rate_source": None, "missing": ["taxable_income", "revenue"] if status == "missing_inputs" else [],
            "expert_reasons": [], "warnings": [], "qualifier": "", "assumption": None, "rule_ids": [],
            "provisional_source": None}


async def respond(status: str) -> dict:
    node = make_nodes(agent_deps(ToolGateway([]), **TOOLS), None)["agent_respond"]
    state = await respond_state(cit_calculation=calculation(status), company_context=COMPANY)
    return (await node(state))["response"]


async def test_an_answer_while_the_calculator_lacks_figures_keeps_its_request_open():
    out = await respond("missing_inputs")
    assert out["status"] == "answered" and out["clarification_field"] == "details"
    task = task_for_turn("t1", [], {"mode": "new_topic"}, out)
    assert [r["turn_id"] for r in open_requests([{"turn_id": "t1", "status": "answered", "task": task}])] == ["t1"]


async def test_a_computed_tax_still_closes_its_request():
    out = await respond("not_applicable")
    assert not out.get("clarification_field")
    task = task_for_turn("t1", [], {"mode": "new_topic"}, out)
    assert open_requests([{"turn_id": "t1", "status": "answered", "task": task}]) == []
