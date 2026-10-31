"""Case planning (spec 2026-10-30-case-planning): before answering, list the cases the sources treat differently."""

import asyncio
import json
import time
from typing import Any

from pydantic import ValidationError

from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.workflows.case_plan import bound_case_plan, plan_dict, quote_contexts
from app.modules.tax_qa.workflows.nodes.common import (
    conversation_context,
    format_context,
    format_request_company,
)
from app.modules.tax_qa.workflows.state import TaxQAState
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError
from app.shared.tracing import TraceContext


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings
    versions = deps.prompts or PromptVersions()

    def enabled(state: TaxQAState) -> bool:
        return (settings.tax_qa_case_planning_enabled and versions.answer == "v19"
                and bool(state.get("request_units")) and bool(state.get("context_chunks"))
                and state.get("source_type", "legal") != "user_guide" and state.get("intent") != "system_action")

    def record(node: str, payload: dict) -> None:
        if trace is not None:
            trace.record(node, time.perf_counter(), prompt_version="v1",
                         output_excerpt=json.dumps(payload, ensure_ascii=False))

    async def plan_cases(state: TaxQAState) -> dict[str, Any]:
        if not enabled(state):
            return {"case_plan": None}
        # The planning call is paid before the answer exists: it must not eat the budget of a turn already slow.
        started, remaining = state.get("graph_started_at"), None
        if started is not None:
            remaining = settings.tax_qa_case_planning_retrieval_cutoff_s - (time.perf_counter() - started)
            if remaining <= 0:
                record("case_plan_unavailable", {"reason": "time_budget"})
                return {"case_plan": None}
        contexts = quote_contexts(state["context_chunks"], versions.rewrite)
        numbered = [{**c, "content": "\n".join(f"[Q{i}] {s}" for i, s in enumerate(c["quote_choices"], 1))}
                    for c in contexts]
        units = [{"unit_id": u["unit_id"], "request_quote": u["request_quote"], "tax_type": u.get("tax_type")}
                 for u in state["request_units"]]
        system, user = render_prompt("case_plan", "v1", question=state["question"],
                                     units=json.dumps(units, ensure_ascii=False),
                                     company_context=format_request_company(state),
                                     context=format_context(numbered))
        user += conversation_context(state, compact=True)  # follow-up turns: facts that rule a case out (§3.5)
        try:
            result = await asyncio.wait_for(deps.gateway.structured_completion(
                "case_plan", system, user, bound_case_plan(state, contexts),
                trace=trace, node_name="plan_cases", prompt_version="v1"), timeout=remaining)
        except TimeoutError:
            record("case_plan_unavailable", {"reason": "timeout"})
            return {"case_plan": None}
        except (LLMError, ValidationError) as exc:
            # A plan only adds constraints; without one the turn runs exactly as with the flag off (§6.2).
            record("case_plan_unavailable", {"error": type(exc).__name__})
            return {"case_plan": None}
        plan = plan_dict(result, contexts)
        proposed = sum(len(u.branches) + sum(r.applies for r in u.related) for u in result.units)
        record("case_plan", {
            # What the model weighed, and how many proposals the caps or a repeated rule left out.
            "related_checks": [[u.unit_id, r.tax_type, r.applies] for u in result.units for r in u.related],
            "left_out": proposed - sum(len(u["branches"]) for u in (plan or {}).get("units", [])),
            "units": [{"unit_id": u["unit_id"], "branches": [
                {"id": b["id"], "relation": b["relation"], "case": b["case"][:80],
                 "source": b["source"] and {"label": b["source"]["label"],
                                            "quote_index": b["source"]["quote_index"]},
                 "search": b["search"]} for b in u["branches"]]} for u in (plan or {}).get("units", [])]})
        return {"case_plan": plan}

    return {"plan_cases": plan_cases}
