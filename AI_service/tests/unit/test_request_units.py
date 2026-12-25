"""Unit-aware retrieval, bounded source repair, and final-answer coverage without providers."""

import json
import re
from copy import deepcopy
from datetime import date

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.application.jev_guard import JevGuard
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.citations import (
    check_quotes,
    resolve_quote_selections,
    source_quote_blocks,
    source_quote_choices,
)
from app.modules.tax_qa.domain.search_terms import legal_search_terms
from app.modules.tax_qa.domain.unit_retrieval import fair_context
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import current_prompt_versions
from app.modules.tax_qa.workflows.nodes.decision import make_nodes as decision_nodes
from app.modules.tax_qa.workflows.nodes.retrieval import make_nodes
from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
from app.modules.tax_qa.workflows.request_coverage import answer_fingerprint, coverage_schema
from app.modules.tax_qa.workflows.request_units import bound_unit_schema, unit_sources
from app.modules.tax_qa.workflows.statement_answer import StatementAnswerResult, render_statement_answer
from app.modules.tax_qa.workflows.support_contract import statement_support_schema
from app.shared.errors import LLMUnavailableError
from app.shared.tracing import TraceContext
from tests.unit.test_jev_guard import FakeDecisions
from tests.unit.test_tax_qa_graph import base_gateway, deps, retrieved

QUESTION = "hóa đơn và kê khai thuế"
INVOICE = "Doanh nghiệp lập hóa đơn điện tử khi bán hàng."
FILING = "Doanh nghiệp kê khai thuế theo quy định áp dụng."


def test_geographic_condition_keeps_statutory_word_order_without_flipping_condition():
    same = legal_search_terms("Kê khai tại địa điểm cùng tỉnh", ["địa điểm kinh doanh"])
    assert "tỉnh cùng" in same and "cùng tỉnh" in same and "tỉnh khác" not in same
    other = legal_search_terms("Kê khai địa điểm khác tỉnh", [])
    assert "tỉnh khác" in other and "tỉnh cùng" not in other


def unit(i, quote, query):
    return {"unit_id": f"U{i}", "request_quote": quote, "source_turn_id": "u0", "query": query,
            "fallback_query": query + " bổ sung", "tax_type": None}


UNITS = [unit(1, "hóa đơn", "Hóa đơn ở địa điểm mới của doanh nghiệp"),
         unit(2, "kê khai thuế", "Kê khai thuế ở địa điểm mới của doanh nghiệp")]


def rewrite():
    return {"query": QUESTION, "keywords": [], "search_queries": [],
            "requested_outputs": [{"kind": "explanation", "source_id": 1}],
            "conversation": {"mode": "new_topic", "related_turn_ids": [], "fact_ids": [], "facts": [],
                             "tax_type": None, "inherit_date_from": None},
            "units": [{"source_id": i, **{k: u[k] for k in ("query", "fallback_query", "tax_type")}}
                      for i, u in enumerate(UNITS, 1)]}


def test_units_are_versioned_and_do_not_change_legacy_configuration():
    assert current_prompt_versions(Settings(_env_file=None)).rewrite == "v6"
    assert current_prompt_versions(Settings(_env_file=None, tax_qa_request_units_enabled=True)).rewrite == "v17"
    parsed = bound_unit_schema({"current_turn_id": "u0", "question": QUESTION}).model_validate(rewrite())
    assert len(parsed.units) == 2


@pytest.mark.parametrize("mutation", ["assistant", "fake_quote", "duplicate", "too_many"])
def test_units_cannot_invent_user_requests(mutation):
    value = rewrite()
    if mutation == "assistant":
        value["units"][0]["source_id"] = 0
    elif mutation == "fake_quote":
        value["units"][0]["source_id"] = 999
    elif mutation == "duplicate":
        value["units"][1] = deepcopy(value["units"][0])
    else:
        value["units"] *= 3
    with pytest.raises(ValidationError):
        bound_unit_schema({"current_turn_id": "u0", "question": QUESTION}).model_validate(value)


def test_unit_quote_cannot_merge_two_user_clauses():
    sources = unit_sources({"current_turn_id": "u0", "question": QUESTION})
    assert [s["request_quote"] for s in sources] == ["hóa đơn", "kê khai thuế"]


