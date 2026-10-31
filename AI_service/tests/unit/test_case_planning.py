"""Case planning (spec 2026-10-30-case-planning): list the cases the sources treat differently, then answer each."""

import asyncio
import json
import time
from dataclasses import replace as dc_replace

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.infrastructure.llm.gateway import build_routes
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.citations import source_quote_blocks_v2
from app.modules.tax_qa.domain.retrieval import RetrievedChunk
from app.modules.tax_qa.domain.unit_retrieval import context_branches
from app.modules.tax_qa.workflows.case_plan import (
    CASE_PLAN_ANSWER_RULES,
    CASE_PLAN_CHECK_RULE,
    PLAN_GAP_CAVEAT,
    bound_case_plan,
    describe_violations,
    enforce_plan,
    format_case_plan,
    plan_dict,
    quote_contexts,
    settle_plan,
    short_case,
    without_search,
)
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.per_part import plan_violations
from app.shared.errors import IncompleteLegalContext, RetrievalError
from app.shared.tracing import TraceContext
from tests.unit.test_tax_qa_graph import base_gateway, deps, retrieved


def test_flag_defaults_off_and_has_its_own_model_route():
    settings = Settings(_env_file=None)
    assert settings.tax_qa_case_planning_enabled is False
    assert settings.tax_qa_case_planning_retrieval_cutoff_s == 20.0
    assert settings.tax_qa_case_planning_extra_context_tokens == 2000
    assert build_routes(settings)["case_plan"].primary == settings.model_rewrite


def test_graph_has_the_two_nodes_and_they_do_nothing_when_off():
    nodes = make_nodes(deps(base_gateway(), None), None)
    assert {"plan_cases", "retrieve_branches"} <= set(nodes)


async def test_nodes_are_inert_when_the_flag_is_off():
    nodes = make_nodes(deps(base_gateway(), None), None)
    state = {"question": "q", "request_units": [{"unit_id": "U1", "request_quote": "q"}],
             "context_chunks": [{"label": "C1", "content": "x"}]}
    assert await nodes["plan_cases"](state) == {"case_plan": None}
    assert await nodes["retrieve_branches"](state) == {}


def test_a_parent_carries_the_branch_of_its_retrieved_child():
    def chunk(cid, parent=None, branches=()):
        return RetrievedChunk(chunk_id=cid, document_id="d", document_number="n", document_title="t",
                              structure_path="p", content="c", token_count=1, parent_chunk_id=parent,
                              branch_ids=list(branches))
    seeds = [chunk("child", parent="parent", branches=["B3"]), chunk("other")]
    assert context_branches(chunk("parent"), seeds) == ["B3"]
    assert context_branches(chunk("other"), seeds) == []


RULE_A = ("a) Trường hợp sai tên, địa chỉ người mua nhưng không sai mã số thuế, số tiền thì người bán thông báo "
          "cho người mua và không phải lập lại hóa đơn.")
RULE_B = "b) Trường hợp sai mã số thuế thì người bán lập hóa đơn điều chỉnh hoặc hóa đơn thay thế."
CONTENT = RULE_A + "\n" + RULE_B
CONTEXT = [{"label": "C1", "chunk_id": "k1", "document_number": "91/2026/TT-BTC", "structure_path": "Điều 10",
            "document_title": "Thông tư", "content": CONTENT, "context_role": "retrieved", "unit_ids": ["U1"],
            "branch_ids": []}]
UNITS = [{"unit_id": "U1", "request_quote": "hóa đơn sai mã số thuế hoặc tên", "tax_type": "INVOICE"}]


def q(text):
    """1-based [Q#] of the quote block that holds this rule."""
    return 1 + next(i for i, block in enumerate(source_quote_blocks_v2(CONTENT)) if text[:25] in block)


def plan_wire(*branches, related=()):
    return {"units": [{"unit_id": "U1", "branches": list(branches), "related": list(related)}]}


def check(tax_type, applies=True, case=None, source=None, search=None):
    return {"tax_type": tax_type, "applies": applies, "case": case, "source": source, "search": search}


def branch(bid, case, source=None, search=None, relation="asked"):
    return {"id": bid, "case": case, "relation": relation, "source": source, "search": search}


STATE = {"question": "Hóa đơn sai mã số thuế hoặc tên thì xử lý sao?", "request_units": UNITS}


def test_plan_keeps_the_verbatim_rule_and_its_chunk():
    contexts = quote_contexts(CONTEXT, "v19")
    wire = plan_wire(branch("B1", "Sai mã số thuế", {"label": "C1", "quote_index": q(RULE_B)}),
                     branch("B2", "Chỉ sai tên người mua", {"label": "C1", "quote_index": q(RULE_A)}),
                     branch("B3", "Khấu trừ thuế GTGT đầu vào", search={"query": "điều kiện khấu trừ hóa đơn sai",
                                                                         "tax_type": "VAT"}, relation="related"))
    plan = plan_dict(bound_case_plan(STATE, contexts).model_validate(wire), contexts)
    first = plan["units"][0]["branches"][0]
    assert first["source"]["chunk_id"] == "k1" and "mã số thuế" in first["source"]["quote"]
    assert plan["units"][0]["branches"][2]["search"] == {"query": "điều kiện khấu trừ hóa đơn sai", "tax_type": "VAT"}


