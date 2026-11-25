"""One local-only dev retrieval diagnostic, using saved intent/rewrite; never generates an answer.

Cached models are warmed once, with startup time recorded separately. Production settings and golden
answers are not changed. External sockets/DNS are blocked; only read-only loopback PostgreSQL is used.
"""

import argparse
import asyncio
import json
import sys
import time
from collections import Counter
from dataclasses import asdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.audit_offline_qa import (  # noqa: E402
    block_external_sockets,
    digest,
    read_json,
    readonly_session,
    valid_on,
)


async def diagnose(frozen_path, golden_path, output, selected_ids=None):
    from sqlalchemy import select

    from app import tax_codes
    from app.config import get_settings
    from app.infrastructure.llm.embedding import EmbeddingService
    from app.infrastructure.llm.reranker import get_reranker
    from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
    from app.infrastructure.persistence.database import get_session_factory
    from app.infrastructure.persistence.models import LegalChunk, LegalDocument
    from app.modules.tax_qa.retrieval import RetrievalService
    from app.shared.errors import IncompleteLegalContext
    from tests.eval.corpus_snapshot import corpus_snapshot
    from tests.eval.manifest import replay_manifest
    from tests.eval.retrieval_metrics import coverage_at_k, reciprocal_rank

    settings = get_settings().model_copy(update={"openrouter_api_key": ""})
    if settings.embedding_provider != "local" or settings.enable_jev:
        raise ValueError("Requires local embedding and JEV disabled; no paid-provider fallback")
    rows = [json.loads(line) for line in golden_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if r["split"] == "dev"]
    if selected_ids:
        if not set(selected_ids) <= {r["id"] for r in rows}:
            raise ValueError("Only existing dev IDs may be selected")
        rows = [r for r in rows if r["id"] in selected_ids]
    frozen = read_json(frozen_path)["questions"]
    if any(r["id"] not in frozen for r in rows):
        raise ValueError("Frozen dev inputs are incomplete")
    async with readonly_session() as session:
        gold = {
            c.id: (c, d)
            for c, d in (
                await session.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(LegalChunk.id.in_([cid for r in rows for cid in r["source_chunk_ids"]]))
                )
            ).all()
        }
    before = await corpus_snapshot(get_session_factory())
    record = {
        "kind": "local_dev_retrieval_diagnostic_not_new_holdout_or_answer_quality",
        "paid_model_calls": 0,
        "paid_api_cost_usd": 0,
        "selected_ids": [r["id"] for r in rows],
        "understanding": "historical cached intent/rewrite, no live understanding model",
        "frozen_sha256": digest(frozen_path),
        "golden_sha256": digest(golden_path),
        "audit_script_sha256": digest(__file__),
        "audit_helper_sha256": digest(ROOT / "scripts/audit_offline_qa.py"),
        "manifest": replay_manifest([], [], "dev", frozen_path, settings),
        "corpus_before": before,
        "complete": False,
        "outcomes": [],
        "limitations": [
            "Dev set already consumed; no threshold/model/prompt tuning.",
            "Model warm-up is timed separately; query latency is not full chat latency.",
            "Legacy exact-chunk/article gold can miss alternative valid legal bases.",
        ],
    }
    with output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)

    def checkpoint():
        # This invocation owns this freshly-created output; never writes source artifacts.
        output.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    embedder = EmbeddingService(settings, redis=None)
    reranker = get_reranker(settings)
    service = RetrievalService(PgVectorChunkRepository(readonly_session), embedder, reranker, settings)
    print("Loading cached local embedding; no remote downloads or API calls.", flush=True)
    started = time.perf_counter()
    await embedder.embed_query("Kiểm tra tải mô hình cục bộ.")
    record["embedding_warmup_s"] = round(time.perf_counter() - started, 3)
    checkpoint()
    if reranker:
        print("Loading cached local reranker; timing cold load separately.", flush=True)
        started = time.perf_counter()
        await reranker.score("Kiểm tra cục bộ", ["Đoạn văn tổng hợp để kiểm tra tải mô hình."])
        record["reranker_warmup_s"] = round(time.perf_counter() - started, 3)
        record["reranker_runtime"] = dict(reranker.runtime)
        checkpoint()
    print("Warm-up complete; running fixed dev retrieval inputs once.", flush=True)
    for row in rows:
        cached = frozen[row["id"]]["gateway"]
        intent = cached.get("intent", {})
        outcome = {
            "id": row["id"],
            "date": row["as_of_date"],
            "category": row["category"],
            "answerable": not (row["must_refuse"] or row["needs_clarification"]),
            "intent": intent,
        }
        if intent.get("intent") == "out_of_scope":
            outcome.update(status="skipped_cached_out_of_scope", raw=[], ranked=[], expanded=[])
        else:
            rewrite, day = cached["rewrite"], date.fromisoformat(row["as_of_date"])
            outcome["rewrite"] = rewrite
            started = time.perf_counter()
            tax = intent.get("tax_type")
            raw = await service.hybrid_search(
                rewrite["query"],
                rewrite.get("keywords", []),
                tax_types=[tax] if tax else None,
                on_date=day,
                alt_query=row["query"] if settings.retrieve_with_original_question else None,
            )
            outcome["search_s"] = round(time.perf_counter() - started, 3)
            started = time.perf_counter()
            ranked = await service.rerank(rewrite["query"], raw)
            outcome.update(
                raw=[asdict(c) for c in raw],
                ranked=[asdict(c) for c in ranked],
                rerank_s=round(time.perf_counter() - started, 3),
                reranker_scored=bool(ranked and all(c.rerank_score is not None for c in ranked)),
                best_score=max((c.score for c in ranked), default=0),
            )
            outcome.update(expanded=[], status="relevance_rejected")
            if outcome["best_score"] >= settings.relevance_threshold:
                try:
                    expanded = await service.expand_context(ranked, settings.max_context_tokens, on_date=day)
                    outcome.update(expanded=[asdict(c) for c in expanded], status="context_ready")
                except IncompleteLegalContext as exc:
                    outcome.update(status="incomplete_legal_context", reason=str(exc))
            filters = set((tax_codes.retrieval_codes([tax]) or []) if tax else [])
            positions = []
            for cid in row["source_chunk_ids"]:
                pair = gold.get(cid)
                reasons = []
                if not pair:
                    reasons.append("missing_reference_chunk")
                else:
                    c, d = pair
                    if c.status != "active" or d.status != "active":
                        reasons.append("inactive_status")
                    if not valid_on(c.effective_from, c.effective_to, day) or not valid_on(
                        d.effective_from, d.effective_to, day
                    ):
                        reasons.append("outside_stored_effective_period")
                    if filters and not (filters & set(c.tax_types)):
                        reasons.append("tax_filter_excludes_reference")
                    if c.embedding_model != embedder.model_name:
                        reasons.append("embedding_model_mismatch")
                positions.append(
                    {
                        "chunk_id": cid,
                        "document": pair[1].document_number if pair else None,
                        "path": pair[0].structure_path if pair else None,
                        "eligibility_issues": reasons,
                        "candidate_position": next((i for i, c in enumerate(raw, 1) if c.chunk_id == cid), None),
                        "ranked_position": next((i for i, c in enumerate(ranked, 1) if c.chunk_id == cid), None),
                    }
                )
            outcome["reference_positions"] = positions
        ranked_ids = [c["chunk_id"] for c in outcome["ranked"]]
        expected_articles = {
            f"{gold[cid][1].document_number}|{gold[cid][0].structure_path.split(' > ')[0]}"
            for cid in row["source_chunk_ids"]
            if cid in gold
        }
        ranked_articles = [f"{c['document_number']}|{c['structure_path'].split(' > ')[0]}" for c in outcome["ranked"]]
        outcome["metrics"] = {
            "raw_chunk_recall_at20": coverage_at_k(
                [c["chunk_id"] for c in outcome["raw"]], row["source_chunk_ids"], 20
            ),
            "chunk_recall_at5": coverage_at_k(ranked_ids, row["source_chunk_ids"], 5),
            "article_recall_at5": coverage_at_k(ranked_articles, expected_articles, 5),
            "chunk_mrr_at5": reciprocal_rank(ranked_ids, row["source_chunk_ids"], 5),
            "unique_articles_at5": len(set(ranked_articles)),
        }
        record["outcomes"].append(outcome)
        checkpoint()
        print(row["id"], outcome["status"], outcome["metrics"], flush=True)
    record["corpus_after"] = await corpus_snapshot(get_session_factory())
    record["corpus_changed"] = record["corpus_before"] != record["corpus_after"]
    record["complete"] = True
    answerable = [r for r in record["outcomes"] if r["answerable"]]
    record["summary"] = {
        "questions": len(rows),
        "answerable": len(answerable),
        "statuses": dict(Counter(r["status"] for r in record["outcomes"])),
        "metrics": {k: sum(r["metrics"][k] for r in answerable) / len(answerable) for k in answerable[0]["metrics"]},
        "reranker_fallback_ids": [
            r["id"] for r in record["outcomes"] if r.get("ranked") and reranker and not r.get("reranker_scored")
        ],
    }
    checkpoint()
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--golden", type=Path, default=ROOT / "tests/eval/golden_qa.jsonl")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ids", default="", help="Optional comma-separated existing dev IDs for a focused regression")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; use a fresh path")
    block_external_sockets()
    selected = {s.strip() for s in args.ids.split(",") if s.strip()} or None
    result = asyncio.run(diagnose(args.frozen, args.golden, args.output, selected))
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