def test_duplicate_history_attempts_cannot_create_duplicate_summary_work():
    repeated = "Cần lưu ý hóa đơn và kê khai thuế?"
    current = {"current_turn_id": "u0", "question": "Tóm tắt việc đã hỏi.",
               "history": [{"message_id": "a", "role": "user", "content": repeated},
                           {"message_id": "b", "role": "user", "content": repeated}]}
    value = rewrite()
    value["conversation"].update(mode="summary", related_turn_ids=["a", "b"])
    assert not any(s["source_turn_id"] == "b" for s in unit_sources(current))
    value["units"] = [{**value["units"][0], "source_id": 2} for _ in range(2)]
    with pytest.raises(ValidationError, match="distinct UNIT_SOURCES"):
        bound_unit_schema(current).model_validate(value)


def test_compact_wire_schema_preserves_types_required_and_full_local_validation():
    schema = bound_unit_schema({"current_turn_id": "u0", "question": QUESTION})
    wire = response_format_for(schema)["json_schema"]["schema"]
    assert "maxItems" not in str(wire)
    assert "units" in wire["required"]
    assert wire["$defs"]["SelectedUnit"]["additionalProperties"] is False
    assert schema.model_json_schema()["properties"]["units"]["maxItems"] == 4
    invalid = rewrite()
    invalid["units"] *= 3
    with pytest.raises(ValidationError):
        schema.model_validate(invalid)


def test_v17_quote_blocks_keep_heading_and_rule_verbatim_without_changing_legacy_indices():
    content = "Tên, địa chỉ của người bán\nTrên hóa đơn phải ghi thông tin theo đăng ký."
    legacy = source_quote_choices(content)
    blocks = source_quote_blocks(content)
    assert len(legacy) == 2 and len(blocks) == 1
    context = [{"label": "C1", "content": content, "quote_choices": blocks}]
    selected = resolve_quote_selections({"citations": [{"label": "C1", "quote_index": 1}]}, context)
    assert "phải ghi" in selected["citations"][0]["quote"]
    assert check_quotes(selected["citations"], context).ok
    old = resolve_quote_selections({"citations": [{"label": "C1", "quote_index": 1}]},
                                  [{"label": "C1", "content": content}])
    assert old["citations"][0]["quote"] == legacy[0]


def test_summary_memory_references_are_derived_from_provenanced_units():
    state = {"current_turn_id": "u0", "question": "Tóm tắt các việc về địa điểm mới.",
             "history": [{"message_id": "u1", "role": "user", "content": "Cần hóa đơn gì?"},
                         {"message_id": "u2", "role": "user", "content": "Kê khai ở đâu?"}]}
    value = rewrite()
    value["conversation"].update(mode="summary", related_turn_ids=["u1", "u2"])
    value["units"][0]["source_id"] = 2
    value["units"][1]["source_id"] = 3
    assert bound_unit_schema(state).model_validate(value).conversation.related_turn_ids == ["u1", "u2"]
    value["units"].pop()
    assert bound_unit_schema(state).model_validate(value).conversation.related_turn_ids == ["u1"]
    value["units"][0]["source_id"] = 1
    with pytest.raises(ValidationError, match="concrete work"):
        bound_unit_schema(state).model_validate(value)


class Lanes:
    def __init__(self, *, missing=False, recover=True):
        self.missing, self.recover = missing, recover
        self.searches, self.scored = [], []

    async def hybrid_search(self, query, keywords, **kwargs):
        if kwargs.get("additional_queries"):
            query = kwargs["additional_queries"][0]
        self.searches.append(query)
        if query == UNITS[1]["query"] and self.missing:
            return []
        if query == UNITS[1]["fallback_query"] and not self.recover:
            return []
        if "Kê khai" in query:
            return [retrieved("filing", .9, content=FILING)]
        return [retrieved("invoice" + str(i), .9, content=INVOICE) for i in range(30)]

    async def rerank(self, query, candidates, top_k=None):
        self.scored.append(len(candidates))
        return candidates[:top_k]

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        return chunks


def state():
    return {"question": QUESTION, "current_turn_id": "u0", "on_date": date(2026, 10, 27),
            "company_context": {"business_type": "doanh nghiệp"}, "source_type": "legal",
            "request_units": deepcopy(UNITS)}