@pytest.mark.parametrize(("wire", "message"), [
    (plan_wire(branch("B1", "Trường hợp X", {"label": "C9", "quote_index": 1})), "real \\[Q#\\]"),
    (plan_wire(branch("B1", "Trường hợp X", {"label": "C1", "quote_index": 99})), "real \\[Q#\\]"),
    (plan_wire(branch("B1", "Trường hợp X")), "exactly one of source or search"),
    (plan_wire(branch("B1", "Trường hợp X", {"label": "C1", "quote_index": 1},
                      {"query": "tìm thêm nguồn", "tax_type": None})), "exactly one of source or search"),
    (plan_wire(branch("B1", "Sai tên", {"label": "C1", "quote_index": 1}),
               branch("B2", "sai  TÊN", {"label": "C1", "quote_index": 2})), "case names must differ"),
    (plan_wire(branch("B1", "Trường hợp X", search={"query": "tìm thêm nguồn", "tax_type": "LUXURY"})), "tax_type"),
    ({"units": [{"unit_id": "U9", "branches": [], "related": []}]}, "unit_id must be one of"),
    ({"units": [{"unit_id": "U1", "branches": []}]}, "related"),
    (plan_wire(related=[check("CIT", search={"query": "chi phí được trừ", "tax_type": "CIT"})]), "needs a case"),
    (plan_wire(related=[check("CIT", case="Chi phí được trừ")]), "needs a search"),
    (plan_wire(related=[check("CIT", case="Chi phí", source={"label": "C1", "quote_index": 99},
                              search={"query": "chi phí được trừ", "tax_type": "CIT"})]), "real \[Q#\]"),
])
def test_plan_contract_rejects_bad_plans(wire, message):
    with pytest.raises(ValidationError, match=message):
        bound_case_plan(STATE, quote_contexts(CONTEXT, "v19")).model_validate(wire)


def test_a_long_case_name_keeps_the_plan_and_is_cut_when_stored():
    # Step 1 (30/10): Vietnamese names over 80 characters made the whole plan fail for 022 and 027.
    long_name = "Hóa đơn sai các nội dung khác như đơn giá, số lượng, thành tiền, thuế suất, tiền thuế hoặc hàng hóa"
    contexts = quote_contexts(CONTEXT, "v19")
    wire = plan_wire(branch("B1", long_name + " " + long_name, {"label": "C1", "quote_index": q(RULE_B)}))
    stored = plan_dict(bound_case_plan(STATE, contexts).model_validate(wire), contexts)["units"][0]["branches"][0]
    assert len(stored["case"]) <= 120 and stored["case"].endswith("…")
    assert (long_name + " " + long_name).startswith(stored["case"][:-1])


def test_short_case_names_are_kept_whole():
    assert short_case("  Chỉ sai   tên người mua ") == "Chỉ sai tên người mua"
    assert short_case("x" * 200) == "x" * 119 + "…"


def test_a_case_name_beyond_the_hard_cap_is_still_rejected():
    with pytest.raises(ValidationError, match="case"):
        bound_case_plan(STATE, quote_contexts(CONTEXT, "v19")).model_validate(
            plan_wire(branch("B1", "x" * 301, {"label": "C1", "quote_index": 1})))


def test_related_consequences_get_their_own_ids_and_cap():
    # Step 1 rerun (30/10): asked cases filled the 4 places of a unit and no related consequence was ever proposed.
    contexts = quote_contexts(CONTEXT, "v19")
    asked = [branch(f"B{n}", f"Trường hợp {n}", {"label": "C1", "quote_index": 1}) for n in range(1, 5)]
    related = [check("VAT", applies=False),
               check("CIT", case="Chi phí được trừ", search={"query": "chi phí tổn thất được trừ", "tax_type": "CIT"}),
               check("INVOICE", case="Lập hóa đơn", search={"query": "lập hóa đơn khi tiêu hủy", "tax_type": None}),
               check("PIT", case="Thu nhập cá nhân", search={"query": "thu nhập cá nhân nhận quà", "tax_type": "PIT"})]
    plan = plan_dict(bound_case_plan(STATE, contexts).model_validate(plan_wire(*asked, related=related)), contexts)
    branches = plan["units"][0]["branches"]
    assert [b["id"] for b in branches] == ["B1", "B2", "B3", "B4", "B5", "B6"]
    assert [b["relation"] for b in branches[4:]] == ["related", "related"]
    assert branches[4]["search"] == {"query": "chi phí tổn thất được trừ", "tax_type": "CIT"}
    assert branches[5]["case"] == "Lập hóa đơn"


def test_too_many_asked_cases_are_cut_not_rejected():
    contexts = quote_contexts(CONTEXT, "v19")
    asked = [branch(f"B{n}", f"Trường hợp {n}", {"label": "C1", "quote_index": 1}) for n in range(1, 6)]
    plan = plan_dict(bound_case_plan(STATE, contexts).model_validate(plan_wire(*asked)), contexts)
    assert [b["id"] for b in plan["units"][0]["branches"]] == ["B1", "B2", "B3", "B4"]


