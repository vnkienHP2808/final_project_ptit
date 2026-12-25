"""Evaluate the missing-fact detector alone (graph node `check_missing`) on the frozen dev contexts.

    uv run --no-sync python -m tests.eval.missing_info_eval [--tag NAME] [--refresh]

Only the detector call reaches the LLM (cheap), so this can be repeated while the prompt is tightened. It reproduces
the graph up to the node: the relevance gate on the frozen candidates, then the same context rendering and the same
justification rule as production (`justified_field`). Labels: a question should be asked back iff its golden category
is `ambiguous`; the field is hand-labelled below (the golden set has no field label).
"""

import argparse
import asyncio
import json
from pathlib import Path

from app.config import get_settings
from app.graphs.tax_qa.clarification import justified_field
from app.graphs.tax_qa.nodes import MISSING_INFO_PROMPT_VERSION, format_company, format_context, format_history
from app.graphs.tax_qa.schemas import MissingInfoResult
from app.prompts.registry import render_prompt
from app.services.llm_gateway import LLMError, LLMGateway
from app.tracing import TraceContext

ROOT = Path(__file__).parent
FROZEN = ROOT / "frozen" / "contexts_dev.json"
GOLDEN = ROOT / "golden_qa.jsonl"
RESULTS = ROOT / "results"

# Hand labels (dev): the fact whose absence changes the conclusion. Several acceptable fields where more than one fits.
EXPECTED_FIELDS: dict[str, set[str]] = {
    "gqa_045": {"purpose"},  # exception for cars used in transport, tourism, hotels, test drives
    "gqa_047": {"revenue"},  # household business: not taxed at or under 01 tỷ đồng
    "gqa_049": {"industry", "tax_period"},  # extension depends on the sector of Phụ lục I and the tax period
}


def load_gold() -> dict[str, dict]:
    return {
        json.loads(line)["id"]: json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line
    }


async def run(tag: str, refresh: bool) -> None:
    settings = get_settings()
    gateway = LLMGateway(settings)
    trace = TraceContext(flow="missing_info_eval")
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))["questions"]
    gold = load_gold()
    path = RESULTS / f"missing_info_dev{'_' + tag if tag else ''}.json"
    cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() and not refresh else {}
    for qid, f in frozen.items():
        if qid in cache:
            continue
        row = gold[qid]
        best = max((c["score"] for c in f["candidates"]), default=0.0)
        intent = f["gateway"].get("intent", {}).get("intent")
        if best < settings.relevance_threshold or intent not in {"tax_question", "accounting_question"}:
            cache[qid] = {"reached": False}
            continue
        context = [
            {
                "label": f"C{i}",
                "document_number": c["document_number"],
                "structure_path": c["structure_path"],
                "document_title": c["document_title"],
                "content": c["content"],
            }
            for i, c in enumerate(f["expanded"], start=1)
        ]
        system, user = render_prompt(
            "missing_info",
            MISSING_INFO_PROMPT_VERSION,
            on_date=row["as_of_date"],
            company_context=format_company(None),
            history=format_history([], 10),
            context=format_context(context),
            question=row["query"],
        )
        try:
            result = await gateway.structured_completion(
                "missing_info", system, user, MissingInfoResult, trace=trace, node_name="check_missing"
            )
        except LLMError as exc:
            cache[qid] = {"reached": True, "error": str(exc)[:120]}
            continue
        field = justified_field(
            result.needs_clarification,
            result.missing_field,
            result.label,
            result.branches,
            {c["label"] for c in context},
            result.conclusion_changes,
        )
        cache[qid] = {
            "reached": True,
            "raw_ask": result.needs_clarification,
            "conclusion_changes": result.conclusion_changes,
            "field": field,
            "raw_field": result.missing_field,
            "label": result.label,
            "branches": result.branches,
            "reason": result.reason,
        }
        print(qid, row["category"], "ASK" if field else "-", field or "", flush=True)
    cost = round(sum(e.estimated_cost for e in trace.events), 5)
    RESULTS.mkdir(exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    report(cache, gold, cost)


def report(cache: dict, gold: dict[str, dict], cost: float) -> None:
    reached = {q: r for q, r in cache.items() if r.get("reached") and "error" not in r}
    positives = {q for q in reached if gold[q]["category"] == "ambiguous"}
    asked = {q for q, r in reached.items() if r.get("field")}
    tp = asked & positives
    fp = asked - positives
    fn = positives - asked
    right_field = {q for q in tp if cache[q]["field"] in EXPECTED_FIELDS.get(q, set())}
    print(f"\nreached the detector: {len(reached)} questions | cost this run: {cost} USD")
    print(f"asked back: {len(asked)} | true positives {len(tp)}/{len(positives)} | false positives {len(fp)}")
    print(f"right field on true positives: {len(right_field)}/{len(tp)}")
    precision = len(tp) / len(asked) if asked else 0.0
    recall = len(tp) / len(positives) if positives else 0.0
    print(f"precision {precision:.2f} | recall {recall:.2f}")
    print("false positives:", sorted((q, gold[q]["category"], cache[q]["field"]) for q in fp))
    print("missed:", sorted(fn))
    print("asked but wrong field:", sorted((q, cache[q]["field"]) for q in tp - right_field))
    ignored = sorted(q for q, r in reached.items() if r.get("raw_ask") and not r.get("field"))
    print("detector wanted to ask but the justification rule ignored it:", ignored)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.tag, args.refresh))
