"""Evaluate the missing-fact detector on the drafted question PAIRS (ambiguous / complete), full retrieval chain.

    uv run --no-sync python -m tests.eval.missing_info_pairs_eval [--model google/gemini-2.5-flash] [--tag NAME]

Per question: intent -> query rewrite (v2) -> hybrid search (embedder) -> [embedder released] -> reranker -> context
expansion -> detector (+ the production justification rule). Positives are the "ambiguous" questions (should ask back),
negatives are their "complete" twins (should answer). The two retrieval stages run one after the other in one process
and the embedding model is released in between, because both models together do not fit in the dev machine's RAM.

The pair file is a DRAFT unless `reviewed` is true: numbers on unreviewed rows are preliminary.
"""

import argparse
import asyncio
import gc
import json
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.db import get_session_factory
from app.graphs.tax_qa.clarification import justified_field
from app.graphs.tax_qa.nodes import (
    MISSING_INFO_PROMPT_VERSION,
    TaxQADeps,
    format_company,
    format_context,
    format_history,
    make_nodes,
)
from app.graphs.tax_qa.schemas import MissingInfoResult
from app.prompts.registry import render_prompt
from app.services.embedding import EmbeddingService
from app.services.llm_gateway import LLMError, LLMGateway, ModelRoute
from app.services.reranker import get_reranker
from app.services.retrieval import RetrievalService
from app.tracing import TraceContext

HERE = Path(__file__).parent
PAIRS = HERE / "ambiguous_pairs_candidates.jsonl"
RESULTS = HERE / "results"
# Pairs judged usable on a first read (clear missing fact, branches really differ). Remove once all rows are reviewed.
SCREENED = {"amb_02", "amb_06", "amb_07", "amb_08", "amb_10", "amb_12", "amb_14"}


def load_pairs() -> list[dict]:
    return [json.loads(line) for line in PAIRS.read_text(encoding="utf-8").splitlines() if line.strip()]


async def run(model: str, tag: str) -> None:
    settings = get_settings()
    gateway = LLMGateway(settings)
    gateway.routes["missing_info"] = ModelRoute(model, settings.model_fallback_lite, 90, 8000)
    trace = TraceContext(flow="missing_info_pairs")
    items = []
    for pair in load_pairs():
        items.append((f"{pair['id']}:amb", pair, pair["ambiguous_query"]))
        items.append((f"{pair['id']}:full", pair, pair["complete_query"]))

    # stage A: intent, rewrite, vector + full-text search (embedder in memory)
    embedder = EmbeddingService(settings)
    search = RetrievalService(get_session_factory(), embedder, None, settings)
    states: dict[str, dict] = {}
    for key, pair, query in items:
        nodes = make_nodes(TaxQADeps(gateway=gateway, retrieval=search, settings=settings), trace)  # type: ignore[arg-type]
        state: dict = {
            "question": query,
            "history": [],
            "company_context": {},
            "on_date": date.fromisoformat(pair["as_of_date"]),
        }
        state.update(await nodes["classify_intent"](state))
        state.update(await nodes["rewrite_query"](state))
        tax_types = [state["tax_type"]] if state.get("tax_type") and state.get("source_type") == "legal" else None
        state["fused"] = await search.hybrid_search(
            state["rewritten_query"], state.get("keywords", []), tax_types=tax_types, on_date=state["on_date"]
        )
        states[key] = state
        print("A", key, state.get("intent"), len(state["fused"]), flush=True)
    del search, embedder
    gc.collect()

    # stage B: reranker + expansion + detector
    ranker = RetrievalService(get_session_factory(), None, get_reranker(settings), settings)
    rows = {}
    for key, pair, query in items:
        state = states[key]
        ranked = await ranker.rerank(state["rewritten_query"], state["fused"])
        gate = max((c.score for c in ranked), default=0.0)
        if gate < settings.relevance_threshold or state.get("intent") not in {"tax_question", "accounting_question"}:
            rows[key] = {"reached": False, "gate": round(gate, 2), "intent": state.get("intent")}
            continue
        expanded = await ranker.expand_context(ranked, settings.max_context_tokens)
        context = [
            {
                "label": f"C{i}",
                "document_number": c.document_number,
                "structure_path": c.structure_path,
                "document_title": c.document_title,
                "content": c.content,
            }
            for i, c in enumerate(expanded, start=1)
        ]
        system, user = render_prompt(
            "missing_info",
            MISSING_INFO_PROMPT_VERSION,
            on_date=pair["as_of_date"],
            company_context=format_company(None),
            history=format_history([], 10),
            context=format_context(context),
            question=query,
        )
        try:
            result = await gateway.structured_completion(
                "missing_info", system, user, MissingInfoResult, trace=trace, node_name="check_missing"
            )
        except LLMError as exc:
            rows[key] = {"reached": True, "error": str(exc)[:100]}
            continue
        field = justified_field(
            result.needs_clarification,
            result.missing_field,
            result.label,
            result.branches,
            {c["label"] for c in context},
            result.conclusion_changes,
        )
        got_source = pair["expected_doc"] in {c["document_number"] for c in context}
        rows[key] = {
            "reached": True,
            "gate": round(gate, 2),
            "raw_ask": result.needs_clarification,
            "field": field,
            "raw_field": result.missing_field,
            "branches": result.branches,
            "source_in_context": got_source,
        }
        print("B", key, "ASK" if field else "-", field or "", "| source in context:", got_source, flush=True)
    cost = round(sum(e.estimated_cost for e in trace.events), 5)
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"missing_info_pairs{'_' + tag if tag else ''}.json"
    out.write_text(
        json.dumps({"model": model, "cost": cost, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    report(rows, cost, model)


def report(rows: dict, cost: float, model: str) -> None:
    pairs = {p["id"]: p for p in load_pairs()}
    print(f"\nmodel {model} | cost {cost} USD")
    for name, ids in (("ALL (unreviewed)", set(pairs)), ("SCREENED", SCREENED & set(pairs))):
        amb = [rows.get(f"{i}:amb", {}) for i in sorted(ids)]
        full = [rows.get(f"{i}:full", {}) for i in sorted(ids)]
        asked_amb = [i for i in sorted(ids) if rows.get(f"{i}:amb", {}).get("field")]
        asked_full = [i for i in sorted(ids) if rows.get(f"{i}:full", {}).get("field")]
        right = [i for i in asked_amb if rows[f"{i}:amb"]["field"] == pairs[i]["missing_field"]]
        tp, fp = len(asked_amb), len(asked_full)
        precision = tp / (tp + fp) if tp + fp else 0.0
        print(
            f"{name}: pairs {len(ids)} | ambiguous reached {sum(bool(r.get('reached')) for r in amb)}, "
            f"complete reached {sum(bool(r.get('reached')) for r in full)}"
        )
        print(
            f"   recall {tp}/{len(ids)} = {tp / len(ids):.2f} | false positives on twins {fp} "
            f"| precision {precision:.2f} "
            f"| right field {len(right)}/{tp}"
        )
        print("   asked on twins (wrong):", asked_full)
        print("   not asked on ambiguous:", [i for i in sorted(ids) if i not in asked_amb])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="google/gemini-2.5-flash")
    parser.add_argument("--tag", default="")
    args = parser.parse_args()
    asyncio.run(run(args.model, args.tag))
