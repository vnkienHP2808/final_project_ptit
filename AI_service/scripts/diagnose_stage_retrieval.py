"""Stage 2 of the stage diagnosis (30/10): retrieval only, on the request units a paid run already stored.

PAID but small: JEV rerank only (about 0.001 USD per unit), no answer or checker model. With
TAX_QA_CASE_PLANNING_ENABLED=true it also runs plan_cases (one model_rewrite call) and the branch search.
The units are frozen from the run's own trace, so a retrieval change is measured apart from rewrite variance.
Reports, per gold element, whether a gold chunk reached the final context."""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path

from app.bootstrap import get_jev_guard, get_retrieval_service
from app.config import get_settings
from app.infrastructure.llm.gateway import LLMGateway
from app.infrastructure.persistence.database import get_engine
from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.shared.tracing import TraceContext

RUNS = Path("docs/verification/PER_PART_REFUSALS13_20261030")


def frozen_state(run: dict) -> dict:
    turn = run["turns"][0]
    events = {e["node"]: e for e in turn["traces"]}
    units = [json.loads(e["output_excerpt"]) for e in turn["traces"] if e["node"] == "request_unit"]
    resolution = json.loads(events["conversation_resolution"]["output_excerpt"])
    return {"question": turn["request"]["question"], "current_turn_id": "u1", "on_date": date(2026, 10, 26),
            "company_context": turn["request"]["company_context"], "source_type": "legal", "history": [],
            "request_units": units, "tax_type": resolution.get("tax_type"), "retry_count": 0}


def stored_context(run: dict) -> list[str]:
    """The context the stored run used, its first pass (a retrieval repair appends a second listing)."""
    seen = []
    for e in run["turns"][0]["traces"]:
        if e["node"] == "retrieval_context_chunk":
            chunk = json.loads(e["output_excerpt"])
            if chunk["label"] == "C1" and seen:
                break
            seen.append(f"{chunk['document_number']} | {chunk['structure_path']} |")
    return seen


def score(gold: list[dict], context: list[str]) -> list[dict]:
    return [{"element": g["element"], "found": any(c.startswith(r) for r in g["refs"] for c in context)}
            for g in gold]


async def main(args) -> None:
    gold = json.loads(args.gold.read_text(encoding="utf-8"))["questions"]
    settings = get_settings()
    deps = TaxQADeps(LLMGateway(settings), get_retrieval_service(), settings, jev=get_jev_guard())
    rows, usd = [], 0.0
    planned = settings.tax_qa_case_planning_enabled
    for qid in args.ids:
        run = json.loads((RUNS / f"retail_{qid}_{args.suffix}.json").read_text(encoding="utf-8"))
        state, trace = frozen_state(run), TraceContext(flow="stage_retrieval")
        nodes = make_nodes(deps, trace)
        state.update(await nodes["retrieve"](state))
        state.update(await nodes["expand_context"](state))
        if settings.tax_qa_case_planning_enabled:
            # Paid when on: one cheap planning call plus a bounded branch search (spec case-planning §6.5 step 1).
            state.update(await nodes["plan_cases"](state))
            state.update(await nodes["retrieve_branches"](state))
        context = [f"{c['document_number']} | {c['structure_path']} |" for c in state.get("context_chunks", [])]
        cost = sum(e.estimated_cost for e in trace.events)
        usd += cost
        rows.append({"id": qid, "before": score(gold.get(qid, []), stored_context(run)),
                     "after": score(gold.get(qid, []), context), "usd": round(cost, 6),
                     "context": context, "case_plan": state.get("case_plan"),
                     # Why a question got no plan (empty list, failed schema, time budget) shows only in these.
                     "plan_trace": [{"node": e.node_name, "output": e.output_excerpt} for e in trace.events
                                    if "plan" in e.node_name or "branch" in e.node_name]})
        print(qid, [(s["element"][:30], s["found"]) for s in rows[-1]["after"]], f"usd={cost:.5f}", flush=True)
    if planned and rows and not any(r["case_plan"] for r in rows):
        # plan_cases returns no plan unless the answer prompt is v19, so a missing flag shows as "no change".
        print("WARNING: case planning was inert: no question got a case plan, so the 'after' column is plain "
              "retrieval. plan_cases needs the answer prompt v19: TAX_QA_PER_PART_DECISION_ENABLED, "
              "TAX_QA_LATENCY_OPTIMIZATION_ENABLED and TAX_QA_CASE_RESOLUTION_ENABLED must also be on "
              "(or the planner found no differing cases, or failed: see the case_plan_unavailable trace).",
              flush=True)
    out = {"settings": {"rerank_top_k": settings.rerank_top_k, "max_context_tokens": settings.max_context_tokens},
           "usd": round(usd, 6), "rows": rows}
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    await get_engine().dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="+")
    parser.add_argument("--suffix", default="g23")
    parser.add_argument("--gold", type=Path, default=Path("docs/verification/STAGE_DIAG_20261030/gold.json"))
    parser.add_argument("--out", type=Path, required=True)
    asyncio.run(main(parser.parse_args()))
