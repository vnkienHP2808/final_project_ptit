"""LangGraph state graph for Luồng 1 — hỏi đáp nghiệp vụ thuế (spec Hình 4.3)."""

import asyncio
import inspect
import json
import logging
import time
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from app.modules.tax_qa.domain.applicability import confirmed_company_context
from app.modules.tax_qa.domain.cit_calculation import amount_asked, cit_applies
from app.modules.tax_qa.domain.conversation_memory import completed_memory, with_failed_replies_marked
from app.modules.tax_qa.domain.products import offered_picker
from app.modules.tax_qa.workflows.nodes import TaxQADeps, make_nodes, response
from app.modules.tax_qa.workflows.nodes.period_tax import applies as period_applies
from app.modules.tax_qa.workflows.progress_details import DESCRIBERS, describe
from app.modules.tax_qa.workflows.state import TaxQAState
from app.shared.errors import JevUnavailableError
from app.shared.langsmith_tracing import flow_run
from app.shared.progress import active as progress_active
from app.shared.progress import report_stage, report_step
from app.shared.tracing import TraceContext, trace_scope

log = logging.getLogger(__name__)
MAX_ANSWER_RETRIES = 1

# The stage a streamed turn shows while each node runs (plan 2026-11-13-chat-progress-stream). Nodes left out are quick
# or do not always work (cit_calculate passes over a turn it does not apply to), so they keep the stage before them.
STAGES = {
    **dict.fromkeys(("business_data", "screen_conversation", "classify_intent", "resolve_date", "rewrite_query",
                     "bind_task_context"), "understanding"),
    "generate_conversation": "replying",
    **dict.fromkeys(("retrieve", "expand_context", "plan_cases", "retrieve_branches", "check_missing",
                     "pin_vat_rules", "prepare_retry", "repair_retrieval"), "searching"),
    **dict.fromkeys(("agent_research", "generate_with_citation"), "drafting"),
    **dict.fromkeys(("agent_check", "validate_answer", "verify_support", "verify_kept", "escalation_check"),
                    "checking"),
    "agent_revise": "revising",
    "period_tax_calculate": "searching",
}

__all__ = ["TaxQADeps", "build_tax_qa_graph", "run_tax_qa"]


def reporting(stage: str | None, node, name: str | None = None):
    """The node, telling a streamed turn its stage when it starts and, when it ends, what it did
    (plan 2026-11-14-chat-thinking-steps)."""
    if stage is None and name not in DESCRIBERS:
        return node

    async def run(state: TaxQAState):
        report_stage(stage)
        result = node(state)
        result = await result if inspect.isawaitable(result) else result
        if name is not None and progress_active():
            try:
                for line in describe(name, state, result):
                    report_step(line)
            except Exception:  # a progress line must never cost the answer
                log.warning("progress step for %s failed", name, exc_info=True)
        return result

    return run