async def test_invoice_candidates_cannot_push_filing_out_of_the_shared_budget():
    service = Lanes()
    d = deps(base_gateway(), service)
    nodes = make_nodes(d, None)
    result = await nodes["retrieve"](state())
    assert "filing" in [c.chunk_id for c in result["candidates"]]
    assert sum(service.scored) <= d.settings.rerank_candidates
    assert len(result["candidates"]) <= d.settings.rerank_top_k
    expanded = await nodes["expand_context"]({**state(), **result})
    assert all(r["context_labels"] for r in expanded["unit_retrieval"])


async def test_a_one_part_question_may_use_the_whole_context_budget():
    # Live 30/10 a fixed two passages per part left a one-part question 2 of 5 and dropped a sibling branch.
    d = deps(base_gateway(), Lanes())
    one = {**state(), "request_units": [deepcopy(UNITS[0])]}
    result = await make_nodes(d, None)["retrieve"](one)
    assert len(result["candidates"]) == d.settings.rerank_top_k


async def test_unit_keywords_reach_lexical_search_instead_of_an_entire_user_clause():
    observed = []
    class Search(Lanes):
        async def hybrid_search(self, query, keywords, **kwargs):
            observed.append(keywords)
            return await super().hybrid_search(query, keywords, **kwargs)
    current = state()
    current["request_units"][1]["keywords"] = ["cùng tỉnh", "khai thuế giá trị gia tăng"]
    await make_nodes(deps(base_gateway(), Search()), None)["retrieve"](current)
    assert observed == [[], ["cùng tỉnh", "khai thuế giá trị gia tăng"]]


async def test_context_budget_loss_is_reported_per_unit():
    service = Lanes()
    async def only_first(chunks, *args, **kwargs):
        return chunks[:1]
    service.expand_context = only_first
    nodes = make_nodes(deps(base_gateway(), service), None)
    found = await nodes["retrieve"](state())
    expanded = await nodes["expand_context"]({**state(), **found})
    assert expanded["unit_retrieval"][0]["context_labels"]
    assert expanded["unit_retrieval"][1]["context_labels"] == []


def test_unit_checker_cannot_merge_ids_or_replace_them_with_another_quote():
    base = statement_support_schema(((1,),), ())
    schema = coverage_schema(base, QUESTION, [], 1, units=(("U1", "hóa đơn"), ("U2", "kê khai thuế")))
    assert len(schema.model_validate(verdict()).request_checks) == 2
    value = verdict()
    value["request_checks"][1]["unit_id"] = "U1"
    with pytest.raises(ValidationError, match="unit_id exactly once"):
        schema.model_validate(value)
    value = verdict()
    value["request_checks"][1]["request_quote"] = "hóa đơn"
    with pytest.raises(ValidationError):
        schema.model_validate(value)


async def test_coverage_of_an_old_answer_cannot_certify_the_pruned_answer():
    d = deps(base_gateway(), Lanes())
    current = {"answer": INVOICE + " [C1]", "citations": [{"label": "C1", "quote": INVOICE}],
               "caveats": [], "confidence": .99}
    report = {"request_coverage_checked": True,
              "request_coverage_answer_sha256": answer_fingerprint({**current, "answer": "old draft"})}
    context = [{"label": "C1", "chunk_id": "invoice", "content": INVOICE,
                "document_number": "TEST", "structure_path": "test"}]
    result = await decision_nodes(d, None)["escalation_check"]({**state(), "answer": current,
                "request_parts": [u["request_quote"] for u in UNITS], "context_chunks": context,
                "citation_check": report, "session_id": "stale"})
    assert result["response"]["citation_check"]["request_coverage_stale"]
    assert not result["response"]["citation_check"]["request_coverage_checked"]
    assert result["response"]["needs_expert"]


def test_shared_passage_carries_both_unit_ids_without_mutating_inputs():
    first = retrieved("same", .9)
    second = deepcopy(first)
    first.unit_ids, second.unit_ids = ["U1"], ["U2"]
    selected = fair_context([[first], [second]], 1)
    assert selected[0].unit_ids == ["U1", "U2"]
    assert first.unit_ids == ["U1"]


def statement(text, label):
    return {"text": text, "evidence": [{"label": label, "quote_index": 1}]}


