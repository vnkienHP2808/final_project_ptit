"""Compare candidate answer models on the whole dev split (full tax Q&A graph, answer model swapped only).

    uv run --no-sync python -m tests.eval.compare_generators [--models a,b,c] [--budget 3.0]

Resumable: finished (model, question) pairs in `results/compare_generators_dev.json` are skipped. Stops a model when
the spent cost passes `--budget` (USD, per model). Scoring is done by `score_outcomes` from the stored answers, so it
can be re-run for free; RAGAS judging reads the same file later.
"""

import argparse
import asyncio
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path
from statistics import fmean

from app.config import get_settings
from app.db import get_session_factory
from app.graphs.tax_qa.nodes import OUT_OF_SCOPE_ANSWER
from app.services.embedding import EmbeddingService
from app.services.retrieval import RetrievalService
from tests.eval.retrieval_eval import gold_articles
from tests.eval.retrieval_metrics import bootstrap_ci
from tests.eval.smoke_generators import CANDIDATES, Outcome, run_one

HERE = Path(__file__).parent
OUT = HERE / "results" / "compare_generators_dev.json"


def load_rows(split: str = "dev") -> list[dict]:
    rows = [json.loads(x) for x in (HERE / "golden_qa.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if r["split"] == split]


def load_done() -> list[dict]:
    return json.loads(OUT.read_text(encoding="utf-8"))["outcomes"] if OUT.exists() else []


def save(outcomes: list[dict]) -> None:
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(
        json.dumps({"run_at": date.today().isoformat(), "outcomes": outcomes}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )


async def run_model(
    model: str, rows: list[dict], retrieval: RetrievalService, store: list[dict], budget: float
) -> None:
    done = {o["question_id"] for o in store if o["model"] == model}
    spent = sum(o["cost_usd"] for o in store if o["model"] == model)
    for row in rows:
        if row["id"] in done:
            continue
        if spent > budget:
            print(f"{model}: budget {budget} USD reached, stopping")
            return
        try:
            outcome = await run_one(model, row, retrieval)
        except Exception as exc:  # keep the comparison going
            outcome = Outcome(model, row["id"], row["category"], False, 0, 0, 0, 0, 0, error=repr(exc)[:300])
        spent += outcome.cost_usd
        store.append(asdict(outcome))
        save(store)
        print(f"{model.split('/')[1]:18} {row['id']} ok={outcome.ok} {outcome.latency_s}s ${outcome.cost_usd}")


def is_refusal(o: dict) -> bool:
    if o["answer"] == OUT_OF_SCOPE_ANSWER:  # the intent step declined before retrieval
        return True
    return not o["n_citations"] and (o["clarification"] or (o["confidence"] or 0) <= 0.3)


def ci(values: list[float]) -> str:
    mean, low, high = bootstrap_ci(values)
    return f"{mean:.2f} [{low:.2f}–{high:.2f}]"


async def score_outcomes(outcomes: list[dict], rows: list[dict]) -> dict[str, dict]:
    by_id = {r["id"]: r for r in rows}
    gold = await gold_articles([c for r in rows for c in r["source_chunk_ids"]])
    report: dict[str, dict] = {}
    for model in sorted({o["model"] for o in outcomes}):
        mine = [o for o in outcomes if o["model"] == model]
        doc_hit, art_hit, all_docs, refused, quote_ok, quote_n, lat, cost = [], [], [], [], [], 0, [], []
        failed = sum(not o["ok"] and not by_id[o["question_id"]]["must_refuse"] for o in mine)
        for o in mine:
            row = by_id[o["question_id"]]
            lat.append(o["latency_s"])
            cost.append(o["cost_usd"])
            cited_docs = {c["document_number"] for c in o["citations"]}
            quote_ok.append(o["quotes_verbatim"])
            quote_n += o["n_citations"]
            if row["must_refuse"] or row["needs_clarification"]:
                refused.append(float(is_refusal(o)))
                continue
            gold_docs = {row["expected_doc"], *row["secondary_docs"]}
            gold_art = {f"{d}|{a}" for cid in row["source_chunk_ids"] if (g := gold.get(cid)) for d, a in [g]}
            doc_hit.append(float(row["expected_doc"] in cited_docs))
            all_docs.append(float(gold_docs <= cited_docs))
            cited_art = {f"{c['document_number']}|{c['structure_path'].split(' > ')[0]}" for c in o["citations"]}
            art_hit.append(float(bool(gold_art & cited_art)))
        report[model] = {
            "n": len(mine),
            "failed_generation": failed,
            "cites_expected_doc": ci(doc_hit),
            "cites_expected_article": ci(art_hit),
            "cites_all_source_docs": ci(all_docs),
            "refused_or_clarified_when_expected": ci(refused),
            "n_refusal_cases": len(refused),
            "quotes_verbatim": f"{sum(quote_ok)}/{quote_n}",
            "latency_mean_s": round(fmean(lat), 1),
            "latency_max_s": max(lat),
            "cost_mean_usd": round(fmean(cost), 4),
            "cost_total_usd": round(sum(cost), 3),
        }
    return report


async def main_async(models: list[str], budget: float, score_only: bool, split: str) -> None:
    global OUT
    if split != "dev":
        OUT = HERE / "results" / f"compare_generators_{split}.json"
    rows = load_rows(split)
    store = load_done()
    if not score_only:
        settings = get_settings()
        retrieval = RetrievalService(get_session_factory(), EmbeddingService(settings), None, settings)
        await asyncio.gather(*(run_model(m, rows, retrieval, store, budget) for m in models))
    report = await score_outcomes(store, rows)
    (HERE / "results" / f"compare_generators_{split}_scores.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", default=",".join(CANDIDATES))
    parser.add_argument("--budget", type=float, default=3.0)
    parser.add_argument("--score-only", action="store_true")
    parser.add_argument("--split", default="dev", choices=["dev", "test"])
    args = parser.parse_args()
    asyncio.run(
        main_async([m.strip() for m in args.models.split(",") if m.strip()], args.budget, args.score_only, args.split)
    )


if __name__ == "__main__":
    main()