def test_the_plan_cap_counts_asked_cases_across_units():
    state = {**STATE, "request_units": [*UNITS, {"unit_id": "U2", "request_quote": "q2", "tax_type": "VAT"}]}
    contexts = quote_contexts(CONTEXT, "v19")
    cit = check("CIT", case="Chi phí", search={"query": "chi phí được trừ", "tax_type": "CIT"})
    wire = {"units": [{"unit_id": u, "branches": [branch(f"B{k + n}", f"Trường hợp {n}",
                                                         {"label": "C1", "quote_index": 1}) for n in range(1, 5)],
                       "related": [cit]}
                      for k, u in ((0, "U1"), (4, "U2"))]}
    plan = plan_dict(bound_case_plan(state, contexts).model_validate(wire), contexts)
    ids = [[b["id"] for b in u["branches"]] for u in plan["units"]]
    assert ids == [["B1", "B2", "B3", "B4", "B9"], ["B5", "B6", "B10"]]


def test_a_related_consequence_on_an_asked_rule_is_skipped():
    contexts = quote_contexts(CONTEXT, "v19")
    wire = plan_wire(branch("B1", "Sai mã số thuế", {"label": "C1", "quote_index": q(RULE_B)}),
                     related=[check("VAT", case="Khấu trừ", source={"label": "C1", "quote_index": q(RULE_B)},
                                    search={"query": "khấu trừ thuế GTGT", "tax_type": "VAT"})])
    plan = plan_dict(bound_case_plan(STATE, contexts).model_validate(wire), contexts)
    assert [b["id"] for b in plan["units"][0]["branches"]] == ["B1"]


def test_a_related_consequence_with_a_source_is_still_searched():
    # Step 1 run 3 (30/10), 008: a CIT sentence present by chance stood in for the main CIT provision.
    contexts = quote_contexts(CONTEXT, "v19")
    wire = plan_wire(related=[check("CIT", case="Chi phí được trừ", source={"label": "C1", "quote_index": q(RULE_A)},
                                    search={"query": "hồ sơ tổn thất được trừ", "tax_type": "CIT"})])
    b = plan_dict(bound_case_plan(STATE, contexts).model_validate(wire), contexts)["units"][0]["branches"][0]
    assert b["source"]["chunk_id"] == "k1" and b["search"] is None
    assert b["probe"] == {"query": "hồ sơ tổn thất được trừ", "tax_type": "CIT"}


def test_a_plan_without_branches_is_no_plan():
    contexts = quote_contexts(CONTEXT, "v19")
    assert plan_dict(bound_case_plan(STATE, contexts).model_validate(plan_wire()), contexts) is None


def planning_deps(response):
    d = deps(base_gateway(case_plan=response), None)
    d.settings = d.settings.model_copy(update={"tax_qa_case_planning_enabled": True})
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    return d


def planning_state():
    return {**STATE, "context_chunks": CONTEXT, "source_type": "legal", "intent": "tax_question",
            "company_context": {}}


async def test_plan_cases_stores_the_checked_plan_and_sends_numbered_quotes():
    d = planning_deps(plan_wire(branch("B1", "Sai mã số thuế", {"label": "C1", "quote_index": q(RULE_B)})))
    out = await make_nodes(d, None)["plan_cases"](planning_state())
    assert out["case_plan"]["units"][0]["branches"][0]["id"] == "B1"
    call = d.gateway.calls[-1]
    assert call["task"] == "case_plan" and "[Q1]" in call["user"] and "U1" in call["user"]


async def test_plan_cases_falls_back_to_no_plan_on_a_bad_plan():
    d = planning_deps(plan_wire(branch("B1", "Trường hợp X", {"label": "C9", "quote_index": 1})))
    assert await make_nodes(d, None)["plan_cases"](planning_state()) == {"case_plan": None}


PLAN = {"version": 1, "units": [{"unit_id": "U1", "branches": [
    {"id": "B1", "case": "Sai mã số thuế", "relation": "asked", "search": None,
     "source": {"chunk_id": "k1", "label": "C1", "quote_index": 2, "quote": RULE_B}},
    {"id": "B3", "case": "Khấu trừ thuế GTGT đầu vào", "relation": "related", "source": None,
     "search": {"query": "điều kiện khấu trừ hóa đơn sai", "tax_type": "VAT"}}]}]}


def test_settle_plan_follows_the_chunk_not_the_old_label():
    contexts = [{"label": "C1", "chunk_id": "new", "branch_ids": ["B3"]},
                {"label": "C2", "chunk_id": "k1", "branch_ids": []}]
    settled = settle_plan(PLAN, contexts)
    b1, b3 = settled["units"][0]["branches"]
    assert b1["source"]["label"] == "C2" and b3["found_labels"] == ["C1"]


def test_a_probed_case_keeps_its_rule_and_lists_what_the_search_found():
    probed = {"version": 1, "units": [{"unit_id": "U1", "branches": [
        {**PLAN["units"][0]["branches"][0], "relation": "related", "probe": {"query": "q", "tax_type": "CIT"}}]}]}
    contexts = [{"label": "C1", "chunk_id": "new", "branch_ids": ["B1"]},
                {"label": "C2", "chunk_id": "k1", "branch_ids": []}]
    settled = settle_plan(probed, contexts)
    b1 = settled["units"][0]["branches"][0]
    assert b1["source"]["label"] == "C2" and b1["found_labels"] == ["C1"]
    assert "→ nguồn [C2][Q" in format_case_plan(settled) and "; nguồn bổ sung [C1]" in format_case_plan(settled)
    assert without_search(probed) == probed  # a failed search never drops a case that has its rule