def build_tax_qa_graph(deps: TaxQADeps, trace: TraceContext | None = None):
    nodes = make_nodes(deps, trace)
    graph = StateGraph(TaxQAState)
    agent = deps.settings.tax_qa_agent_answer_enabled  # spec 2026-10-31-agent-answer
    for name, node in nodes.items():
        graph.add_node(name, reporting(STAGES.get(name), node, name))

    def use_agent(state: TaxQAState) -> bool:
        # User-guide questions are not tax advice: they keep the old path (spec 3.1).
        return agent and state.get("source_type") != "user_guide" and state.get("intent") != "system_action"

    def pins(state: TaxQAState) -> bool:
        # A turn about an ERP product gets the passages that decide its VAT rate (spec 2026-11-02 §4).
        return bool(deps.settings.tax_qa_vat_rules_enabled and state.get("selected_products"))

    def pins_without_search(state: TaxQAState) -> bool:
        # The pinned rules alone can answer a VAT (or untyped) question about a product, so an empty search must not
        # stop it before pinning (09/11: "Bánh quy bơ" ended insufficient_evidence). Other taxes keep asking back.
        return pins(state) and state.get("tax_type") in {None, "VAT"}

    def calculates(state: TaxQAState) -> bool:
        # plan 2026-11-12: a CIT turn with a figure gets the calculator's result and its pinned passages, which can
        # answer it even when the search found nothing (the same reason pins_without_search exists).
        # Phase 2 (feedback 15/11): also an amount asked for a period with no figure yet, whose figures are asked for.
        # spec 2026-11-16: also the VAT/PIT amount of a period, computed by period_tax_calculate right after.
        return bool(deps.settings.tax_qa_cit_calculator_enabled and deps.cit_calculator is not None
                    and (cit_applies(state) or (deps.settings.tax_qa_cit_income_parts_enabled
                                                and amount_asked(state)))) or period_applies(deps, state)

    def without_search(state: TaxQAState) -> str:
        if pins_without_search(state):
            return "pin_vat_rules"
        # a question about an attached file needs no law to be answered from the file (spec §4.2)
        return "cit_calculate" if calculates(state) or state.get("attached_files") else "ask_clarification"

    def refused(state: TaxQAState) -> bool:
        # out of the assistant's domain, or a tax outside the served scope (settings.tax_qa_block_unlisted_tax)
        return state["intent"] == "out_of_scope" or bool(
            deps.settings.tax_qa_block_unlisted_tax and state.get("tax_type") == "OTHER")

    def route_intent(state: TaxQAState) -> str:
        if state.get("response"):
            return END
        if state["intent"] == "conversation":
            return "generate_conversation"
        return "out_of_scope" if refused(state) else "resolve_date"

    def route_conversation(state: TaxQAState) -> str:
        if state.get("response"):
            return END
        return "out_of_scope" if refused(state) else "resolve_date"

    def route_relevance(state: TaxQAState) -> str:
        if state.get("response"):  # retrieval failed and already produced the safe answer
            return END
        if use_agent(state):
            # The agent searches again by itself (spec §3.1), like spike 2: any passage found is a start. The unit
            # relevance retry belongs to the old answer path and would lead back into it.
            if state.get("candidates"):
                return "expand_context"
            return without_search(state)
        if state.get("request_units") and not state.get("retrieval_relevance", {}).get("passed"):
            return "prepare_retry"
        return "expand_context" if state.get("retrieval_relevance", {}).get("passed") else "ask_clarification"

    def route_generation(state: TaxQAState) -> str:
        if (state.get("request_units") and (state.get("answer") or {}).get("insufficient_context")
                and state.get("retry_count", 0) < MAX_ANSWER_RETRIES):
            return "prepare_retry"
        return END if state.get("answer") is None else "validate_answer"

    def route_after(passed: str):
        def route(state: TaxQAState) -> str:
            if state.get("validation_error") is None:
                return passed
            if trace is not None:
                trace.record("answer_validation_failure", time.perf_counter(), output_excerpt=json.dumps({
                    "next_stage": passed, "attempt": state.get("retry_count", 0),
                    "reason": state["validation_error"],
                }, ensure_ascii=False))
            if state.get("retry_count", 0) < MAX_ANSWER_RETRIES and not state.get("support_checker_failed"):
                return "prepare_retry"
            return "low_confidence"

        return route

    entry = "screen_conversation" if "screen_conversation" in nodes else "classify_intent"
    if "business_data" in nodes:
        # spec 2026-12-08-store-figures-design: the shop's own figures come from the ERP; the rest is as before.
        graph.add_edge(START, "business_data")
        graph.add_conditional_edges("business_data", lambda state: END if state.get("response") else entry,
                                    [END, entry])
    else:
        graph.add_edge(START, entry)
    if "screen_conversation" in nodes:
        # plan 2026-11-13-conversation-fast-path: clear dialogue skips the paid router; the rest is routed as before.
        graph.add_conditional_edges("screen_conversation", lambda state: "generate_conversation"
                                    if state.get("intent") == "conversation" else "classify_intent",
                                    ["generate_conversation", "classify_intent"])
    graph.add_conditional_edges(
        "classify_intent", route_intent, ["out_of_scope", "resolve_date", "generate_conversation", END]
    )
    graph.add_conditional_edges("generate_conversation", route_conversation, ["out_of_scope", "resolve_date", END])
    graph.add_conditional_edges(
        "resolve_date", lambda state: END if state.get("response") else "rewrite_query", [END, "rewrite_query"]
    )
    graph.add_edge("out_of_scope", END)
    graph.add_conditional_edges("rewrite_query", lambda state: END if state.get("response") else "bind_task_context",
                                [END, "bind_task_context"])
    graph.add_conditional_edges("bind_task_context", lambda state: END if state.get("response") else "retrieve",
                                [END, "retrieve"])
    graph.add_conditional_edges("retrieve", route_relevance,
                                ["expand_context", "pin_vat_rules", "cit_calculate", "ask_clarification",
                                 "prepare_retry", END])
    graph.add_edge("ask_clarification", END)
    def after_expand(state: TaxQAState) -> str:
        if state.get("response"):
            return END
        if not use_agent(state):
            return "plan_cases"
        if not state.get("context_chunks"):
            return without_search(state)
        return "pin_vat_rules" if pins(state) else "cit_calculate"

    graph.add_conditional_edges("expand_context", after_expand,
                                [END, "plan_cases", "pin_vat_rules", "cit_calculate", "ask_clarification"])
    # cit_calculate does nothing on a turn it does not apply to, so every agent turn passes it.
    graph.add_edge("pin_vat_rules", "cit_calculate")
    # An agent with no source to cite can only guess: ask instead (nothing found and nothing pinned).
    # A response from cit_calculate (no right to the revenue, no figure yet: feedback 15/11) ends the turn.
    graph.add_conditional_edges("cit_calculate", lambda state: END if state.get("response")
                                else "period_tax_calculate", [END, "period_tax_calculate"])
    # period_tax_calculate (spec 2026-11-16) also passes over a turn it does not apply to; a response from it (no
    # right to the company's figures) ends the turn.
    graph.add_conditional_edges("period_tax_calculate", lambda state: END if state.get("response")
                                else "agent_research" if state.get("context_chunks") or state.get("attached_files")
                                else "ask_clarification",
                                [END, "agent_research", "ask_clarification"])
    graph.add_conditional_edges("agent_research", lambda state: END if state.get("response") else "agent_check",
                                [END, "agent_check"])
    graph.add_conditional_edges(
        # A checker flag, a selected product no statement names or a statement code removed: one revision by the
        # model that holds the task.
        "agent_check", lambda state: "agent_revise" if any(
            (state.get("agent_review") or {}).get(key) for key in ("flagged", "uncovered", "dropped"))
        else "agent_respond", ["agent_revise", "agent_respond"])
    graph.add_edge("agent_revise", "agent_respond")
    graph.add_edge("agent_respond", END)
    graph.add_edge("plan_cases", "retrieve_branches")
    graph.add_edge("retrieve_branches", "check_missing")
    graph.add_conditional_edges(
        "check_missing",
        lambda state: END if state.get("response") else "generate_with_citation",
        [END, "generate_with_citation"],
    )
    graph.add_conditional_edges("generate_with_citation", route_generation, ["validate_answer", "prepare_retry", END])
    outcomes = ["prepare_retry", "low_confidence"]
    graph.add_conditional_edges("validate_answer", route_after("verify_support"), ["verify_support", *outcomes])
    graph.add_conditional_edges("verify_support", route_after("escalation_check"), ["escalation_check", *outcomes])
    graph.add_conditional_edges("prepare_retry", lambda state: "repair_retrieval" if (
        state.get("retrieval_repair_units") and not state.get("retrieval_repair_count", 0)
    ) else "generate_with_citation", ["repair_retrieval", "generate_with_citation"])
    graph.add_conditional_edges("repair_retrieval", lambda state: END if state.get("response")
                                else "generate_with_citation", ["generate_with_citation", END])
    graph.add_edge("low_confidence", "verify_kept")
    graph.add_edge("verify_kept", "escalation_check")
    graph.add_edge("escalation_check", END)
    return graph.compile()


