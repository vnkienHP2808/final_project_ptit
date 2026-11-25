"""propose_* in the v5 agent loop (spec 2026-11-21-agent-confirmed-actions §3.1–3.3): offered only to who may confirm,
checked against the ERP, stored, shown as cards built by code."""

from datetime import UTC, datetime, timedelta

from app.entrypoints.schemas import ChatResponse
from app.modules.tax_qa.workflows.agent_answer import quoted_chunks
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.nodes.agent import (
    ACTION_CARD_LINE,
    ACTION_ERP_FAILED,
    ACTION_LIMIT,
    PROFILE_CARD_LINE,
)
from tests.conftest import FakeLLMGateway
from tests.unit.test_agent_answer import (
    ANSWER,
    ANSWER5,
    V5,
    ToolGateway,
    agent_deps,
    agent_state,
    call,
    chunk,
    tool_messages,
    verdicts,
)
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, request, retrieved

TOOLS = {**V5, "tax_qa_agent_tools": ["search_law", "propose_product_tax", "propose_tax_profile"]}
PRODUCT = {"id": 12, "name": "Trà xanh 500ml", "tax_category_id": 3, "rate": "8.00", "treatment": "TAXABLE",
           "tax_code": "VAT8"}
CATEGORIES = [{"id": 3, "code": "VAT8", "rate": "8.00", "tax_type": "VAT", "treatment": "TAXABLE"},
              {"id": 4, "code": "VAT10", "rate": "10.00", "tax_type": "VAT", "treatment": "TAXABLE"},
              {"id": 5, "code": "VAT5", "rate": "5.00", "tax_type": "VAT", "treatment": "TAXABLE"}]


class FakeReader:
    def __init__(self, fail=False, categories_fail=False):
        self.fail, self.categories_fail = fail, categories_fail

    async def products(self, scope):
        if self.fail:
            from app.shared.errors import ServiceUnavailable
            raise ServiceUnavailable("erp down")
        return [PRODUCT] if 12 in scope.get("product_ids", []) else []

    async def tax_categories(self):
        if self.categories_fail:
            from app.shared.errors import ServiceUnavailable
            raise ServiceUnavailable("erp down")
        return CATEGORIES

    async def tax_profile(self):
        return {"id": 1, "business_type": "COMPANY", "vat_method": "DIRECT", "main_industry": None}


class FakeActions:
    def __init__(self):
        self.drafts = []

    async def propose(self, draft):
        self.drafts.append(draft)
        now = datetime.now(UTC)
        return {**draft, "id": f"00000000-0000-0000-0000-00000000000{len(self.drafts)}", "status": "proposed",
                "expires_at": now + timedelta(minutes=30), "undo_until": None, "result_detail": None}


def state(roles=("ACCOUNTANT",), products=True, **extra):
    base = {"user_roles": list(roles), "user_id": 7, "session_id": "s1",
            "current_turn_id": "11111111-1111-1111-1111-111111111111",
            "selected_products": [{"id": 12, "name": "Trà xanh 500ml"}] if products else []}
    return agent_state(**{**base, **extra})


async def research(gateway, st, reader=None, actions=None, **settings):
    deps = agent_deps(gateway, **{**TOOLS, **settings})
    deps.action_reader, deps.agent_actions = reader or FakeReader(), actions
    return await make_nodes(deps, None)["agent_research"](st)


PROPOSE = call("propose_product_tax", product_id=12, treatment="TAXABLE", rate=10, evidence=["C1"])


async def test_an_accountant_gets_both_tools_and_a_proposal_is_stored_with_its_turn():
    actions = FakeActions()
    gateway = ToolGateway([[PROPOSE], ANSWER5])
    out = await research(gateway, state(), actions=actions)
    assert gateway.turns[0]["tools"] == ["search_law", "propose_product_tax"]  # the profile is ADMIN/OWNER only
    [draft] = actions.drafts
    assert (draft["session_id"], draft["user_id"], draft["label"]) == ("s1", 7, "A1")
    assert draft["turn_id"] == "11111111-1111-1111-1111-111111111111"
    assert draft["after"]["tax_category_id"] == 4
    assert tool_messages(gateway.turns[1])[0]["content"].startswith("Đã tạo đề xuất A1")
    assert [a["label"] for a in out["agent_actions"]] == ["A1"]


async def test_who_may_not_confirm_never_sees_the_tools():
    gateway = ToolGateway([ANSWER5])
    await research(gateway, state(roles=("WAREHOUSE_STAFF",)), actions=FakeActions())
    assert gateway.turns[0]["tools"] == ["search_law"]