def test_settle_plan_drops_a_branch_whose_source_vanished_or_found_nothing():
    assert settle_plan(PLAN, [{"label": "C1", "chunk_id": "other", "branch_ids": []}]) is None
    assert [b["id"] for b in without_search(PLAN)["units"][0]["branches"]] == ["B1"]


class BranchRetrieval:
    """Fake retrieval: a VAT search finds two passages; expand_context passes candidates through."""

    def __init__(self, fail=None):
        self.fail, self.tax_types = fail, []

    async def hybrid_search(self, query, keywords, **kwargs):
        self.tax_types.append(kwargs.get("tax_types"))
        if self.fail == "search":
            raise RetrievalError("down")
        # A repair searches the unit again and finds its original rule as well; the branch passages come back too.
        again = [retrieved("k1", .9, content=CONTENT)] if "additional_queries" in kwargs else []
        return [*again, retrieved("vat1", .9, content="Thuế GTGT đầu vào được khấu trừ khi có hóa đơn hợp pháp."),
                retrieved("vat2", .9, content="Hóa đơn ghi sai được xử lý trước khi kê khai khấu trừ."),
                retrieved("vat3", .9, content="Đoạn thứ ba không được lấy vì quá giới hạn.")]

    async def rerank(self, query, candidates, top_k=None):
        return candidates[:top_k]

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        if self.fail == "expand" and any(c.branch_ids for c in chunks):
            raise IncompleteLegalContext("too long")
        return chunks


def branch_state(**extra):
    old = dc_replace(retrieved("k1", .9, content=CONTENT), unit_ids=["U1"])
    return {"question": STATE["question"],
            "request_units": [{**UNITS[0], "query": "q", "fallback_query": "q", "keywords": []}],
            "candidates": [old], "context_chunks": [{**CONTEXT[0]}], "case_plan": PLAN, "source_type": "legal",
            "on_date": None, "company_context": {}, **extra}


def branch_deps(retrieval):
    d = deps(base_gateway(), retrieval)
    d.settings = d.settings.model_copy(update={"tax_qa_case_planning_enabled": True, "enable_jev": False,
                                                "relevance_threshold": 0.0})
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    return d


async def test_branch_search_uses_the_branch_tax_type_and_adds_at_most_two_passages():
    retrieval = BranchRetrieval()
    out = await make_nodes(branch_deps(retrieval), None)["retrieve_branches"](branch_state())
    assert retrieval.tax_types == [["VAT"]]
    assert [c.chunk_id for c in out["candidates"]] == ["k1", "vat1", "vat2"]
    assert out["candidates"][1].branch_ids == ["B3"] and out["candidates"][1].unit_ids == ["U1"]
    b3 = out["case_plan"]["units"][0]["branches"][1]
    assert b3["found_labels"] and "response" not in out


async def test_a_related_case_with_a_source_is_searched_by_its_probe():
    probed = {"version": 1, "units": [{"unit_id": "U1", "branches": [
        {**PLAN["units"][0]["branches"][0], "relation": "related", "probe": {"query": "q", "tax_type": "CIT"}}]}]}
    retrieval = BranchRetrieval()
    out = await make_nodes(branch_deps(retrieval), None)["retrieve_branches"](branch_state(case_plan=probed))
    assert retrieval.tax_types == [["CIT"]]
    assert out["candidates"][1].branch_ids == ["B1"]
    assert out["case_plan"]["units"][0]["branches"][0]["source"]["chunk_id"] == "k1"


class ReshapingExpansion(BranchRetrieval):
    """Expanding old and new seeds together would shrink the old passage; each new seed alone expands to itself."""

    def __init__(self):
        super().__init__()
        self.calls = []

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        self.calls.append(([c.chunk_id for c in chunks], max_tokens))
        if len(chunks) > 1:
            return [c for c in chunks if c.chunk_id != "k1"]
        return chunks


async def test_old_passages_stay_as_they_are_and_new_ones_are_appended():
    # Step 1 run 4 (30/10): one joint expansion cut an old article to a clause, and every search was dropped.
    retrieval = ReshapingExpansion()
    state = branch_state(context_chunks=[{**CONTEXT[0], "token_count": 5900}],
                         source_integrity_warnings=[{"chunk_id": "old"}])
    out = await make_nodes(branch_deps(retrieval), None)["retrieve_branches"](state)
    assert out["context_chunks"][0] == state["context_chunks"][0]
    assert [c["label"] for c in out["context_chunks"]] == ["C1", "C2", "C3"]
    assert [c["chunk_id"] for c in out["context_chunks"][1:]] == ["vat1", "vat2"]
    assert out["context_chunks"][1]["branch_ids"] == ["B3"] and out["context_chunks"][1]["unit_ids"] == ["U1"]
    assert [ids for ids, _ in retrieval.calls] == [["vat1"], ["vat2"]]
    assert retrieval.calls[0][1] == 8000 - 5900 and retrieval.calls[1][1] == 8000 - 5900 - 40
    assert out["source_integrity_warnings"] == [{"chunk_id": "old"}]
    assert out["case_plan"]["units"][0]["branches"][1]["found_labels"] == ["C2", "C3"]


