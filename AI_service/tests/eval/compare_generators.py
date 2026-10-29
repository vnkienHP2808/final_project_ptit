"""Compare candidate answer models on the whole dev split (full tax Q&A graph, answer model swapped only).

    uv run --no-sync python -m tests.eval.compare_generators [--models a,b,c] [--budget 3.0]

Resumable: finished (model, question) pairs in `results/compare_generators_dev.json` are skipped. Stops a model when
the spent cost passes `--budget` (USD, per model). Scoring is done by `score_outcomes` from the stored answers, so it
can be re-run for free; RAGAS judging reads the same file later.
"""

import argparse
import asyncio
import hashlib
import json
import math
from dataclasses import asdict
from datetime import date
from pathlib import Path
from statistics import fmean

from app.config import get_settings
from app.db import get_session_factory
from app.graphs.tax_qa import nodes
from app.graphs.tax_qa.nodes import OUT_OF_SCOPE_ANSWER
from app.services.embedding import EmbeddingService
from app.services.reranker import get_reranker
from app.services.retrieval import RetrievalService
from tests.eval.corpus_snapshot import corpus_snapshot
from tests.eval.manifest import replay_manifest, require_same_manifest
from tests.eval.reference_policy import prepare_policy
from tests.eval.retrieval_eval import gold_articles
from tests.eval.retrieval_metrics import bootstrap_ci, coverage_at_k, reciprocal_rank
from tests.eval.smoke_generators import CANDIDATES, Outcome, run_one

HERE = Path(__file__).parent
OUT = HERE / "results" / "compare_generators_dev.json"
RUN_MANIFEST: dict | None = None