def verdict(recovered=False):
    count = 2 if recovered else 1
    return {"checked_claims": list(range(1, count + 1)), "unsupported_claims": [], "unsupported": [],
            "unsupported_caveats": [], "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": [],
            "claim_evidence": [{"item_id": i, "supported": True, "citation_indices": [i]}
                               for i in range(1, count + 1)], "caveat_evidence": [],
            "request_checks": [{"unit_id": "U1", "request_quote": "hóa đơn", "status": "answered",
                                "claim_ids": [1], "label": "", "quote": ""},
                               {"unit_id": "U2", "request_quote": "kê khai thuế",
                                "status": "answered" if recovered else "source_missing",
                                "claim_ids": [2] if recovered else [], "label": "", "quote": ""}]}


def provider_verdict(recovered=False):
    return {k: v for k, v in verdict(recovered).items() if k not in {
        "checked_claims", "unsupported_claims", "unsupported", "unsupported_caveats"}}


@pytest.mark.parametrize("recover", [True, False])
async def test_full_graph_repairs_only_the_missing_unit_once_then_reports_final_coverage(recover):
    service = Lanes(missing=True, recover=recover)
    first = {"statements": [statement("Doanh nghiệp lập hóa đơn điện tử khi bán hàng.", "C1")],
             "caveats": [], "confidence": .9}
    second = {**first, "statements": [statement("Doanh nghiệp lập hóa đơn điện tử khi bán hàng.", "C2"),
                                      statement("Doanh nghiệp kê khai thuế theo quy định áp dụng.", "C1")]}
    if not recover:
        second = first
    gateway = base_gateway(rewrite=rewrite(), answer=[first, second],
                           verify=[provider_verdict(), provider_verdict(recover)])
    d = deps(gateway, service)
    d.prompts = PromptVersions(rewrite="v17", answer="v15", support="v15")
    trace = TraceContext()
    result = await run_tax_qa({**state(), "session_id": "unit-test"}, d, trace)
    assert result["status"] == "answered"
    assert service.searches.count(UNITS[1]["fallback_query"]) == 1
    assert UNITS[0]["fallback_query"] not in service.searches
    assert len(service.searches) == 3
    assert result["citation_check"]["request_coverage_checked"]
    if recover:
        assert result["citation_check"]["unavailable_requests"] == []
    else:
        assert result["citation_check"]["unavailable_requests"] == ["kê khai thuế"]
        assert any("kê khai thuế" in c for c in result["caveats"]) and result["needs_expert"]
    assert sum(e.node_name == "retry_strategy" for e in trace.events) == 1


async def test_jev_failure_of_one_unit_keeps_independently_reverified_other_unit():
    first = {"statements": [statement(INVOICE, "C1"), statement(FILING, "C2")],
             "caveats": [], "confidence": .9}
    def check(user):
        block = user.split("DANH SÁCH NHẬN ĐỊNH (ID do hệ thống gán):\n", 1)[1].split("\n\nCAVEATS", 1)[0]
        count = len(re.findall(r"^\d+\. ", block, re.M))
        return provider_verdict(count == 2)
    gateway = base_gateway(rewrite=rewrite(), answer=[first, deepcopy(first)], verify=check)
    d = deps(gateway, Lanes())
    d.prompts = PromptVersions(rewrite="v17", answer="v15", support="v15")
    d.settings = d.settings.model_copy(update={"enable_jev": True})
    d.jev = JevGuard(FakeDecisions(bad_claims=(2,)), d.settings)
    result = await run_tax_qa({**state(), "session_id": "partial-unit"}, d)
    assert result["status"] == "answered" and INVOICE in result["answer"] and FILING not in result["answer"]
    assert result["needs_expert"] and result["citation_check"]["missing_requests"] == ["kê khai thuế"]
    assert result["citation_check"]["request_checks"][1]["status"] == "unverified"
    assert result["citation_check"]["jev_claims_failed"] == 0  # Remaining claim was checked again.
    assert sum(c["task"] == "answer" for c in gateway.calls) == 2


