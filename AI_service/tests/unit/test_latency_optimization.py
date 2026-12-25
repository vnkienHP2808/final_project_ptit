"""No-loss metadata normalization, bounded parallel lanes and unchanged evidence checks."""

import asyncio
import json
from copy import deepcopy
from datetime import date

import httpx
import pytest
import respx
from pydantic import ValidationError

from app.config import Settings
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.citations import quote_in_source, source_quote_blocks, source_quote_blocks_v2
from app.modules.tax_qa.domain.conversation_memory import resolve_conversation
from app.modules.tax_qa.workflows.case_resolution import case_context
from app.modules.tax_qa.workflows.nodes import current_prompt_versions
from app.modules.tax_qa.workflows.nodes.common import conversation_context
from app.modules.tax_qa.workflows.nodes.generation import make_nodes as generation_nodes
from app.modules.tax_qa.workflows.nodes.retrieval import make_nodes
from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
from app.modules.tax_qa.workflows.request_units import bound_unit_schema
from app.modules.tax_qa.workflows.rewrite_normalization import normalize_keywords
from app.shared.errors import RetrievalError
from app.shared.tracing import TraceContext
from tests.conftest import TEST_BASE_URL, chat_completion_json
from tests.unit.test_case_resolution import raw_clarification, verdict
from tests.unit.test_case_resolution import state as case_state
from tests.unit.test_request_units import rewrite
from tests.unit.test_tax_qa_graph import base_gateway, deps, retrieved


def rewrite_payload():
    payload = rewrite()
    payload["keywords"] = [f"term {i}" for i in range(6)]
    for unit in payload["units"]:
        unit.update(application_intent="apply_to_case", keywords=[f"term {i}" for i in range(5)])
    return payload


def rewrite_state():
    return {"current_turn_id": "u0", "question": "hóa đơn và kê khai thuế"}


def test_keyword_overflow_preserves_every_search_term_and_all_fact_provenance():
    value = rewrite_payload()
    before = deepcopy(value)
    with pytest.raises(ValidationError):
        bound_unit_schema(rewrite_state(), case_resolution=True).model_validate(value)
    result = bound_unit_schema(rewrite_state(), case_resolution=True,
                               normalize_search_metadata=True).model_validate(value)
    assert value == before
    assert len(result.keywords) == 5 and all(len(u.keywords) == 4 for u in result.units)
    for raw, normalized in zip([before, *before["units"]], [result, *result.units], strict=True):
        assert all(term in normalized.keywords or term in normalized.query for term in raw["keywords"])
    assert result.conversation.model_dump() == {**before["conversation"], "cancelled_turn_ids": [], "cancel_quote": ""}
    assert len(result._keyword_adjustments) == 3


# An undated inherit_date_from is no longer an error: it is dropped (test_conversation_memory, live 16/11)
@pytest.mark.parametrize("mutation", ["source", "unit_count", "keyword_type"])
def test_safe_keyword_normalization_does_not_repair_semantic_errors(mutation):
    value = rewrite_payload()
    if mutation == "source":
        value["units"][0]["source_id"] = 999
    elif mutation == "unit_count":
        value["units"] *= 3
    else:
        value["units"][0]["keywords"][0] = 15
    with pytest.raises(ValidationError):
        bound_unit_schema(rewrite_state(), case_resolution=True, normalize_search_metadata=True).model_validate(value)


def test_normalizer_never_truncates_query_to_fit_overflow():
    value = {"query": "x" * 599, "keywords": ["one", "two", "three", "four", "fifth"]}
    result, change = normalize_keywords(value, 4, max_query_length=600)
    assert result == value and change is None


@respx.mock
async def test_keyword_overflow_uses_one_provider_call_not_an_llm_repair(gateway):
    route = respx.post(TEST_BASE_URL + "/chat/completions").mock(return_value=httpx.Response(
        200, json=chat_completion_json(json.dumps(rewrite_payload()))))
    schema = bound_unit_schema(rewrite_state(), case_resolution=True, normalize_search_metadata=True)
    trace = TraceContext()
    result = await gateway.structured_completion("rewrite", "test", "test", schema, trace=trace)
    assert route.call_count == 1 and result._keyword_adjustments
    assert not any(e.node_name == "structured_output_repair" for e in trace.events)


