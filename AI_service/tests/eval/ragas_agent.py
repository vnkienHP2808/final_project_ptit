"""Four RAGAS metrics for the agent flow on golden_qa (plan docs/plans/2026-12-06-ragas-agent-golden.md).

    python -m tests.eval.ragas_agent --file tests/eval/golden_v2.jsonl --run DIR --budget 0.5

Reads the `<id>.json` files of scripts/run_multiturn_chat.py. Only answered turns with citations are judged (as
in Bảng 3.7); the others are counted by status. Faithfulness and answer relevancy reuse ragas_judge.judge_one unchanged
(same prompts as Bảng 3.7, but another judge: gemini-2.5-pro left OpenRouter, so the two tables are not comparable);
context precision/recall use the passages the agent held, rebuilt from traces. A turn whose context cannot be rebuilt
for certain keeps its faithfulness/relevancy and is left out of the context metrics (`context_incomplete`).
Resumable: question ids already in ragas_agent.json are skipped; stops once --budget USD is spent.

--dated-judge: faithfulness by ragas_judge_dated (the judge is told the asking date, the question and each passage's
validity); written to ragas_agent_dated*.json beside the old scores, which stay the baseline. Context precision and
recall do not change with it, so they are copied from ragas_agent.json when that file has the question.
"""

import argparse
import asyncio
import json
from collections import Counter
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.services.embedding import EmbeddingService
from app.services.llm_gateway import LLMGateway, ModelRoute
from app.tracing import TraceContext
from tests.eval.agent_contexts import context_refs, resolve_texts
from tests.eval.golden_agent_scenarios import load_rows
from tests.eval.ragas_context import judge_context
from tests.eval.ragas_judge import judge_one
from tests.eval.ragas_judge_dated import judge_one_dated
from tests.eval.retrieval_metrics import bootstrap_ci
from tests.eval.saved_ragas import JUDGE_MODEL

METRICS = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")


def classify(saved: dict | None) -> str:
    if not saved or not saved.get("complete") or not saved.get("turns"):
        return "infra_error"
    response = saved["turns"][0].get("response") or {}
    if response.get("status") != "answered" or not response.get("citations"):
        return "not_answered"
    return "scorable"


def _stats(values: list[float]) -> dict:
    if not values:  # bootstrap_ci returns (0, 0, 0) for an empty sample; that is not a score of 0
        return {"n": 0, "mean": None, "ci95": None}
    mean, low, high = bootstrap_ci(values)
    return {"n": len(values), "mean": round(mean, 3), "ci95": [round(low, 3), round(high, 3)]}


def _block(rows: list[dict]) -> dict:
    block = {"n_judged": len(rows),
             "context_incomplete": sum(r["context_incomplete"] for r in rows),
             "with_web_sources": sum(r["with_web_sources"] for r in rows),
             "judge_cost_usd": round(sum(r["cost_usd"] for r in rows), 3)}
    for metric in METRICS:
        block[metric] = _stats([r[metric] for r in rows if r[metric] is not None])
    return block


def summarize(judged: list[dict], statuses: list[dict]) -> dict:
    status_counts: dict[str, Counter] = {}
    for s in statuses:
        status_counts.setdefault(s["category"], Counter())[s["status"]] += 1
    return {
        "all": _block(judged),
        "by_category": {c: _block([r for r in judged if r["category"] == c])
                        for c in sorted({r["category"] for r in judged})},
        "by_split": {s: _block([r for r in judged if r["split"] == s]) for s in sorted({r["split"] for r in judged})},
        "statuses": {c: dict(v) for c, v in sorted(status_counts.items())},
    }


