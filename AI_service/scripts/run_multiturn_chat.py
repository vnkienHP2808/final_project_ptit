"""Run one real, sequential chat session and save responses plus persisted AI traces.

This makes live model calls and may incur provider charges. Reuse a fresh output path
for each run; existing artifacts are never overwritten.
"""

import argparse
import asyncio
import hashlib
import json
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import select

from app.auth import create_internal_token
from app.config import get_settings
from app.infrastructure.persistence.chat_repository import get_or_create_session, save_exchange
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import AITrace
from app.modules.tax_qa.workflows.nodes import current_prompt_versions


async def main_async(args):
    scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
    settings = get_settings()
    if args.resume:
        record = json.loads(args.output.read_text(encoding="utf-8"))
        if record["scenario_sha256"] != hashlib.sha256(args.scenario.read_bytes()).hexdigest():
            raise ValueError("Resume scenario differs from the saved run")
        session_id = record["session_id"]
    else:
        session_id = f"multiturn-{uuid4()}"
        record = {
            "scenario": scenario["name"],
            "scenario_sha256": hashlib.sha256(args.scenario.read_bytes()).hexdigest(),
            "started_at_utc": datetime.now(UTC).isoformat(),
            "session_id": session_id,
            "base_url": args.base_url,
            "runtime_models": {
                "rewrite": settings.model_rewrite,
                "answer": settings.model_answer,
                "verify": settings.model_verify,
                "fallback_fast": settings.model_fallback_fast,
                "fallback_lite": settings.model_fallback_lite,
                "jev_enabled": settings.enable_jev,
            },
            "turns": [],
            "complete": False,
            "conversation_memory_enabled": settings.tax_qa_conversation_memory_enabled,
            "request_units_enabled": settings.tax_qa_request_units_enabled,
            "runtime_budgets": {"rerank_candidates": settings.rerank_candidates,
                                "rerank_top_k": settings.rerank_top_k,
                                "max_context_tokens": settings.max_context_tokens,
                                "chat_deadline_seconds": settings.chat_deadline_seconds,
                                "max_answer_retries": 1, "max_evidence_repairs": 1},
            "runtime_prompts": asdict(current_prompt_versions(settings)),
            "source_sha256": {
                str(p).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
                for root in (Path("app/modules/tax_qa"), Path("app/prompts"), Path("app/infrastructure/persistence"),
                             Path("app/infrastructure/llm"))
                for p in sorted(root.rglob("*")) if p.suffix in {".py", ".md"}
            },
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2)

    if args.seed_from:
        if args.resume or not args.start_at or args.start_at < 2:
            raise ValueError("Seeded replay requires a fresh output and --start-at >= 2")
        baseline = json.loads(args.seed_from.read_text(encoding="utf-8"))
        if baseline["scenario_sha256"] != record["scenario_sha256"]:
            raise ValueError("Replay scenario differs from baseline")
        seed_turns = [t for t in baseline["turns"] if t["index"] < args.start_at and t.get("response")]
        async with get_session_factory()() as db:
            await get_or_create_session(
                db, session_id, None, scenario["company_context"], seed_turns[0]["request"]["question"]
            )
            for seed in seed_turns:
                await save_exchange(db, session_id, seed["request"]["question"], seed["response"])
            await db.commit()
        record["seed_history"] = {
            "path": str(args.seed_from),
            "sha256": hashlib.sha256(args.seed_from.read_bytes()).hexdigest(),
            "exchanges": len(seed_turns),
            "note": "Saved history replay; seed turns made no model calls",
        }

    def save():
        record["trace_cost_recorded_usd"] = round(
            sum(t.get("estimated_cost_usd", 0) for turn in record["turns"] for t in turn.get("traces", [])), 9
        )
        record["turn_count"] = len(record["turns"])
        args.output.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    token = create_internal_token(settings)
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(
        base_url=args.base_url, headers=headers, timeout=args.timeout, trust_env=False
    ) as client:
        ready = await client.get("/ready", timeout=10)
        ready.raise_for_status()
        record["ready"] = ready.json()
        start_at = args.start_at if args.start_at is not None else 1
        for index, turn in enumerate(scenario["turns"], 1):
            if index < start_at:
                continue
            if args.end_at and index > args.end_at:
                break
            request = {
                "session_id": session_id,
                "question": turn["question"],
                "company_context": scenario["company_context"],
                **{key: turn[key] for key in ("product_ids", "as_of_date") if key in turn},
            }
            start = time.perf_counter()
            try:
                response = await client.post("/ai/chat", json=request)
                response.raise_for_status()
                body = response.json()
            except Exception as exc:
                record["turns"].append(
                    {
                        "index": index,
                        "id": turn["id"],
                        "request": request,
                        "transport_error": type(exc).__name__,
                        "error": str(exc),
                        "latency_s": round(time.perf_counter() - start, 3),
                    }
                )
                save()
                print(json.dumps({"turn": index, "id": turn["id"], "transport_error": type(exc).__name__}), flush=True)
                continue
            item = {
                "index": index,
                "id": turn["id"],
                "request": request,
                "latency_s": round(time.perf_counter() - start, 3),
                "server_timing": response.headers.get("server-timing"),
                "response": body,
                "traces": [],
            }
            record["turns"].append(item)
            save()
            async with get_session_factory()() as db:
                traces = list(
                    await db.scalars(
                        select(AITrace).where(AITrace.trace_id == body["trace_id"]).order_by(AITrace.created_at)
                    )
                )
            item["traces"] = [
                {
                    "node": trace.node_name,
                    "model": trace.model_name,
                    "prompt_version": trace.prompt_version,
                    "input_tokens": trace.input_tokens,
                    "output_tokens": trace.output_tokens,
                    "estimated_cost_usd": trace.estimated_cost,
                    "duration_ms": trace.duration_ms,
                    "used_fallback": trace.used_fallback,
                    "input_excerpt": trace.input_excerpt,
                    "output_excerpt": trace.output_excerpt,
                }
                for trace in traces
            ]
            save()
            print(
                json.dumps(
                    {
                        "turn": index,
                        "id": turn["id"],
                        "status": body.get("status"),
                        "latency_s": item["latency_s"],
                        "trace_nodes": len(item["traces"]),
                        "recorded_cost_usd": round(sum(t["estimated_cost_usd"] for t in item["traces"]), 9),
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            if body.get("status") == "error":
                record.setdefault("errors", []).append(
                    {
                        "turn": index,
                        "id": turn["id"],
                        "error_code": body.get("error_code"),
                        "trace_id": body.get("trace_id"),
                    }
                )
                save()
                continue
    record["finished_at_utc"] = datetime.now(UTC).isoformat()
    attempted = {t["id"] for t in record["turns"]}
    selected = scenario["turns"][(args.start_at or 1) - 1 : args.end_at]
    record["complete"] = all(t["id"] in attempted for t in selected)
    record["answered_attempts"] = sum(t.get("response", {}).get("status") == "answered" for t in record["turns"])
    save()
    print(
        json.dumps(
            {
                "artifact": str(args.output),
                "complete": record["complete"],
                "turns": len(record["turns"]),
                "trace_cost_recorded_usd": record["trace_cost_recorded_usd"],
            },
            ensure_ascii=False,
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, default=Path("tests/eval/accounting_multiturn.v1.json"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--resume", action="store_true", help="Append to an existing output and reuse its session id")
    parser.add_argument("--start-at", type=int, help="First 1-based scenario turn to run")
    parser.add_argument("--end-at", type=int, help="Last 1-based scenario turn to run")
    parser.add_argument(
        "--seed-from", type=Path, help="Replay earlier saved exchanges in a new session without model calls"
    )
    args = parser.parse_args()

    async def run():
        try:
            await main_async(args)
        finally:
            await get_engine().dispose()

    asyncio.run(run())


if __name__ == "__main__":
    main()