def lane_state():
    return {"question": "Thuế TNDN", "on_date": date(2026, 10, 28), "company_context": {}, "request_units": [
        {"unit_id": f"U{i}", "query": f"query{i}", "fallback_query": f"fallback{i}",
         "request_quote": f"work{i}", "tax_type": "CIT"} for i in range(1, 4)]}


class LaneRetrieval:
    def __init__(self):
        self.active = 0
        self.peak = 0
        self.scored = []

    async def hybrid_search(self, query, *args, **kwargs):
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            await asyncio.sleep(.004 * (4 - int(query[-1])))  # Reverse completion order intentionally.
            return [retrieved("shared", .99), retrieved(query, .98), *[retrieved(f"{query}-{i}", .8)
                                                                     for i in range(15)]]
        finally:
            self.active -= 1

    async def rerank(self, query, candidates, top_k=None):
        self.scored.append(len(candidates))
        await asyncio.sleep(0)
        return candidates[:top_k]


@pytest.mark.parametrize("concurrency", [1, 2, 3])
async def test_parallel_retrieval_preserves_order_budgets_and_shared_source_bindings(concurrency):
    results = []
    for enabled in (False, True):
        service = LaneRetrieval()
        d = deps(base_gateway(), service)
        d.settings = d.settings.model_copy(update={"tax_qa_latency_optimization_enabled": enabled,
                                                    "tax_qa_retrieval_concurrency": concurrency})
        result = await make_nodes(d, TraceContext())["retrieve"](lane_state())
        results.append(([(c.chunk_id, c.unit_ids) for c in result["candidates"]], result["unit_retrieval"]))
        assert sum(service.scored) <= d.settings.rerank_candidates
        assert service.peak == (concurrency if enabled else 1)
        assert [r["unit_id"] for r in result["unit_retrieval"]] == ["U1", "U2", "U3"]
    assert results[0] == results[1]


@pytest.mark.parametrize("external_cancel", [False, True])
async def test_failed_or_cancelled_batch_cancels_siblings_and_queued_work(external_cancel):
    started = asyncio.Event()
    live, cancelled, visited = set(), set(), set()
    class Retrieval:
        async def hybrid_search(self, query, *args, **kwargs):
            live.add(query)
            visited.add(query)
            if len(live) == 2:
                started.set()
            try:
                await started.wait()
                if query == "query1" and not external_cancel:
                    raise RetrievalError("test failure")
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.add(query)
                raise
            finally:
                live.discard(query)
    d = deps(base_gateway(), Retrieval())
    d.settings = d.settings.model_copy(update={"tax_qa_latency_optimization_enabled": True,
                                                "tax_qa_retrieval_concurrency": 2})
    task = asyncio.create_task(make_nodes(d, None)["retrieve"](lane_state()))
    await asyncio.wait_for(started.wait(), 1)
    if external_cancel:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        result = await asyncio.wait_for(task, 1)
        assert result["response"]["error_code"] == "retrieval_unavailable"
    assert not live and cancelled
    if external_cancel:
        assert "query3" not in visited


def test_compact_context_keeps_all_decision_and_source_data_without_repeated_execution_metadata():
    s = case_state()
    s["request_units"][0].update(fallback_query="Fallback diagnostic", keywords=["unused execution keyword"],
                                 source_turn_id="old", requested_kinds=["rate_or_threshold"])
    s["unit_retrieval"] = [{"unit_id": "U1", "context_labels": ["C1"], "ranked_ids": ["diagnostic-id"],
                             "candidate_count": 30, "query": "Repeated query"}]
    full = conversation_context(s) + case_context(s)
    lean = conversation_context(s, compact=True) + case_context(s, include_units=False)
    assert len(lean) < len(full)
    for key in ("request_quote", "application_intent", "source_turn_id", "query", "requested_kinds"):
        assert str(s["request_units"][0][key]).strip("[]'") in lean or key in lean
    assert "FACT_SOURCES" in lean and "Fallback diagnostic" not in lean and "diagnostic-id" not in lean
    assert "context_labels" in lean and "C1" in lean