async def test_a_new_passage_beyond_the_left_budget_is_not_added():
    retrieval = ReshapingExpansion()
    # max_context_tokens 6000 plus the 2000 reserved for branch passages: 50 tokens left, one 40-token passage fits.
    state = branch_state(context_chunks=[{**CONTEXT[0], "token_count": 7950}])
    out = await make_nodes(branch_deps(retrieval), None)["retrieve_branches"](state)
    assert [c["chunk_id"] for c in out["context_chunks"]] == ["k1", "vat1"]


async def test_nothing_fits_keeps_the_old_context_and_drops_the_search():
    state = branch_state(context_chunks=[{**CONTEXT[0], "token_count": 7990}])
    out = await make_nodes(branch_deps(ReshapingExpansion()), None)["retrieve_branches"](state)
    assert "context_chunks" not in out and "candidates" not in out
    assert [b["id"] for b in out["case_plan"]["units"][0]["branches"]] == ["B1"]


@pytest.mark.parametrize("fail", ["search", "expand"])
async def test_branch_search_failure_keeps_the_old_context(fail):
    out = await make_nodes(branch_deps(BranchRetrieval(fail)), None)["retrieve_branches"](branch_state())
    assert "response" not in out and "context_chunks" not in out
    assert [b["id"] for b in out["case_plan"]["units"][0]["branches"]] == ["B1"]


async def test_branch_search_is_skipped_late_in_the_turn():
    import time
    retrieval = BranchRetrieval()
    state = branch_state(graph_started_at=time.perf_counter() - 60)
    out = await make_nodes(branch_deps(retrieval), None)["retrieve_branches"](state)
    assert retrieval.tax_types == [] and [b["id"] for b in out["case_plan"]["units"][0]["branches"]] == ["B1"]


async def test_a_repair_keeps_branch_passages_and_relabels_the_plan():
    retrieval = BranchRetrieval()
    nodes = make_nodes(branch_deps(retrieval), None)
    state = branch_state()
    state.update(await nodes["retrieve_branches"](state))
    state.update(retrieval_repair_units=["U1"], retrieval_repair_claims=[])
    out = await nodes["repair_retrieval"](state)
    assert any(c.branch_ids == ["B3"] for c in out["candidates"])
    assert out["case_plan"]["units"][0]["branches"][0]["source"]["label"] in {c["label"] for c in out["context_chunks"]}


SETTLED = settle_plan(PLAN, [{"label": "C1", "chunk_id": "k1", "branch_ids": []},
                             {"label": "C2", "chunk_id": "vat1", "branch_ids": ["B3"]}])


def test_plan_block_names_each_case_with_its_source():
    text = format_case_plan(SETTLED)
    assert "không phải nguồn luật" in text
    assert "U1 B1 «Sai mã số thuế» (hỏi) → nguồn [C1][Q2]" in text
    assert "U1 B3 «Khấu trừ thuế GTGT đầu vào» (liên quan) → nguồn bổ sung [C2]" in text