async def test_the_product_tool_needs_a_product_in_the_turn_and_the_owner_gets_the_profile_tool():
    gateway = ToolGateway([ANSWER5])
    await research(gateway, state(roles=("OWNER",), products=False), actions=FakeActions())
    assert gateway.turns[0]["tools"] == ["search_law", "propose_tax_profile"]


async def test_without_a_store_or_a_user_no_action_tool_is_offered():
    gateway = ToolGateway([ANSWER5])
    await research(gateway, state(), actions=None)
    assert gateway.turns[0]["tools"] == ["search_law"]
    gateway = ToolGateway([ANSWER5])
    await research(gateway, state(user_id=None), actions=FakeActions())
    assert gateway.turns[0]["tools"] == ["search_law"]


async def test_a_refused_draft_is_told_back_and_nothing_is_stored():
    actions = FakeActions()
    bad = call("propose_product_tax", product_id=99, treatment="TAXABLE", rate=10, evidence=["C1"])
    gateway = ToolGateway([[bad], ANSWER5])
    out = await research(gateway, state(), actions=actions)
    assert "không có trong DỮ LIỆU ERP" in tool_messages(gateway.turns[1])[0]["content"]
    assert actions.drafts == [] and out.get("agent_actions", []) == []


async def test_an_erp_failure_is_told_back():
    gateway = ToolGateway([[PROPOSE], ANSWER5])
    await research(gateway, state(), reader=FakeReader(fail=True), actions=FakeActions())
    assert "chưa đọc được dữ liệu ERP" in tool_messages(gateway.turns[1])[0]["content"]


async def test_an_erp_failure_reading_the_tax_categories_is_told_back_and_stores_nothing():
    actions = FakeActions()
    gateway = ToolGateway([[PROPOSE], ANSWER5])
    out = await research(gateway, state(), reader=FakeReader(categories_fail=True), actions=actions)
    assert tool_messages(gateway.turns[1])[0]["content"] == ACTION_ERP_FAILED
    assert actions.drafts == [] and out["agent_actions"] == []


async def test_the_same_proposal_twice_in_a_turn_is_stored_once_and_the_turn_limit_holds():
    actions = FakeActions()
    gateway = ToolGateway([[PROPOSE], [call("propose_product_tax", "c2", product_id=12, treatment="TAXABLE",
                                            rate=10, evidence=["C1"])], ANSWER5])
    await research(gateway, state(), actions=actions)
    assert len(actions.drafts) == 1
    assert tool_messages(gateway.turns[2])[-1]["content"].startswith("Đã tạo đề xuất A1")


async def test_the_turn_limit_counts_stored_proposals():
    actions = FakeActions()
    profile = call("propose_tax_profile", "c2", business_type=None, vat_method="DEDUCTION", main_industry=None,
                   evidence=["C1"])
    gateway = ToolGateway([[PROPOSE, profile], ANSWER5])
    await research(gateway, state(roles=("OWNER",)), actions=actions, agent_action_max_per_turn=1)
    assert len(actions.drafts) == 1
    assert tool_messages(gateway.turns[1])[1]["content"] == ACTION_LIMIT


async def test_a_failing_store_is_told_back_and_leaves_no_row():
    class Broken(FakeActions):
        async def propose(self, draft):
            raise RuntimeError("db down")

    gateway = ToolGateway([[PROPOSE], ANSWER5])
    out = await research(gateway, state(), actions=Broken())
    assert tool_messages(gateway.turns[1])[0]["content"].startswith("Không tạo được đề xuất")
    assert out["agent_actions"] == []


async def test_a_later_proposal_for_the_same_target_replaces_the_earlier_card():
    actions = FakeActions()
    again = call("propose_product_tax", "c2", product_id=12, treatment="TAXABLE", rate=5, evidence=["C1"])
    gateway = ToolGateway([[PROPOSE], [again], ANSWER5])
    out = await research(gateway, state(), actions=actions)
    assert len(actions.drafts) == 2
    assert [a["label"] for a in out["agent_actions"]] == ["A2"]


async def test_run_tax_qa_carries_the_user_id_so_the_tools_are_offered():
    base = base_gateway().responses
    gateway = ToolGateway([ANSWER5], verify=verdicts(True), intent=base["intent"], rewrite=base["rewrite"],
                          clarify=base["clarify"])
    deps = agent_deps(gateway, FakeRetrieval([retrieved("chunk-a", .8)]), **TOOLS)
    deps.action_reader, deps.agent_actions = FakeReader(), FakeActions()
    await run_tax_qa({**request(), "user_roles": ["ACCOUNTANT"], "user_id": 7,
                      "selected_products": [{"id": 12, "name": "Trà xanh 500ml"}]}, deps)
    assert gateway.turns[0]["tools"] == ["search_law", "propose_product_tax"]