async def run_tax_qa(
    request: dict[str, Any], deps: TaxQADeps, trace: TraceContext | None = None, *, use_jev: bool | None = None
) -> dict[str, Any]:
    """Run one question through the graph and return the response payload (see ChatResponse)."""
    trace = trace or TraceContext(flow="tax_qa", session_id=str(request.get("session_id")))
    if use_jev is not None:
        deps = replace(deps, settings=deps.settings.model_copy(update={"enable_jev": use_jev}))
    state: TaxQAState = {
        "session_id": str(request["session_id"]),
        "current_turn_id": request.get("current_turn_id") or str(uuid4()),
        "conversation_memory": dict(request.get("conversation_memory") or {}),
        "question": str(request["question"]),
        "history": with_failed_replies_marked(list(request.get("history") or [])),
        "company_context": dict(request.get("company_context") or {}),
        "on_date": request.get("on_date") or date.today(),
        "date_supplied": request.get("on_date") is not None,
        "retry_count": 0,
        "validation_error": None,
        "needs_expert": False,
        "clarification": None,
        "trace_id": trace.trace_id,
        "graph_started_at": time.perf_counter(),
    }
    state["company_context"] = confirmed_company_context(state)
    state["selected_products"] = request.get("selected_products", [])
    state["user_roles"] = list(request.get("user_roles") or [])
    state["user_id"] = request.get("user_id")  # who may confirm the turn's proposals (agent actions spec)
    state["product_candidates"] = request.get("product_candidates", [])
    state["attached_files"] = list(request.get("attached_files") or [])
    if request.get("user_memory"):
        # Found 22/11: the service sent the account memory but it never entered the state, so the agent's memory
        # block (address, notes, habits, cases) was always empty and the address was only patched in afterwards.
        state["user_memory"] = dict(request["user_memory"])
    memory_enabled = (deps.settings.tax_qa_conversation_memory_enabled or deps.settings.tax_qa_request_units_enabled
                      or deps.settings.tax_qa_case_resolution_enabled)

    def failed(**fields: Any) -> dict[str, Any]:
        # Checkpoint the turn even when it fails: its request stays owed and earlier facts carry forward, instead
        # of the next turn reading an older memory that does not know this turn happened.
        result = response(state, status="error", **fields)
        return {**result, "_conversation_state": completed_memory(state, result)} if memory_enabled else result

    graph_started = time.perf_counter()
    try:
        if deps.settings.enable_jev and deps.jev is None:
            raise JevUnavailableError("JEV guard is not configured")
        # Spring Boot waits a bounded time (spec 4.1.4); never keep spending tokens past that.
        with trace_scope(trace), flow_run(trace, "tax_qa", {"question": state["question"]}):
            final = await asyncio.wait_for(
                build_tax_qa_graph(deps, trace).ainvoke(state), timeout=deps.settings.chat_deadline_seconds
            )
    except JevUnavailableError:
        return failed(answer="Lớp quyết định JEV hiện chưa khả dụng. Vui lòng thử lại sau.",
                      error_code="jev_unavailable")
    except TimeoutError:
        return failed(
            answer="Hiện không thể hoàn tất yêu cầu vì thời gian xử lý đã vượt giới hạn. Anh/chị vui lòng thử lại sau.",
            caveats=["Quá thời gian xử lý cho phép."],
            error_code="deadline_exceeded",
        )
    finally:
        trace.record("qa_graph_total", graph_started, output_excerpt="finished")
    result = final["response"]
    # The analysis, not a word match, decides a product is needed (older path), or the agent answered on the
    # candidates as unconfirmed hints: offer the partial matches as the picker.
    if picker := offered_picker(state["product_candidates"], final, result, deps.settings.tax_qa_agent_answer_enabled):
        final = {**final, "product_resolution": picker}
        result = {**result, "product_resolution": picker}
    if final.get("business_data"):  # what a follow-up question continues ("Còn tháng 10?")
        result = {**result, "_conversation_state": {"business_data": final["business_data"]}}
    if memory_enabled:
        result = {**result, "_conversation_state": {**result.get("_conversation_state", {}),
                                                    **completed_memory(final, result)}}
        if final.get("product_resolution"):
            resolution = final["product_resolution"]
            result = {**result, "product_resolution": resolution, "_conversation_state": {
                **result["_conversation_state"], "product_resolution": resolution,
                "product_selection": {"products": final["selected_products"],
                    "explicit_selection": False, "fetched_at": datetime.now(UTC).isoformat()}}}
    return result