async def test_checker_outage_does_not_leave_a_false_conditional_block_after_recovery():
    context = [{"label": f"C{i}", **retrieved(str(i), .9, content=text).to_state()}
               for i, text in ((1, INVOICE), (2, FILING))]
    answer = render_statement_answer(StatementAnswerResult.model_validate({
        "statements": [statement(INVOICE, "C1"), statement(FILING, "C2")],
        "caveats": [], "confidence": .9}), context)
    value = provider_verdict(True)
    value["claim_evidence"][1].update(supported=False, citation_indices=[], reason="Not enough direct support.")
    attempts = 0
    def respond(_user):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise LLMUnavailableError("temporary checker outage")
        return value
    d = deps(base_gateway(verify=respond), Lanes())
    d.prompts = PromptVersions(support="v15")
    nodes = verification_nodes(d, None)
    current = {**state(), "answer": answer, "context_chunks": context, "retry_count": 0,
               "request_parts": [u["request_quote"] for u in UNITS],
               "conversation_resolution": {"mode": "new_topic", "related_turn_ids": [], "active_facts": []}}
    # The outage is the checker's, so only the checker is re-run, inside the same step; the answer is not
    # regenerated to get a second check.
    second = await nodes["verify_support"](current)
    assert not second.get("support_check_pending") and second["failed_claims"] == [2]
    assert not second.get("support_checker_failed")
    current.update(second)
    kept = await nodes["low_confidence"](current)
    assert INVOICE in kept["answer"]["answer"] and not kept["answer"].get("insufficient_context")
    checked = await nodes["verify_kept"]({**current, **kept})
    assert checked["citation_check"]["support_certificate_reused"]
    assert attempts == 2


async def test_a_checker_that_fails_twice_ends_safely_without_regenerating_the_answer():
    # Live 28/10 (R6): the checker's own output failed, yet a correct GPT-4.1 answer was generated again (35% of
    # the turn) and the checker failed again. Only the failed step is re-run; a second failure ends the turn.
    first = {"statements": [statement(INVOICE, "C1"), statement(FILING, "C2")], "caveats": [], "confidence": .9}

    def broken(_user):
        raise LLMUnavailableError("checker output does not match its schema")

    gateway = base_gateway(rewrite=rewrite(), answer=[first, deepcopy(first)], verify=broken)
    d = deps(gateway, Lanes())
    d.prompts = PromptVersions(rewrite="v17", answer="v15", support="v15")
    trace = TraceContext()
    result = await run_tax_qa({**state(), "session_id": "checker-down"}, d, trace)
    assert sum(c["task"] == "answer" for c in gateway.calls) == 1
    assert sum(c["task"] == "verify" for c in gateway.calls) == 2
    assert sum(e.node_name == "support_checker_retry" for e in trace.events) == 1
    assert not any(e.node_name == "retry_strategy" for e in trace.events)
    assert result["status"] == "insufficient_evidence" and result["needs_expert"]
    assert result["citation_check"]["support_error"]


async def test_an_unsupported_claim_is_searched_for_once_before_the_retry_and_old_passages_stay():
    # Live 28/10 (R8): only the rate article was retrieved, so "800 × 15%" had no formula to cite; the retry
    # rewrote the answer on the same context and failed again. The failed claim is now searched for first.
    class Recording(Lanes):
        def __init__(self):
            super().__init__()
            self.additional, self.ranking = [], []

        async def hybrid_search(self, query, keywords, **kwargs):
            self.additional.append(kwargs.get("additional_queries"))
            return await super().hybrid_search(query, keywords, **kwargs)

        async def rerank(self, query, candidates, top_k=None):
            self.ranking.append(query)
            return await super().rerank(query, candidates, top_k)

    claim = "Doanh nghiệp kê khai thuế theo quy định áp dụng."
    answer = {"statements": [statement(INVOICE, "C1"), statement(claim, "C2")], "caveats": [], "confidence": .9}
    failed = deepcopy(provider_verdict(True))
    failed["claim_evidence"][1].update(supported=False, citation_indices=[], reason="C1 không nêu việc kê khai.")
    service = Recording()
    gateway = base_gateway(rewrite=rewrite(), answer=[answer, deepcopy(answer)],
                           verify=[failed, provider_verdict(True)])
    d = deps(gateway, service)
    d.prompts = PromptVersions(rewrite="v17", answer="v15", support="v15")
    trace = TraceContext()
    await run_tax_qa({**state(), "session_id": "claim-search"}, d, trace)
    strategies = [json.loads(e.output_excerpt)["strategy"] for e in trace.events if e.node_name == "retry_strategy"]
    assert strategies == ["supplement_evidence"]
    assert [claim] in [q[1:] for q in service.additional if q]  # the failed claim itself was a search query
    assert any("Nhận định cần căn cứ: " + claim in q for q in service.ranking)
    assert sum(c["task"] == "answer" for c in gateway.calls) == 2  # still exactly one answer retry


