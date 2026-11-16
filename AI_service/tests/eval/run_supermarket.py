"""Read-only source preflight by default; --run-live explicitly sends billed local chat requests."""

import argparse
import asyncio
import hashlib
import json
import time
from collections import Counter
from dataclasses import asdict
from datetime import date
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import func, select, text

from app.config import get_settings
from app.infrastructure.persistence.chunk_repository import build_filters
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import AITrace, LegalChunk, LegalDocument
from app.modules.tax_qa.workflows.nodes import current_prompt_versions

DATASET = Path(__file__).with_name("supermarket_qa.v1.json")
SERVICE = Path(__file__).resolve().parents[2]


def load_dataset(path=DATASET):
    dataset = json.loads(path.read_text(encoding="utf-8"))
    rows = dataset["questions"]
    ids = [row["id"] for row in rows]
    if len(rows) != 47 or len(set(ids)) != 47:  # 50 until 14/11: 032, 036, 037 removed (corpus lacks their sources)
        raise ValueError("Expected 47 distinct supermarket cases")
    for row in rows:
        if not row["query"].strip() or not row["check"].strip():
            raise ValueError("A question or review criterion is missing")
        if not set(row["groups"]) <= dataset["source_groups"].keys():
            raise ValueError("Unknown source group")
    return dataset


async def source_preflight(dataset, rows):
    day = date.fromisoformat(dataset["as_of_date"])
    async with get_session_factory()() as db:
        await db.execute(text("SET TRANSACTION READ ONLY"))
        counts = dict(
            (
                await db.execute(
                    select(LegalDocument.document_number, func.count(LegalChunk.id))
                    .select_from(LegalChunk)
                    .join(LegalDocument)
                    .where(*build_filters(None, day, "legal", embedding_model="BAAI/bge-m3"))
                    .group_by(LegalDocument.document_number)
                )
            ).all()
        )
    return [
        {
            "id": row["id"],
            "query": row["query"],
            "review_criterion": row["check"],
            "candidate_source_counts": {
                doc: counts.get(doc, 0) for group in row["groups"] for doc in dataset["source_groups"][group]
            },
            "known_source_gap": row.get("source_gap"),
            "exact_clause_review": "pending",
        }
        for row in rows
    ]


async def read_trace(trace_id):
    if not trace_id:
        return []
    async with get_session_factory()() as db:
        traces = list((await db.scalars(select(AITrace).where(AITrace.trace_id == trace_id))).all())
    return [
        {
            "node": t.node_name,
            "model": t.model_name,
            "prompt": t.prompt_version,
            "duration_ms": t.duration_ms,
            "recorded_cost_usd": t.estimated_cost,
            "decision": t.output_excerpt
            if t.node_name in {"retrieval_relevance", "retrieval_context", "jev_verify_citations"}
            else None,
            "billing_unknown": "billing unknown" in (t.output_excerpt or "").lower(),
        }
        for t in traces
    ]