ROW = {"id": "00000000-0000-0000-0000-000000000001", "label": "A1", "kind": "set_product_tax_category",
       "target": {"product_id": 12, "product_name": "Trà xanh 500ml"},
       "before": {"tax_category_id": 3, "label": "GTGT 8% (VAT8)"},
       "after": {"tax_category_id": 4, "label": "GTGT 10% (VAT10)"}, "evidence": [], "status": "proposed",
       "expires_at": datetime.now(UTC) + timedelta(minutes=30), "undo_until": None, "result_detail": None}


IDS = {"session_id": "s1", "message_id": "m1"}  # the service adds these two


async def respond_state(**extra):
    # the state agent_check hands to agent_respond (the web-search respond test uses the same chunks and turn)
    base = agent_state(agent_chunks=quoted_chunks([chunk()]), agent_turn=ANSWER, agent_turns=[ANSWER],
                       agent_searches=[], agent_web=[], **extra)
    deps = agent_deps(FakeLLMGateway({"verify": {"verdicts": [{"statement": 1, "supported": True, "problem": ""}]}}),
                      **TOOLS)
    return {**base, **await make_nodes(deps, None)["agent_check"](base)}


async def test_an_answered_turn_shows_the_cards_and_the_response_schema_takes_them():
    respond = make_nodes(agent_deps(ToolGateway([]), **TOOLS), None)["agent_respond"]
    out = (await respond(await respond_state(agent_actions=[ROW])))["response"]
    [card] = out["actions"]
    assert card["title"] == "Đổi loại thuế sản phẩm Trà xanh 500ml" and card["status"] == "proposed"
    shown = ChatResponse.model_validate({**out, **IDS, "confidence": 0.8, "intent": "tax_question", "trace_id": "t"})
    assert shown.actions[0].label == "A1"
    plain = (await respond(await respond_state()))["response"]
    assert "actions" not in plain
    unshown = ChatResponse.model_validate({**plain, **IDS, "confidence": 0.8, "intent": "x", "trace_id": "t"})
    assert unshown.actions is None


async def test_an_answered_turn_with_a_card_ends_with_a_code_built_line_naming_it():
    # AGENT_ACTIONS_20261122 act_04: the model wrote "cannot confirm a proposal was made" into missing while the card
    # was there; prompt v7 leaves the proposal to code, which says it once.
    respond = make_nodes(agent_deps(ToolGateway([]), **TOOLS), None)["agent_respond"]
    out = (await respond(await respond_state(agent_actions=[ROW])))["response"]
    assert out["answer"].endswith(ACTION_CARD_LINE.format(labels="A1", titles="Đổi loại thuế sản phẩm Trà xanh 500ml"))
    plain = (await respond(await respond_state()))["response"]
    assert ACTION_CARD_LINE.split("{")[0] not in plain["answer"]


PROFILE_ROW = {**ROW, "kind": "update_company_tax_profile", "target": {"company_id": 1},
               "before": {"vat_method": "DIRECT"}, "after": {"vat_method": "DEDUCTION"}}


async def insufficient_state(**extra):
    """A turn whose statements cite nothing: agent_check keeps none, so the response is insufficient_evidence."""
    base = await respond_state(**extra)
    empty = {**ANSWER, "statements": [], "missing": []}
    return {**base, "agent_turn": empty, "agent_turns": [empty], "agent_kept": [], "agent_dropped": []}


async def test_an_insufficient_evidence_turn_still_shows_the_profile_card_with_a_code_built_line():
    respond = make_nodes(agent_deps(ToolGateway([]), **TOOLS), None)["agent_respond"]
    out = (await respond(await insufficient_state(agent_actions=[PROFILE_ROW])))["response"]
    assert out["status"] == "insufficient_evidence"
    assert [a["label"] for a in out["actions"]] == ["A1"]
    assert out["answer"].endswith(PROFILE_CARD_LINE.format(labels="A1"))


