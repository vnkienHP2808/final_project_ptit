"""Run the 47 supermarket questions through local retrieval only; never call an external model."""

import argparse
import asyncio
import hashlib
import json
import time
from collections import Counter
from dataclasses import asdict
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.infrastructure.llm.embedding import EmbeddingService
from app.infrastructure.llm.reranker import get_reranker
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.modules.tax_qa.domain.retrieval import relevance_decision
from app.modules.tax_qa.retrieval import RetrievalService
from app.shared.errors import IncompleteLegalContext
from scripts.audit_offline_qa import block_external_sockets, readonly_session
from tests.eval.corpus_snapshot import corpus_snapshot

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "tests/eval/supermarket_qa.v1.json"
GROUP_CODES = {
    "vat": "VAT",
    "invoices": "INVOICE",
    "accounting": "ACCOUNTING",
    "cit": "CIT",
    "pit": "PIT",
    "tax_admin": "TAX_ADMIN",
    "foreign_services": "OTHER",
    "customs_gap": "OTHER",
    "business_registration_gap": "TAX_ADMIN",
}


def parse_saved_rewrite(output: str) -> dict:
    """Recover complete fields from the intentionally truncated trace excerpt."""
    decoder = json.JSONDecoder()
    recovered = {}
    for field in ("query", "keywords", "search_queries"):
        marker = json.dumps(field, ensure_ascii=False) + ":"
        position = output.find(marker)
        if position < 0:
            continue
        position = output.find(":", position) + 1
        while position < len(output) and output[position].isspace():
            position += 1
        try:
            recovered[field], _ = decoder.raw_decode(output, position)
        except json.JSONDecodeError:
            continue
    return recovered