def _load(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


CONTEXT_KEYS = ("context_precision", "context_recall", "n_context", "context_incomplete")


async def judge_turn(gateway, embedder, row: dict, response: dict, turn: dict, *, dated: bool = False,
                     known_context: dict | None = None) -> dict:
    outcome = {"model": "agent", "question_id": row["id"], "answer": response["answer"],
               "citations": response["citations"]}
    as_of = date.fromisoformat(row["as_of_date"])
    if dated:
        base = await judge_one_dated(gateway, embedder, outcome, row["query"], as_of)
    else:
        base = await judge_one(gateway, embedder, outcome, row["query"])
    if known_context is not None:
        return {**base, **{k: known_context[k] for k in CONTEXT_KEYS}, "context_reused": True,
                "category": row["category"], "split": row["split"],
                "with_web_sources": bool(response.get("web_sources")), "cost_usd": base["cost_usd"]}
    refs, complete = context_refs(turn)
    texts = await resolve_texts(refs, as_of) if complete else []
    context: dict = {"context_precision": None, "context_recall": None}
    extra_cost = 0.0
    if complete and texts and all(t is not None for t in texts):
        trace = TraceContext(flow="ragas_agent")
        context = await judge_context(gateway, row["query"], row["reference_answer"], texts, trace)
        extra_cost = sum(e.estimated_cost for e in trace.events)
    else:
        complete = False
    return {
        **base,
        **context,
        "category": row["category"],
        "split": row["split"],
        "n_context": len(refs),
        "context_incomplete": not complete,
        "with_web_sources": bool(response.get("web_sources")),
        "cost_usd": round(base["cost_usd"] + extra_cost, 5),
    }


async def main_async(args) -> None:
    run = Path(args.run)
    stem = "ragas_agent_dated" if args.dated_judge else "ragas_agent"
    store, scores = run / f"{stem}.json", run / f"{stem}_scores.json"
    old_store = run / "ragas_agent.json"
    known = {}
    if args.dated_judge and old_store.exists():
        known = {j["question_id"]: j for j in json.loads(old_store.read_text(encoding="utf-8"))["judged"]
                 if all(k in j for k in CONTEXT_KEYS)}
    rows = load_rows(args.file)
    if args.ids:
        wanted = set(args.ids.split(","))
        rows = [r for r in rows if r["id"] in wanted]
    judged = json.loads(store.read_text(encoding="utf-8"))["judged"] if store.exists() else []
    done = {j["question_id"] for j in judged}
    settings = get_settings()
    gateway = LLMGateway(settings)
    gateway.routes["judge"] = ModelRoute(args.judge, None, 90)
    embedder = EmbeddingService(settings)
    spent = sum(j["cost_usd"] for j in judged)
    statuses, infra = [], []
    for row in rows:
        saved = _load(run / f"{row['id']}.json")
        kind = classify(saved)
        status = saved["turns"][0]["response"].get("status") if kind != "infra_error" else "infra_error"
        statuses.append({"question_id": row["id"], "category": row["category"], "status": status, "kind": kind})
        if kind == "infra_error":
            infra.append(row["id"])
        if kind != "scorable" or row["id"] in done or args.score_only:
            continue
        if spent > args.budget:
            print(f"budget {args.budget} USD reached, stopping")
            break
        turn = saved["turns"][0]
        try:
            result = await judge_turn(gateway, embedder, row, turn["response"], turn, dated=args.dated_judge,
                                      known_context=known.get(row["id"]))
        except Exception as exc:  # keep judging the remaining answers; a rerun picks this one up
            print(f"{row['id']}: judge failed {exc!r}"[:200])
            continue
        spent += result["cost_usd"]
        judged.append(result)
        store.write_text(json.dumps({"run_at": date.today().isoformat(), "judge": args.judge, "judged": judged},
                                    ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{row['id']} faith={result['faithfulness']} rel={result['answer_relevancy']:.2f} "
              f"prec={result['context_precision']} rec={result['context_recall']}")
    report = {**summarize(judged, statuses), "infra_error": infra, "judge": args.judge}
    scores.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report["all"], ensure_ascii=False, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, help="folder with the <id>.json answer files")
    parser.add_argument("--judge", default=JUDGE_MODEL)
    parser.add_argument("--file", type=Path, default=Path(__file__).with_name("golden_v2.jsonl"))
    parser.add_argument("--budget", type=float, default=0.5)
    parser.add_argument("--ids", default="", help="comma-separated golden ids; default all")
    parser.add_argument("--score-only", action="store_true", help="no judge calls, rebuild the summary")
    parser.add_argument("--dated-judge", action="store_true",
                        help="faithfulness by ragas_judge_dated, written to ragas_agent_dated*.json")
    asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    main()