async def test_an_insufficient_evidence_turn_keeps_a_product_card_back():
    respond = make_nodes(agent_deps(ToolGateway([]), **TOOLS), None)["agent_respond"]
    out = (await respond(await insufficient_state(agent_actions=[ROW])))["response"]
    assert out["status"] == "insufficient_evidence" and "actions" not in out
    assert PROFILE_CARD_LINE.split("{")[0] not in out["answer"]
    mixed = (await respond(await insufficient_state(agent_actions=[ROW, {**PROFILE_ROW, "label": "A2"}])))["response"]
    assert [a["label"] for a in mixed["actions"]] == ["A2"] and mixed["answer"].endswith(
        PROFILE_CARD_LINE.format(labels="A2"))


async def test_an_error_turn_never_shows_cards(monkeypatch):
    from app.modules.tax_qa.workflows.nodes import agent as agent_module
    original = agent_module.build_response_fields
    monkeypatch.setattr(agent_module, "build_response_fields", lambda *a, **k: {**original(*a, **k), "status": "error"})
    respond = make_nodes(agent_deps(ToolGateway([]), **TOOLS), None)["agent_respond"]
    out = (await respond(await insufficient_state(agent_actions=[PROFILE_ROW])))["response"]
    assert out["status"] == "error" and "actions" not in out and PROFILE_CARD_LINE.split("{")[0] not in out["answer"]


# ---- plan 2026-11-22 1(b): the model answered "10% is wrong, 8%" but never proposed (AGENT_ACTIONS_20261122 0/12,
# v6 prompt alone 1/6). With the check on, code asks once, after the answer, whether a change is needed.
CHECK = {"tax_qa_agent_action_check": True}
NEEDED = {"product_tax": {"product_id": 12, "treatment": "TAXABLE", "rate": 10, "evidence": ["C1"]},
          "tax_profile": None}
NOT_NEEDED = {"product_tax": None, "tax_profile": None}


async def test_the_action_check_proposes_what_the_answer_concluded_but_the_model_did_not_call():
    actions = FakeActions()
    gateway = ToolGateway([ANSWER5], answer=[NEEDED])
    out = await research(gateway, state(), actions=actions, **CHECK)
    [draft] = actions.drafts
    assert draft["after"]["tax_category_id"] == 4 and [a["label"] for a in out["agent_actions"]] == ["A1"]
    [check] = [c for c in gateway.calls if c["schema"] == "ActionCheck"]
    assert "Trà xanh 500ml" in check["user"] and "propose_product_tax" not in check["user"]


async def test_the_action_check_may_find_nothing_to_change():
    actions = FakeActions()
    gateway = ToolGateway([ANSWER5], answer=[NOT_NEEDED])
    out = await research(gateway, state(), actions=actions, **CHECK)
    assert actions.drafts == [] and out["agent_actions"] == []


async def test_the_action_check_never_runs_when_off_already_proposed_or_nothing_is_offered():
    for gateway, st, settings in [
        (ToolGateway([ANSWER5]), state(), {}),                                      # flag off
        (ToolGateway([[PROPOSE], ANSWER5]), state(), CHECK),                        # the model proposed
        (ToolGateway([ANSWER5]), state(roles=("WAREHOUSE_STAFF",)), CHECK),         # no action tool offered
    ]:
        await research(gateway, st, actions=FakeActions(), **settings)
        assert not [c for c in gateway.calls if c["schema"] == "ActionCheck"]


async def test_the_action_check_ignores_a_kind_the_user_may_not_confirm():
    actions = FakeActions()
    both = {**NEEDED, "tax_profile": {"business_type": "COMPANY", "vat_method": "DEDUCTION", "main_industry": None,
                                      "evidence": []}}
    gateway = ToolGateway([ANSWER5], answer=[both])
    await research(gateway, state(), actions=actions, **CHECK)  # an accountant: product tax only
    assert [d["kind"] for d in actions.drafts] == ["set_product_tax_category"]


async def test_a_failed_action_check_keeps_the_answer():
    from app.shared.errors import LLMUnavailableError
    gateway = ToolGateway([ANSWER5], answer=[LLMUnavailableError("down")])

    def boom(_user):
        raise LLMUnavailableError("down")
    gateway.responses["answer"] = boom
    out = await research(gateway, state(), actions=FakeActions(), **CHECK)
    assert out["agent_actions"] == [] and out["agent_turn"]["statements"]


async def test_the_action_check_prompt_version_is_a_setting():
    for version in ("v1", "v2"):
        gateway = ToolGateway([ANSWER5], answer=[NOT_NEEDED])
        await research(gateway, state(), actions=FakeActions(), **CHECK,
                       tax_qa_agent_action_check_prompt_version=version)
        [check] = [c for c in gateway.calls if c["schema"] == "ActionCheck"]
        assert ("trường hợp thông thường" in check["system"]) == (version == "v2")