async def test_optimized_prompts_still_ask_for_unknown_case_and_reject_supported_but_unresolved_answer():
    s = case_state()
    for c in s["context_chunks"]:
        c["quote_choices"] = source_quote_blocks_v2(c["content"])
    d = deps(base_gateway(answer=raw_clarification(s), verify=verdict(s)), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v17", support="v17")
    generated = await generation_nodes(d, None)["generate_with_citation"](s)
    assert generated["answer"]["needs_clarification"]
    checked = await verification_nodes(d, None)["verify_support"](s)
    assert checked["answer"]["needs_clarification"] and not checked["answer"]["answer"]
    for call in d.gateway.calls:
        assert call["user"].count('"application_intent"') == 1
        for context in s["context_chunks"]:
            assert context["document_number"] in call["user"]


def test_latency_flag_keeps_explicit_rollback_versions():
    # rewrite v20 (TAX_QA_PROMPTS_WITHOUT_TEST_EXAMPLES, Báo cáo 9.123) is a separate flag: kept off here
    plain = {"_env_file": None, "tax_qa_case_resolution_enabled": True, "tax_qa_prompts_without_test_examples": False}
    assert current_prompt_versions(Settings(**plain, tax_qa_latency_optimization_enabled=True)).rewrite == "v19"
    assert current_prompt_versions(Settings(**plain, tax_qa_latency_optimization_enabled=False)).rewrite == "v18"


@pytest.mark.parametrize("count", [9, 12])
def test_optimized_fact_budget_keeps_all_justified_facts_without_weakening_provenance(count):
    s = rewrite_state()
    s["question"] += " " + " ".join(f"fact{i}" for i in range(count))
    value = rewrite_payload()
    value["conversation"]["facts"] = [{"field": "other", "quote": f"fact{i}", "source_turn_id": "u0",
        "period": "", "assertion": "reported", "replaces_fact_ids": []} for i in range(count)]
    result = bound_unit_schema(s, case_resolution=True, normalize_search_metadata=True).model_validate(value)
    assert len(result.conversation.facts) == count
    value["conversation"]["facts"][-1]["quote"] = "invented"
    # live 23/12: an invented quote no longer fails the rewrite; it is simply never saved as a fact
    result = bound_unit_schema(s, case_resolution=True, normalize_search_metadata=True).model_validate(value)
    resolved = resolve_conversation(s, result.conversation.model_dump())
    assert [f["quote"] for f in resolved["facts"]] == [f"fact{i}" for i in range(count - 1)]
    assert [i["reason"] for i in resolved["ignored_facts"]] == ["quote not in a user turn"]


def test_numbered_source_choices_keep_marker_with_real_text_and_preserve_legacy_indices():
    source = "2.\nThuế suất 15% áp dụng cho doanh nghiệp thuộc ngưỡng quy định.\n3.\nQuy định tiếp theo."
    legacy = source_quote_blocks(source)
    current = source_quote_blocks_v2(source)
    assert "2." in legacy and "3." in legacy
    assert all(quote_in_source(q, source) for q in current)
    assert current[0].startswith("2. ") and "15%" in current[0]
    assert source_quote_blocks(source) == legacy


async def test_optimized_legal_contract_keeps_user_guide_fallback_working():
    from app.modules.tax_qa.workflows.schemas import SupportResult
    s = {"question": "Cách thao tác?", "intent": "system_action", "source_type": "user_guide",
         "context_chunks": [{"label": "C1", "document_number": "GUIDE", "document_title": "Hướng dẫn",
                             "structure_path": "Bước 1", "content": "Chọn chức năng nhập hàng."}],
         "answer": {"answer": "Chọn chức năng nhập hàng. [C1]", "citations": [
             {"label": "C1", "quote": "Chọn chức năng nhập hàng."}], "caveats": []}}
    d = deps(base_gateway(verify=SupportResult(checked_claims=[1])), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v17", support="v17")
    result = await verification_nodes(d, None)["verify_support"](s)
    assert result["validation_error"] is None
    assert "support_certificate" not in result
