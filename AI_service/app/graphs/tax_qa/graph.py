"""LangGraph state graph for Luồng 1 — hỏi đáp nghiệp vụ thuế (spec Hình 4.3)."""

import asyncio
from datetime import date
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.graphs.tax_qa.nodes import GENERATION_FAILED_ANSWER, TaxQADeps, make_nodes, response
from app.graphs.tax_qa.state import TaxQAState
from app.tracing import TraceContext

MAX_ANSWER_RETRIES = 1

__all__ = ["TaxQADeps", "build_tax_qa_graph", "run_tax_qa"]


def build_tax_qa_graph(deps: TaxQADeps, trace: TraceContext | None = None):
    nodes = make_nodes(deps, trace)
    threshold = deps.settings.relevance_threshold
    graph = StateGraph(TaxQAState)
    for name, node in nodes.items():
        graph.add_node(name, node)

    def route_intent(state: TaxQAState) -> str:
        return "out_of_scope" if state["intent"] == "out_of_scope" else "rewrite_query"

    def route_relevance(state: TaxQAState) -> str:
        if state.get("response"):  # retrieval failed and already produced the safe answer
            return END
        best = max((c.score for c in state.get("candidates", [])), default=0.0)
        return "expand_context" if best >= threshold else "ask_clarification"

    def route_generation(state: TaxQAState) -> str:
        return END if state.get("answer") is None else "validate_answer"

    def route_validation(state: TaxQAState) -> str:
        if state.get("validation_error") is None:
            return "escalation_check"
        if state.get("retry_count", 0) < MAX_ANSWER_RETRIES:
            return "prepare_retry"
        return "low_confidence"

    graph.add_edge(START, "classify_intent")
    graph.add_conditional_edges("classify_intent", route_intent, ["out_of_scope", "rewrite_query"])
    graph.add_edge("out_of_scope", END)
    graph.add_edge("rewrite_query", "retrieve")
    graph.add_conditional_edges("retrieve", route_relevance, ["expand_context", "ask_clarification", END])
    graph.add_edge("ask_clarification", END)
    graph.add_edge("expand_context", "generate_with_citation")
    graph.add_conditional_edges("generate_with_citation", route_generation, ["validate_answer", END])
    graph.add_conditional_edges(
        "validate_answer", route_validation, ["escalation_check", "prepare_retry", "low_confidence"]
    )
    graph.add_edge("prepare_retry", "generate_with_citation")
    graph.add_edge("low_confidence", "escalation_check")
    graph.add_edge("escalation_check", END)
    return graph.compile()


async def run_tax_qa(request: dict[str, Any], deps: TaxQADeps, trace: TraceContext | None = None) -> dict[str, Any]:
    """Run one question through the graph and return the response payload (see ChatResponse)."""
    trace = trace or TraceContext(flow="tax_qa", session_id=str(request.get("session_id")))
    state: TaxQAState = {
        "session_id": str(request["session_id"]),
        "question": str(request["question"]),
        "history": list(request.get("history") or []),
        "company_context": dict(request.get("company_context") or {}),
        "on_date": request.get("on_date") or date.today(),
        "retry_count": 0,
        "validation_error": None,
        "needs_expert": False,
        "clarification": None,
        "trace_id": trace.trace_id,
    }
    try:
        # Spring Boot waits a bounded time (spec 4.1.4); never keep spending tokens past that.
        final = await asyncio.wait_for(
            build_tax_qa_graph(deps, trace).ainvoke(state), timeout=deps.settings.chat_deadline_seconds
        )
    except TimeoutError:
        return response(state, answer=GENERATION_FAILED_ANSWER, caveats=["Quá thời gian xử lý cho phép."])
    return final["response"]