def load_rows(split: str = "dev") -> list[dict]:
    rows = [json.loads(x) for x in (HERE / "golden_qa.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return rows if split == "all" else [r for r in rows if r["split"] == split]


def load_done() -> list[dict]:
    return json.loads(OUT.read_text(encoding="utf-8"))["outcomes"] if OUT.exists() else []


def save(outcomes: list[dict]) -> None:
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(
        json.dumps(
            {"run_at": date.today().isoformat(), "manifest": RUN_MANIFEST, "outcomes": outcomes},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )


async def run_model(
    model: str, rows: list[dict], retrieval: RetrievalService, store: list[dict], budget: float, use_jev: bool = False
) -> str | None:
    done = {o["question_id"] for o in store if o["model"] == model}
    spent = sum(o["cost_usd"] for o in store if o["model"] == model)
    for row in rows:
        if row["id"] in done:
            continue
        if spent >= budget:
            print(f"{model}: budget {budget} USD reached, stopping")
            return "budget_before_next_question"
        try:
            outcome = await run_one(model, row, retrieval, use_jev=use_jev)
        except Exception as exc:  # keep the comparison going
            outcome = Outcome(
                model,
                row["id"],
                row["category"],
                False,
                0,
                0,
                0,
                0,
                0,
                error=type(exc).__name__,
                evaluation_mode="jev" if use_jev else "baseline",
                cost_incomplete=True,
                retrieval_recorded=True,
            )
        spent += outcome.cost_usd
        store.append(asdict(outcome))
        save(store)
        print(f"{model.split('/')[1]:18} {row['id']} ok={outcome.ok} {outcome.latency_s}s ${outcome.cost_usd}")
        if outcome.cost_incomplete:
            return "unknown_cost; investigate before more calls"
        if outcome.error in {"jev_unavailable", "answer_unavailable", "retrieval_unavailable"}:
            return "provider_unavailable; preserve the failure and stop"
    return None


def is_refusal(o: dict) -> bool:
    if o["answer"] == OUT_OF_SCOPE_ANSWER:  # the intent step declined before retrieval
        return True
    if o.get("status") in {"needs_clarification", "insufficient_evidence", "out_of_scope"}:
        return True
    return not o["n_citations"] and (o["clarification"] or (o["confidence"] or 0) <= 0.3)


def ci(values: list[float]) -> str:
    mean, low, high = bootstrap_ci(values)
    return f"{mean:.2f} [{low:.2f}–{high:.2f}]"


async def score_outcomes(
    outcomes: list[dict], rows: list[dict], reference_policy: dict | None = None
) -> dict[str, dict]:
    by_id = {r["id"]: r for r in rows}
    gold = await gold_articles([c for r in rows for c in r["source_chunk_ids"]])
    report: dict[str, dict] = {}
    for model in sorted({o["model"] for o in outcomes}):
        mine = [o for o in outcomes if o["model"] == model]
        doc_hit, art_hit, all_docs, refused, quote_ok, quote_n, lat, cost = [], [], [], [], [], 0, [], []
        clarified = []
        retrieval_articles, retrieval_chunks, retrieval_mrr = [], [], []
        applicable_articles, applicable_chunks, applicable_mrr, applicable_docs = [], [], [], []
        failed = sum(not o["ok"] and not by_id[o["question_id"]]["must_refuse"] for o in mine)
        for o in mine:
            row = by_id[o["question_id"]]
            lat.append(o["latency_s"])
            cost.append(o["cost_usd"])
            cited_docs = {c["document_number"] for c in o["citations"]}
            quote_ok.append(o["quotes_verbatim"])
            quote_n += o["n_citations"]
            if row["needs_clarification"]:
                # a question that lacks a key fact must be asked back, not merely refused
                clarified.append(
                    float(o.get("status") == "needs_clarification" or (not o.get("status") and o["clarification"]))
                )
            if row["must_refuse"] or row["needs_clarification"]:
                refused.append(float(is_refusal(o)))
                continue
            gold_docs = {row["expected_doc"], *row["secondary_docs"]}
            scope = reference_policy["questions"][row["id"]] if reference_policy else None
            if scope:
                applicable_docs.append(float(set(scope["required_documents"]) <= cited_docs))
            gold_art = {f"{d}|{a}" for cid in row["source_chunk_ids"] if (g := gold.get(cid)) for d, a in [g]}
            if o.get("retrieval_recorded"):
                ranked = o.get("retrieval", {}).get("candidates", [])[:5]
                ranked_art = [f"{c['document_number']}|{c['structure_path'].split(' > ')[0]}" for c in ranked]
                ranked_ids = [c["chunk_id"] for c in ranked]
                retrieval_articles.append(coverage_at_k(ranked_art, gold_art, 5))
                retrieval_chunks.append(coverage_at_k(ranked_ids, row["source_chunk_ids"], 5))
                retrieval_mrr.append(reciprocal_rank(ranked_ids, row["source_chunk_ids"], 5))
                if scope:
                    applicable_articles.append(coverage_at_k(ranked_art, scope["applicable_articles"], 5))
                    applicable_chunks.append(coverage_at_k(ranked_ids, scope["applicable_chunk_ids"], 5))
                    applicable_mrr.append(reciprocal_rank(ranked_ids, scope["applicable_chunk_ids"], 5))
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
            "ambiguous_clarified": f"{int(sum(clarified))}/{len(clarified)}",
            "clarifications_pending_review": [
                {
                    "question_id": o["question_id"],
                    "clarification_text": o.get("clarification_text"),
                    "expected_clarification": by_id[o["question_id"]]["needs_clarification"],
                }
                for o in mine
                if o.get("status") == "needs_clarification"
            ],
            "quotes_verbatim": f"{sum(quote_ok)}/{quote_n}",
            "citations_dropped_unverified": sum((o.get("citation_check") or {}).get("dropped", 0) for o in mine),
            "answers_retried": sum(bool((o.get("citation_check") or {}).get("retried")) for o in mine),
            "latency_mean_s": round(fmean(lat), 1),
            "latency_max_s": max(lat),
            "cost_mean_usd": None if any(o.get("cost_incomplete") for o in mine) else round(fmean(cost), 4),
            "cost_total_usd": None if any(o.get("cost_incomplete") for o in mine) else round(sum(cost), 3),
            "known_cost_component_usd": round(sum(cost), 3),
            "recall_article_at5": ci(retrieval_articles) if retrieval_articles else None,
            "recall_chunk_at5": ci(retrieval_chunks) if retrieval_chunks else None,
            "mrr_chunk_at5": ci(retrieval_mrr) if retrieval_mrr else None,
            "retrieval_scored_questions": len(retrieval_chunks),
            "reference_policy_version": reference_policy["version"] if reference_policy else "legacy_all_references",
            "recall_applicable_article_at5": ci(applicable_articles) if applicable_articles else None,
            "recall_applicable_chunk_at5": ci(applicable_chunks) if applicable_chunks else None,
            "mrr_applicable_chunk_at5": ci(applicable_mrr) if applicable_mrr else None,
            "cites_all_applicable_source_docs": ci(applicable_docs) if applicable_docs else None,
        }
    return report


async def main_async(
    models: list[str], budget: float, score_only: bool, split: str, tag: str, mode: str = "baseline"
) -> None:
    global OUT, RUN_MANIFEST
    suffix = f"_{tag}" if tag else ""
    if split != "dev" or tag:
        OUT = HERE / "results" / f"compare_generators_{split}{suffix}.json"
    rows = load_rows(split)
    store = load_done()
    policy = None
    if not score_only:
        if not math.isfinite(budget) or budget <= 0:
            raise ValueError("Budget must be positive and finite")
        settings = get_settings().model_copy(update={"enable_jev": mode == "jev"})
        if mode == "jev" and not settings.openrouter_api_key.strip():
            raise ValueError("OPENROUTER_API_KEY is required before a paid JEV comparison")
        RUN_MANIFEST = replay_manifest(models, [nodes.ANSWER_PROMPT_VERSION], split, None, settings)
        before = await corpus_snapshot(get_session_factory())
        policy = await prepare_policy(rows)  # validate primary references before any paid provider request
        RUN_MANIFEST["corpus"] = before
        RUN_MANIFEST["reference_policy"] = policy
        RUN_MANIFEST.pop("sha256")
        RUN_MANIFEST["sha256"] = hashlib.sha256(
            json.dumps(RUN_MANIFEST, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        saved = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
        require_same_manifest(saved, RUN_MANIFEST)
        retrieval = RetrievalService(
            get_session_factory(), EmbeddingService(settings), get_reranker(settings), settings
        )
        stops = await asyncio.gather(*(run_model(m, rows, retrieval, store, budget, mode == "jev") for m in models))
        after = await corpus_snapshot(get_session_factory())
        saved = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"outcomes": store}
        saved.update(corpus_after=after, corpus_changed=before != after, complete=len(store) == len(rows) * len(models))
        saved["stop_reasons"] = {m: reason for m, reason in zip(models, stops, strict=True) if reason}
        OUT.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
    if score_only and OUT.exists():
        policy = json.loads(OUT.read_text(encoding="utf-8")).get("manifest", {}).get("reference_policy")
    report = await score_outcomes(store, rows, policy)
    (HERE / "results" / f"compare_generators_{split}{suffix}_scores.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    if OUT.exists() and not score_only:
        saved = json.loads(OUT.read_text(encoding="utf-8"))
        saved["scores"] = report
        OUT.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", default=",".join(CANDIDATES))
    parser.add_argument("--budget", type=float, default=3.0)
    parser.add_argument("--score-only", action="store_true")
    parser.add_argument("--tag", default="", help="suffix for result files, e.g. promptv2")
    parser.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    parser.add_argument("--prompt-version", default="", help="answer prompt version to use, e.g. v2")
    parser.add_argument("--mode", default="baseline", choices=["baseline", "jev"])
    args = parser.parse_args()
    if args.prompt_version:
        nodes.ANSWER_PROMPT_VERSION = args.prompt_version
    asyncio.run(
        main_async(
            [m.strip() for m in args.models.split(",") if m.strip()],
            args.budget,
            args.score_only,
            args.split,
            args.tag,
            args.mode,
        )
    )


if __name__ == "__main__":
    main()