async def run(args) -> None:
    block_external_sockets()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    rows = dataset["questions"]
    if len(rows) != 47 or len({row["id"] for row in rows}) != 47:  # 032, 036, 037 removed 14/11
        raise ValueError("Expected 47 distinct supermarket questions")
    if args.ids:
        wanted = {item.strip() for item in args.ids.split(",") if item.strip()}
        known = {row["id"] for row in rows}
        if not wanted <= known:
            raise ValueError(f"Unknown supermarket IDs: {sorted(wanted - known)}")
        rows = [row for row in rows if row["id"] in wanted]
    saved_rewrites = {}
    if args.saved_run:
        saved = json.loads(args.saved_run.read_text(encoding="utf-8"))
        from sqlalchemy import select

        from app.infrastructure.persistence.models import AITrace

        trace_ids = {
            item["id"]: item["response"]["trace_id"]
            for item in saved["results"]
            if item.get("id") in {row["id"] for row in rows} and item.get("response", {}).get("trace_id")
        }
        async with readonly_session() as db:
            traces = (
                await db.scalars(
                    select(AITrace).where(
                        AITrace.trace_id.in_(trace_ids.values()), AITrace.node_name == "rewrite_query"
                    )
                )
            ).all()
        by_trace = {trace.trace_id: trace.output_excerpt for trace in traces}
        for question_id, trace_id in trace_ids.items():
            output = by_trace.get(trace_id)
            if not output:
                continue
            saved_rewrites[question_id] = parse_saved_rewrite(output)
    settings = get_settings().model_copy(
        update={
            "openrouter_api_key": "",
            "enable_jev": False,
            "embedding_provider": "local",
        }
    )
    before = await corpus_snapshot(get_session_factory())
    record = {
        "kind": "local_supermarket_retrieval_diagnostic_not_answer_quality",
        "paid_model_calls": 0,
        "paid_api_cost_usd": 0,
        "dataset_sha256": hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
        "as_of_date": dataset["as_of_date"],
        "query_input": "saved rewrite when available, plus original user wording; no model calls",
        "saved_rewrite_ids": sorted(saved_rewrites),
        "settings": settings.model_dump(
            include={
                "embedding_provider",
                "embedding_model",
                "reranker_enabled",
                "reranker_model",
                "retrieve_top_k",
                "rerank_candidates",
                "rerank_top_k",
                "relevance_threshold",
                "max_context_tokens",
            }
        ),
        "corpus_before": before,
        "complete": False,
        "outcomes": [],
        "limitations": [
            "This is retrieval/context diagnostics, not legal answer grading.",
            "Original questions are used because running the production LLM rewrite would incur provider cost.",
            "Candidate source families are diagnostic hints, not exact-clause legal gold labels.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)

    def checkpoint() -> None:
        args.output.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    embedder = EmbeddingService(settings, redis=None)
    reranker = get_reranker(settings)
    service = RetrievalService(PgVectorChunkRepository(readonly_session), embedder, reranker, settings)
    started = time.perf_counter()
    await embedder.embed_query("Kiểm tra tải mô hình cục bộ cho truy xuất siêu thị.")
    record["embedding_warmup_s"] = round(time.perf_counter() - started, 3)
    if reranker:
        started = time.perf_counter()
        await reranker.score("Kiểm tra cục bộ", ["Đoạn văn kiểm tra tải mô hình xếp hạng."])
        record["reranker_warmup_s"] = round(time.perf_counter() - started, 3)
        record["reranker_runtime"] = dict(reranker.runtime)
    checkpoint()

    day = date.fromisoformat(dataset["as_of_date"])
    for row in rows:
        codes = list(dict.fromkeys(GROUP_CODES[group] for group in row["groups"] if group != "accounting"))
        if not codes and "accounting" in row["groups"]:
            codes = ["ACCOUNTING"]
        started = time.perf_counter()
        rewrite = saved_rewrites.get(row["id"], {})
        search_query = rewrite.get("query") or row["query"]
        keywords = rewrite.get("keywords", [])
        raw = await service.hybrid_search(
            search_query,
            keywords,
            tax_types=codes,
            on_date=day,
            alt_query=row["query"],
            additional_queries=rewrite.get("search_queries", []),
        )
        ranked = await service.rerank(search_query, raw)
        decision = relevance_decision(ranked, method="cosine", threshold=settings.relevance_threshold)
        outcome = {
            "id": row["id"],
            "groups": row["groups"],
            "tax_codes": codes,
            "rewrite_replayed": bool(rewrite),
            "rewrite": rewrite,
            "status": "relevance_rejected",
            "elapsed_s": round(time.perf_counter() - started, 3),
            "relevance": decision,
            "raw": [asdict(chunk) for chunk in raw],
            "ranked": [asdict(chunk) for chunk in ranked],
            "context": [],
        }
        if decision["passed"]:
            try:
                context = await service.expand_context(ranked, settings.max_context_tokens, on_date=day)
                context = await service.augment_forms(
                    context, row["query"], [], on_date=day, max_tokens=settings.max_context_tokens
                )
                outcome.update(
                    status="context_ready",
                    context=[asdict(chunk) for chunk in context],
                    context_tokens=sum(chunk.token_count for chunk in context),
                )
            except IncompleteLegalContext as exc:
                outcome.update(status="incomplete_legal_context", reason=str(exc))
        candidate_documents = {
            document for group in row["groups"] for document in dataset["source_groups"].get(group, [])
        }
        outcome["candidate_family_hits"] = {
            "raw": sorted(candidate_documents & {chunk.document_number for chunk in raw}),
            "ranked": sorted(candidate_documents & {chunk.document_number for chunk in ranked}),
            "context": sorted(candidate_documents & {chunk["document_number"] for chunk in outcome["context"]}),
        }
        record["outcomes"].append(outcome)
        checkpoint()
        print(row["id"], outcome["status"], outcome.get("context_tokens", 0), flush=True)

    after = await corpus_snapshot(get_session_factory())
    record.update(corpus_after=after, corpus_unchanged=before == after, complete=True)
    record["summary"] = {
        "questions": len(rows),
        "statuses": dict(Counter(row["status"] for row in record["outcomes"])),
        "candidate_family_hit_in_ranked": sum(
            bool(row["candidate_family_hits"]["ranked"]) for row in record["outcomes"]
        ),
        "candidate_family_hit_in_context": sum(
            bool(row["candidate_family_hits"]["context"]) for row in record["outcomes"]
        ),
        "corpus_unchanged": before == after,
    }
    checkpoint()
    print(json.dumps(record["summary"], ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ids", default="", help="Optional comma-separated supermarket IDs")
    parser.add_argument("--saved-run", type=Path, help="Replay rewrites saved in an earlier live run")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; preserve saved evidence")

    async def execute() -> None:
        try:
            await run(args)
        finally:
            await get_engine().dispose()

    asyncio.run(execute())


if __name__ == "__main__":
    main()