async def answer_call(state):
    from tests.unit.test_per_part_decision import cit_raw
    d = deps(base_gateway(answer=cit_raw()), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    from app.modules.tax_qa.workflows.nodes.generation import make_nodes as generation_nodes
    await generation_nodes(d, None)["generate_with_citation"](state)
    return next(c for c in d.gateway.calls if c["task"] == "answer")


async def test_v19_generation_prompt_gets_the_plan_block_only_with_a_plan():
    from tests.unit.test_per_part_decision import cit_state
    call = await answer_call({**cit_state(), "case_plan": SETTLED})
    assert "CASE_PLAN" in call["user"] and CASE_PLAN_ANSWER_RULES.strip()[:40] in call["system"]
    assert "CASE_PLAN" not in (await answer_call(cit_state()))["user"]


async def test_v18_checker_prompt_gets_the_plan_block():
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
    from tests.unit.test_per_part_decision import RESOLVED_U1, checker_raw, two_unit_state
    raw = checker_raw([RESOLVED_U1, {**RESOLVED_U1, "unit_id": "U2"}], claims=2, caveats=1)
    d = deps(base_gateway(verify=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    await verification_nodes(d, None)["verify_support"]({**two_unit_state(), "case_plan": SETTLED})
    call = next(c for c in d.gateway.calls if c["task"] == "verify")
    assert CASE_PLAN_CHECK_RULE[:40] in call["system"] and "CASE_PLAN" in call["user"]


TWO = {"version": 1, "units": [{"unit_id": "U1", "branches": [
    {"id": "B1", "case": "Sai mã số thuế", "relation": "asked", "search": None,
     "source": {"chunk_id": "k1", "label": "C1", "quote_index": 2, "quote": RULE_B}},
    {"id": "B2", "case": "Chỉ sai tên người mua", "relation": "asked", "search": None,
     "source": {"chunk_id": "k1", "label": "C1", "quote_index": 1, "quote": RULE_A}}]}]}


def answer_of(claims, cited, items, caveats=()):
    """Rendered v19 answer: claim i cites the quotes in cited[i]; items maps claims to statements."""
    citations, refs = [], []
    for quotes in cited:
        row = []
        for quote in quotes:
            if {"label": "C1", "quote": quote} not in citations:
                citations.append({"label": "C1", "quote": quote})
            row.append(citations.index({"label": "C1", "quote": quote}) + 1)
        refs.append(row)
    return {"answer": "\n\n".join(c + " [C1]" for c in claims), "citations": citations, "caveats": list(caveats),
            "confidence": .8, "insufficient_context": False, "needs_clarification": False,
            "evidence_bindings": {"claims": refs, "caveats": [], "claim_units": ["U1"] * len(claims),
                                  "claim_applications": [None] * len(claims), "claim_items": items,
                                  "caveat_units": []}}


RESOLVED = [{"unit_id": "U1", "status": "resolved", "rule_evidence": [], "conditions": [], "reason": "x x"}]


def test_a_branch_nobody_cites_is_missing():
    answer = answer_of(["Sai mã số thuế thì lập hóa đơn điều chỉnh."], [[RULE_B]], [1])
    assert [(v["kind"], v["branch_id"]) for v in plan_violations(answer, RESOLVED, TWO)] == [("missing_branch", "B2")]


def test_one_statement_citing_two_branch_rules_merges_them():
    answer = answer_of(["Sai mã số thuế hoặc tên thì lập hóa đơn điều chỉnh."], [[RULE_B, RULE_A]], [1])
    (v,) = plan_violations(answer, RESOLVED, TWO)
    assert v["kind"] == "merged_branches" and v["branch_ids"] == ["B1", "B2"] and v["claims"] == [1]


def test_two_statements_one_per_branch_pass():
    answer = answer_of(["Nếu sai mã số thuế thì lập hóa đơn điều chỉnh.", "Nếu chỉ sai tên thì không lập lại."],
                       [[RULE_B], [RULE_A]], [1, 2])
    assert plan_violations(answer, RESOLVED, TWO) == []


def test_the_unknown_condition_the_question_asks_about_is_not_missing():
    asks = [{**RESOLVED[0], "status": "missing_facts", "conditions": [
        {"field": "transaction_type", "state": "unknown", "label": "C1", "quote": RULE_A, "facts": [],
         "reason": "Chưa biết."}]}]
    answer = answer_of(["Nếu sai mã số thuế thì lập hóa đơn điều chỉnh."], [[RULE_B]], [1])
    assert plan_violations(answer, asks, TWO) == []


def test_two_branches_on_one_rule_are_not_merged():
    first, second = TWO["units"][0]["branches"]
    same = {"version": 1, "units": [{"unit_id": "U1", "branches": [first, {**second, "source": first["source"]}]}]}
    answer = answer_of(["Sai mã số thuế hoặc ... thì điều chỉnh."], [[RULE_B]], [1])
    assert plan_violations(answer, RESOLVED, same) == []


def test_after_the_retry_a_merged_statement_goes_and_a_missing_rule_is_quoted():
    answer = answer_of(["Sai mã số thuế hoặc tên thì điều chỉnh.", "Thời hạn xử lý theo quy định."],
                       [[RULE_B, RULE_A], [RULE_B]], [1, 2])
    fixed = enforce_plan(answer, plan_violations(answer, RESOLVED, TWO), RESOLVED, TWO)
    assert "Sai mã số thuế hoặc tên" not in fixed["answer"] and "Thời hạn" in fixed["answer"]
    # RULE_A was cited only by the dropped statement, so it is missing from what remains and is quoted.
    assert fixed["caveats"][-1] == PLAN_GAP_CAVEAT.format(label="C1", quote=RULE_A)
    assert {"label": "C1", "quote": RULE_A} in fixed["citations"]
    one = answer_of(["Sai mã số thuế thì điều chỉnh."], [[RULE_B]], [1])
    fixed = enforce_plan(one, plan_violations(one, RESOLVED, TWO), RESOLVED, TWO)
    assert fixed["caveats"][-1] == PLAN_GAP_CAVEAT.format(label="C1", quote=RULE_A)
    assert {"label": "C1", "quote": RULE_A} in fixed["citations"]
    assert len(fixed["evidence_bindings"]["caveats"]) == len(fixed["caveats"])


def test_two_missing_branches_on_one_rule_give_one_caveat():
    first, second = TWO["units"][0]["branches"]
    same = {"version": 1, "units": [{"unit_id": "U1", "branches": [first, {**second, "source": first["source"]}]}]}
    answer = answer_of(["Thời hạn xử lý theo quy định."], [[RULE_A]], [1])
    violations = plan_violations(answer, RESOLVED, same)
    assert [v["branch_id"] for v in violations] == ["B1", "B2"]
    fixed = enforce_plan(answer, violations, RESOLVED, same)
    assert fixed["caveats"] == [PLAN_GAP_CAVEAT.format(label="C1", quote=RULE_B)]
    assert fixed["citations"].count({"label": "C1", "quote": RULE_B}) == 1
    assert len(fixed["evidence_bindings"]["caveats"]) == 1


def test_claim_items_shorter_than_claim_units_fail_closed():
    answer = answer_of(["Sai mã số thuế thì điều chỉnh.", "Thời hạn xử lý theo quy định."], [[RULE_B], [RULE_B]], [1])
    assert plan_violations(answer, RESOLVED, TWO) == []


def test_dropping_merged_statements_never_empties_the_answer():
    answer = answer_of(["Sai mã số thuế hoặc tên thì điều chỉnh."], [[RULE_B, RULE_A]], [1])
    assert enforce_plan(answer, plan_violations(answer, RESOLVED, TWO), RESOLVED, TWO)["answer"].strip()


def test_violation_message_names_the_case_and_its_rule():
    answer = answer_of(["Sai mã số thuế thì điều chỉnh."], [[RULE_B]], [1])
    message = describe_violations(plan_violations(answer, RESOLVED, TWO), TWO)
    assert "B2" in message and "Chỉ sai tên người mua" in message and "[C1][Q1]" in message


async def test_validate_answer_retries_once_then_enforces_the_plan():
    d = planning_deps({})
    nodes = make_nodes(d, None)
    answer = answer_of(["Sai mã số thuế thì điều chỉnh."], [[RULE_B]], [1])
    answer["case_assessments"] = RESOLVED
    state = {"question": "q", "intent": "tax_question", "context_chunks": quote_contexts(CONTEXT, "v19"),
             "case_plan": TWO, "answer": answer, "retry_count": 0, "request_units": UNITS}
    first = await nodes["validate_answer"](state)
    assert "B2" in first["validation_error"]
    second = await nodes["validate_answer"]({**state, "retry_count": 1})
    assert second["validation_error"] is None
    assert second["answer"]["caveats"][-1] == PLAN_GAP_CAVEAT.format(label="C1", quote=RULE_A)


async def test_validate_answer_ignores_the_plan_for_a_pure_question_or_no_basis():
    nodes = make_nodes(planning_deps({}), None)
    base = {"question": "q", "intent": "tax_question", "context_chunks": quote_contexts(CONTEXT, "v19"),
            "case_plan": TWO, "retry_count": 0, "request_units": UNITS}
    empty = {"claims": [], "caveats": [], "claim_units": [], "claim_applications": [], "claim_items": [],
             "caveat_units": []}
    for answer in ({"answer": "", "needs_clarification": True, "missing_field": "transaction_type",
                    "evidence_bindings": empty, "case_assessments": RESOLVED},
                   {"answer": "", "insufficient_context": True, "evidence_bindings": empty,
                    "case_assessments": RESOLVED}):
        out = await nodes["validate_answer"]({**base, "answer": answer})
        assert "B2" not in (out.get("validation_error") or "")


def test_to_state_emits_branch_ids_only_when_planned():
    # The JEV judge gets to_state() every turn: with the flag off its payload must not change.
    def chunk(branches):
        return RetrievedChunk(chunk_id="k", document_id="d", document_number="n", document_title="t",
                              structure_path="p", content="c", token_count=1, branch_ids=branches)
    assert "branch_ids" not in chunk([]).to_state()
    assert chunk(["B3"]).to_state()["branch_ids"] == ["B3"]


async def test_the_code_written_caveat_survives_when_the_checker_marks_its_rule_unknown():
    from app.modules.tax_qa.workflows.per_part import violating_claims
    from tests.unit.test_per_part_decision import (
        ASKS_U1,
        FORMULA,
        RATE15,
        check,
        checker_raw,
        cit_state,
        run_verification,
    )
    caveat = PLAN_GAP_CAVEAT.format(label="C1", quote=FORMULA)  # ASKS_U1's unknown condition is [C1][Q2] = FORMULA
    state = {**cit_state(), "answer": {
        "answer": "Thuế suất là 15%. [C1]", "citations": [{"label": "C1", "quote": RATE15},
                                                          {"label": "C1", "quote": FORMULA}],
        "caveats": [caveat], "confidence": .8, "insufficient_context": False, "needs_clarification": False,
        "evidence_bindings": {"claims": [[1]], "caveats": [[2]], "claim_units": ["U1"],
                              "claim_applications": [None], "caveat_units": ["U1"]},
        "case_assessments": [check("U1", "resolved")]}}
    raw = checker_raw([ASKS_U1], claims=1, caveats=1)
    raw["caveat_evidence"]["caveat_1"]["citation_indices"] = [2]
    answer = (await run_verification("verify_support", state, raw))["answer"]
    assert answer["caveats"] == [caveat] and "15%" in answer["answer"]
    # The per-part layer takes a caveat without a conditional opener for a picked branch: that is why it opens so.
    asks = {**ASKS_U1, "conditions": [{**ASKS_U1["conditions"][0], "quote": FORMULA}]}
    plain = {**state["answer"], "caveats": ["Nguồn còn quy định riêng tại [C1]: «" + FORMULA + "»"]}
    assert violating_claims(plain, [asks], surface="caveats") == {1: "selects_unknown_branch"}
    assert violating_claims(state["answer"], [asks], surface="caveats") == {}


def plan_trace_state(answer):
    answer["case_assessments"] = RESOLVED
    return {"question": "q", "intent": "tax_question", "context_chunks": quote_contexts(CONTEXT, "v19"),
            "case_plan": TWO, "answer": answer, "retry_count": 0, "request_units": UNITS}


def event_payload(trace, name):
    (event,) = [e for e in trace.events if e.node_name == name]
    return json.loads(event.output_excerpt)


async def test_the_plan_retry_that_preempts_the_checker_is_traced():
    trace = TraceContext()
    nodes = make_nodes(planning_deps({}), trace)
    answer = answer_of(["Sai mã số thuế thì điều chỉnh."], [[RULE_B]], [1])
    out = await nodes["validate_answer"](plan_trace_state(answer))
    assert "B2" in out["validation_error"]
    assert event_payload(trace, "case_plan_retry_preempted_checker") == {
        "attempt": 0, "violations": [{"kind": "missing_branch", "branch_ids": ["B2"]}]}
    assert not [e for e in trace.events if e.node_name == "case_plan_violations_masked"]


async def test_a_plan_violation_hidden_behind_an_earlier_error_is_traced_as_masked():
    trace = TraceContext()
    nodes = make_nodes(planning_deps({}), trace)
    answer = answer_of(["Sai mã số thuế thì điều chỉnh."], [[RULE_B + " (đã sửa)"]], [1])  # quote not in the source
    out = await nodes["validate_answer"](plan_trace_state(answer))
    assert out["validation_error"] and "B2" not in out["validation_error"]  # behaviour unchanged
    assert event_payload(trace, "case_plan_violations_masked") == {"attempt": 0, "violations": [
        {"kind": "missing_branch", "branch_ids": ["B1"]}, {"kind": "missing_branch", "branch_ids": ["B2"]}]}
    assert not [e for e in trace.events if e.node_name == "case_plan_retry_preempted_checker"]


def test_when_every_statement_merges_cases_each_case_gets_its_caveat():
    answer = answer_of(["Sai mã số thuế hoặc tên thì điều chỉnh."], [[RULE_B, RULE_A]], [1])
    violations = plan_violations(answer, RESOLVED, TWO)
    assert [v["kind"] for v in violations] == ["merged_branches"]
    fixed = enforce_plan(answer, violations, RESOLVED, TWO)
    assert fixed["answer"] == answer["answer"]  # nothing could be dropped
    assert fixed["caveats"] == [PLAN_GAP_CAVEAT.format(label="C1", quote=RULE_B),
                                PLAN_GAP_CAVEAT.format(label="C1", quote=RULE_A)]
    assert len(fixed["evidence_bindings"]["caveats"]) == 2
    assert fixed["evidence_bindings"]["caveat_units"] == ["U1", "U1"]
    assert fixed["citations"] == answer["citations"]


async def test_the_planner_sees_the_facts_of_the_conversation():
    d = planning_deps(plan_wire(branch("B1", "Sai mã số thuế", {"label": "C1", "quote_index": q(RULE_B)})))
    state = {**planning_state(), "rewritten_query": "câu hỏi nối tiếp", "conversation_resolution": {
        "mode": "follow_up", "related_turn_ids": [], "active_facts": [
            {"field": "buyer_type", "value": "người mua là cá nhân không có mã số thuế", "assertion": "reported"}]}}
    await make_nodes(d, None)["plan_cases"](state)
    assert "người mua là cá nhân không có mã số thuế" in d.gateway.calls[-1]["user"]
    await make_nodes(d, None)["plan_cases"](planning_state())
    assert "NGỮ CẢNH HỘI THOẠI" not in d.gateway.calls[-1]["user"]


async def test_planning_is_skipped_when_the_turn_is_already_late():
    d = planning_deps(plan_wire(branch("B1", "Sai mã số thuế", {"label": "C1", "quote_index": q(RULE_B)})))
    trace = TraceContext()
    late = {**planning_state(), "graph_started_at": time.perf_counter() - 100}
    assert await make_nodes(d, trace)["plan_cases"](late) == {"case_plan": None}
    assert not [c for c in d.gateway.calls if c["task"] == "case_plan"]
    assert event_payload(trace, "case_plan_unavailable") == {"reason": "time_budget"}


async def test_a_slow_planning_call_is_cut_at_the_remaining_budget():
    d = planning_deps({})
    d.settings = d.settings.model_copy(update={"tax_qa_case_planning_retrieval_cutoff_s": 0.05})

    async def slow(*args, **kwargs):
        await asyncio.sleep(5)
    d.gateway.structured_completion = slow
    trace = TraceContext()
    started = time.perf_counter()
    out = await make_nodes(d, trace)["plan_cases"]({**planning_state(), "graph_started_at": started})
    assert out == {"case_plan": None} and time.perf_counter() - started < 2
    assert event_payload(trace, "case_plan_unavailable") == {"reason": "timeout"}


def test_plan_schema_goes_out_like_the_rewrite_schema():
    from app.infrastructure.llm.gateway import response_format_for
    from app.modules.tax_qa.workflows.request_units import UnitRewriteResult

    def keys(node):
        if isinstance(node, dict):
            return set(node) | {k for v in node.values() for k in keys(v)}
        return {k for v in node for k in keys(v)} if isinstance(node, list) else set()

    bound = bound_case_plan(STATE, quote_contexts(CONTEXT, "v19"))
    rewrite = response_format_for(UnitRewriteResult)["json_schema"]
    for schema in (bound, bound.__mro__[1]):
        sent = response_format_for(schema)["json_schema"]
        assert sent["strict"] == rewrite["strict"]
        assert not keys(sent["schema"]) & {"minItems", "maxItems", "minLength", "maxLength"}
        assert all(o["required"] == list(o["properties"]) for o in sent["schema"].get("$defs", {}).values()
                   if o.get("type") == "object")
    # Pydantic still holds every bound for the local check.
    assert {"maxItems", "minLength", "maxLength"} <= keys(bound.model_json_schema())