async def execute(args):
    dataset = load_dataset(args.dataset)
    rows = dataset["questions"]
    if args.ids:
        wanted = set(args.ids.split(","))
        if not wanted <= {row["id"] for row in rows}:
            raise ValueError("Unknown case ID")
        rows = [row for row in rows if row["id"] in wanted]
    settings = get_settings()
    record = {
        "kind": "live_supermarket_regression" if args.run_live else "source_family_preflight_only",
        "dataset_sha256": hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
        "source_sha256": {
            str(p.relative_to(SERVICE)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted([*(SERVICE / "app").rglob("*.py"), *(SERVICE / "app" / "data").glob("*.json")])
        },
        "content_grading": "Not performed: candidate sources/response status do not prove legal correctness.",
        "profile": dataset["company_context"],
        "as_of_date": dataset["as_of_date"],
        "runtime_prompts": asdict(current_prompt_versions()),
        "prompt_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((SERVICE / "app" / "prompts").glob("*.md"))
        },
        "settings": settings.model_dump(
            include={
                "model_answer",
                "model_verify",
                "enable_jev",
                "retrieve_top_k",
                "jev_rerank_candidates",
                "jev_rerank_min_score",
                "jev_claim_noul_threshold",
            }
        ),
        "source_plan": await source_preflight(dataset, rows),
        "results": [],
        "complete": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)

    def save():
        record["summary"] = {
            "source_plan_cases": len(record["source_plan"]),
            "known_source_gap_cases": [r["id"] for r in record["source_plan"] if r["known_source_gap"]],
            "completed": len(record["results"]),
            "statuses": dict(
                Counter(r.get("response", {}).get("status", "transport_error") for r in record["results"])
            ),
            "recorded_trace_cost_usd": sum(
                t["recorded_cost_usd"] for r in record["results"] for t in r.get("traces", [])
            ),
            "billing_incomplete": any(
                r.get("billing_unknown") or any(t["billing_unknown"] for t in r.get("traces", []))
                for r in record["results"]
            ),
        }
        args.output.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.run_live:
        async with httpx.AsyncClient(timeout=100, trust_env=False) as client:
            ready = await client.get("http://127.0.0.1:8000/ready", timeout=5)
            ready.raise_for_status()
            config = await client.get("http://127.0.0.1:8010/dev-api/config", timeout=5)
            config.raise_for_status()
            if not config.json().get("live_enabled"):
                raise ValueError("Local gateway live mode is disabled")
            for row in rows:
                request = {
                    "session_id": "ui-test-" + str(uuid4()),
                    "question": row["query"],
                    "company_context": dataset["company_context"],
                    "as_of_date": dataset["as_of_date"],
                }
                start = time.perf_counter()
                try:
                    response = await client.post("http://127.0.0.1:8010/dev-api/live/ai/chat", json=request)
                    response.raise_for_status()
                    body = response.json()
                    item = {
                        "id": row["id"],
                        "request": request,
                        "http_status": response.status_code,
                        "latency_s": round(time.perf_counter() - start, 3),
                        "response": body,
                        "traces": [],
                    }
                except (httpx.HTTPError, ValueError) as exc:
                    record["results"].append(
                        {"id": row["id"], "error_type": type(exc).__name__, "billing_unknown": True}
                    )
                    save()
                    raise
                record["results"].append(item)
                save()
                try:
                    item["traces"] = await read_trace(body.get("trace_id"))
                except Exception as exc:
                    item["trace_read_error"] = type(exc).__name__
                    item["billing_unknown"] = True
                    record["stop_reason"] = "trace_read_error"
                    save()
                    return
                save()
                print(
                    json.dumps(
                        {"id": row["id"], "status": body.get("status"), "latency_s": item["latency_s"]},
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
                if body.get("status") == "error":
                    record["stop_reason"] = body.get("error_code") or "provider_or_workflow_error"
                    item["billing_unknown"] = True
                    save()
                    return
                if record["summary"]["billing_incomplete"]:
                    record["stop_reason"] = "billing_unknown"
                    save()
                    return
                if args.max_recorded_cost_usd is not None and (
                    record["summary"]["recorded_trace_cost_usd"] >= args.max_recorded_cost_usd
                ):
                    record["stop_reason"] = "recorded_cost_limit_reached"
                    save()
                    return
    record["complete"] = True
    save()
    print(json.dumps({"artifact": str(args.output), **record["summary"]}, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--ids", help="Comma-separated retail IDs; omission selects all 47")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run-live", action="store_true", help="Calls the real local chat; incurs provider fees")
    parser.add_argument(
        "--max-recorded-cost-usd", type=float, help="Stop after the current case reaches this recorded cost"
    )
    args = parser.parse_args()

    async def run():
        try:
            await execute(args)
        finally:
            await get_engine().dispose()

    asyncio.run(run())


if __name__ == "__main__":
    main()