async def test_a_claim_search_adds_passages_without_dropping_the_verified_ones():
    from dataclasses import replace as with_units

    old = with_units(retrieved("rate-article", .9, content=INVOICE), unit_ids=["U1"])

    class Formula(Lanes):
        async def hybrid_search(self, query, keywords, **kwargs):
            self.searches.append(kwargs.get("additional_queries"))
            return [retrieved("formula-article", .9, content=FILING)]

    service = Formula()
    nodes = make_nodes(deps(base_gateway(), service), None)
    current = {**state(), "request_units": deepcopy(UNITS[:1]), "candidates": [old],
               "retrieval_repair_units": ["U1"], "retrieval_repair_claims": ["Số thuế là 800 triệu × 15%."]}
    update = await nodes["repair_retrieval"](current)
    assert {c.chunk_id for c in update["candidates"]} == {"formula-article", "rate-article"}
    assert service.searches == [[UNITS[0]["fallback_query"], "Số thuế là 800 triệu × 15%."]]
    assert update["retrieval_repair_claims"] == [] and update["retrieval_repair_count"] == 1


# 11/11 (ERP_MULTI_PRODUCT_20261111): "Cả 3 sản phẩm … thuế suất bao nhiêu?" is one user clause and three pieces of
# work, one per product; only a true copy (same clause and same query) is duplicate work.
def test_one_clause_may_carry_one_unit_per_entity():
    from app.modules.tax_qa.workflows.request_units import resolved_units

    state = {"current_turn_id": "u0", "question": QUESTION}
    value = rewrite()
    first = value["units"][0]
    value["units"] = [{**first, "query": f"Thuế suất GTGT khi bán {name} trong nước"}
                      for name in ("trà xanh", "bánh quy bơ", "thẻ điện thoại")]
    parsed = bound_unit_schema(state).model_validate(value)
    units = resolved_units(parsed, state)
    assert [u["unit_id"] for u in units] == ["U1", "U2", "U3"]
    assert len({u["request_quote"] for u in units}) == 1 and len({u["query"] for u in units}) == 3


def test_the_same_clause_with_the_same_query_is_still_duplicate_work():
    value = rewrite()
    copy = {**value["units"][0], "query": "  " + value["units"][0]["query"].upper() + " "}
    value["units"] = [value["units"][0], copy]
    with pytest.raises(ValidationError, match="distinct UNIT_SOURCES"):
        bound_unit_schema({"current_turn_id": "u0", "question": QUESTION}).model_validate(value)


class FiledUnderAnotherTax:
    """The passage that answers is found only when the search is not limited to the tax of the turn."""

    def __init__(self, other=.9):
        self.filters, self.other = [], other

    async def hybrid_search(self, query, keywords, **kwargs):
        self.filters.append(kwargs["tax_types"])
        return [retrieved("near", .1)] if kwargs["tax_types"] else [retrieved("right", self.other)]

    async def rerank(self, query, candidates, top_k=None):
        return candidates[:top_k]


async def test_a_turn_that_found_nothing_under_its_tax_is_searched_once_without_it():
    async def search(retrieval, tax_type="VAT"):
        d = deps(None, retrieval)
        d.settings = d.settings.model_copy(update={"enable_jev": False, "relevance_threshold": .5})
        unit = {**deepcopy(UNITS[0]), "tax_type": tax_type}
        return await make_nodes(d, None)["retrieve"]({**state(), "request_units": [unit]})

    retrieval = FiledUnderAnotherTax()
    found = await search(retrieval)
    assert [c.chunk_id for c in found["candidates"]] == ["right"] and retrieval.filters == [["VAT"], None]
    nothing = FiledUnderAnotherTax(other=.1)
    assert (await search(nothing))["candidates"] == [] and len(nothing.filters) == 2  # once, then "not found"
    unfiltered = FiledUnderAnotherTax()
    await search(unfiltered, tax_type=None)
    assert unfiltered.filters == [None]
