"""Run a reviewed/locked holdout once. Default is offline input validation.

    python -m tests.eval.run_holdout --dataset NEW.jsonl --lock NEW.lock.json --output NEW.run.json
    # add --preflight for read-only corpus fingerprint; --run to make paid calls

Unreviewed data cannot reach provider construction. --resume fills only missing
IDs of this same run; recorded failures are never silently retried.
"""

import argparse
import asyncio
import hashlib
import json
import math
import os
import time
from dataclasses import asdict
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.infrastructure.persistence.database import get_session_factory
from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.citations import quote_in_source
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import current_prompt_versions
from app.services.llm_gateway import LLMGateway, ModelRoute
from app.shared.tracing import TraceContext
from tests.eval.capture import CapturingRetrieval
from tests.eval.corpus_snapshot import corpus_snapshot
from tests.eval.holdout_gate import SERVICE, read_rows, verify_lock
from tests.eval.manifest import replay_manifest
from tests.eval.smoke_generators import LABEL, Outcome


def atomic_write(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
    for attempt in range(6):
        try:
            os.replace(temporary, path)
            return
        except PermissionError as exc:
            # Windows scanners/readers can briefly lock a newly written file.
            # Retry only the atomic rename, never an evaluated question/model call.
            if getattr(exc, "winerror", None) not in {5, 32} or attempt == 5:
                raise
            time.sleep(min(0.01 * 2**attempt, 0.1))


def summary(outcomes: list[dict], rows: list[dict]) -> dict:
    by_id = {r["id"]: r for r in rows}
    latencies = sorted(o["latency_s"] for o in outcomes)
    answerable = [
        o
        for o in outcomes
        if not by_id[o["question_id"]]["must_refuse"] and not by_id[o["question_id"]]["needs_clarification"]
    ]
    return {
        "recorded": len(outcomes),
        "expected": len(rows),
        "answerable_recorded": len(answerable),
        "expected_document_hits": sum(
            by_id[o["question_id"]]["expected_doc"] in {c["document_number"] for c in o["citations"]}
            for o in answerable
        ),
        "quotes_matched": sum(o["quotes_verbatim"] for o in outcomes),
        "quotes_total": sum(o["n_citations"] for o in outcomes),
        "operational_errors": sum(o["status"] == "error" for o in outcomes),
        "estimated_cost_usd": None
        if any(o.get("cost_incomplete") for o in outcomes)
        else round(sum(o["cost_usd"] for o in outcomes), 8),
        "known_cost_component_usd": round(sum(o["cost_usd"] for o in outcomes), 8),
        "cost_incomplete": any(o.get("cost_incomplete") for o in outcomes),
        "latency_mean_s": sum(latencies) / len(latencies) if latencies else None,
        "latency_p95_s": latencies[math.ceil(0.95 * len(latencies)) - 1] if latencies else None,
        "clarification_status_matches": sum(
            o["status"] == "needs_clarification" for o in outcomes if by_id[o["question_id"]]["needs_clarification"]
        ),
        "content_review_status": "pending_independent_review",
        "note": "Status/quote matches do not establish substantive correctness. Costs are trace estimates.",
    }


async def evaluate_one(model, row, service, settings) -> dict:
    trace = TraceContext(flow="holdout_v2", session_id=row["id"])
    retrieval = CapturingRetrieval(service)
    gateway = LLMGateway(settings)
    gateway.routes["answer"] = ModelRoute(model, None, 120)
    jev = None
    if settings.enable_jev:
        from app.infrastructure.llm.typesafe import TypeSafeDecisionClient
        from app.modules.tax_qa.application.jev_guard import JevGuard

        jev = JevGuard(TypeSafeDecisionClient(settings), settings)
    started = time.perf_counter()
    try:
        result = await run_tax_qa(
            {
                "session_id": f"holdout-{row['id']}",
                "question": row["query"],
                "on_date": date.fromisoformat(row["as_of_date"]),
                "company_context": row.get("company_context", {}),
                "history": row.get("history", []),
            },
            TaxQADeps(gateway, retrieval, settings, prompts=current_prompt_versions(), jev=jev),
            trace,
        )
    except Exception as exc:
        # Retain accrued trace/cost and a terminal failure; never retry this ID
        # through --resume. Avoid provider exception messages containing payloads.
        result = {"status": "error", "error_code": type(exc).__name__, "answer": ""}
    elapsed = time.perf_counter() - started
    citations = result.get("citations", [])
    context = {c["chunk_id"]: c["content"] for c in retrieval.record.get("expanded", [])}
    outcome = Outcome(
        model=model,
        question_id=row["id"],
        kind=row["category"],
        ok=result.get("status") != "error",
        latency_s=round(elapsed, 4),
        answer_calls=sum(e.node_name == "generate_with_citation" for e in trace.events),
        cost_usd=round(sum(e.estimated_cost for e in trace.events), 8),
        tokens_in=trace.total_tokens[0],
        tokens_out=trace.total_tokens[1],
        n_citations=len(citations),
        labels_in_text=len(LABEL.findall(result.get("answer", ""))),
        quotes_verbatim=sum(quote_in_source(c.get("quote", ""), context.get(c["chunk_id"], "")) for c in citations),
        confidence=result.get("confidence"),
        needs_expert=result.get("needs_expert"),
        clarification=bool(result.get("clarification")),
        clarification_text=result.get("clarification"),
        insufficient_or_caveat=bool(result.get("caveats")),
        caveats=result.get("caveats", []),
        answer=result.get("answer", ""),
        error=result.get("error_code"),
        citations=citations,
        status=result.get("status", "error"),
        citation_check=result.get("citation_check") or {},
    )
    return {
        **asdict(outcome),
        "family_id": row["family_id"],
        "retrieval": retrieval.record,
        "trace_id": trace.trace_id,
        "trace_events": [asdict(e) for e in trace.events],
        "cost_incomplete": any(not e.cost_known for e in trace.events),
        "evaluation_mode": "jev" if settings.enable_jev else "baseline",
    }


async def execute(args) -> dict:
    ledger_path = args.lock.with_suffix(args.lock.suffix + ".execution.json")
    protected = {
        p.resolve()
        for p in (
            args.dataset,
            args.previous,
            args.lock,
            ledger_path,
            ledger_path.with_suffix(ledger_path.suffix + ".active"),
        )
    }
    if (
        args.output.resolve() in protected
        or args.output.with_suffix(args.output.suffix + ".tmp").resolve() in protected
    ):
        raise ValueError("Output/checkpoint path overlaps a protected input or execution ledger")
    if not args.output.parent.is_dir():
        raise ValueError("Output directory must exist before starting the run")
    settings = get_settings()
    if mode := getattr(args, "mode", None):
        settings = settings.model_copy(update={"enable_jev": mode == "jev"})
    lock = verify_lock(args.dataset, args.previous, args.lock, settings)
    rows = read_rows(args.dataset)
    if args.run and settings.enable_jev and not settings.openrouter_api_key.strip():
        raise ValueError("OPENROUTER_API_KEY is required before starting a paid JEV run")
    if not args.run and not args.preflight:
        return {"mode": "offline_validation", "rows": len(rows), "lock_sha256": lock["sha256"], "model_calls": 0}
    before = await corpus_snapshot(get_session_factory(), [c for r in rows for c in r["source_chunk_ids"]])
    if not args.run:
        return {"mode": "read_only_preflight", "rows": len(rows), "corpus": before, "model_calls": 0}
    active = args.lock.with_suffix(args.lock.suffix + ".execution.json.active")
    with active.open("x", encoding="utf-8") as stream:
        stream.write(str(os.getpid()))
    try:
        return await execute_bound_run(args, settings, lock, rows, before)
    finally:
        active.unlink()


async def execute_bound_run(args, settings, lock, rows, before) -> dict:
    if not math.isfinite(args.budget) or args.budget <= 0:
        raise ValueError("Budget must be finite and positive")
    manifest = replay_manifest([args.model], [current_prompt_versions().answer], "holdout_v2", None, settings)
    manifest.update(dataset_sha256=lock["dataset_sha256"], holdout_lock_sha256=lock["sha256"], corpus=before)
    manifest.pop("sha256")
    manifest["sha256"] = hashlib.sha256(json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    ledger_path = args.lock.with_suffix(args.lock.suffix + ".execution.json")
    binding = {"output": str(args.output.resolve()), "manifest_sha256": manifest["sha256"]}
    if ledger_path.exists():
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        if not args.resume or any(ledger.get(k) != v for k, v in binding.items()):
            raise ValueError("Holdout already started; only --resume of the same bound run is allowed")
        saved = json.loads(args.output.read_text(encoding="utf-8"))
        if saved.get("manifest") != manifest:
            raise ValueError("Saved run belongs to different inputs/configuration")
        if saved.get("corpus_changed"):
            raise ValueError("Saved run already detected a corpus change; cannot resume it as a stable run")
    else:
        if args.resume or args.output.exists():
            raise ValueError("New holdout run needs a new output and no --resume")
        # Exclusive claim before constructing providers. Never reset/delete this
        # claim to rerun a seen holdout under a different model/tag.
        with ledger_path.open("x", encoding="utf-8") as stream:
            json.dump({**binding, "status": "started"}, stream)
        saved = {"manifest": manifest, "outcomes": [], "started_on": date.today().isoformat()}
        atomic_write(args.output, saved)
    done = [o["question_id"] for o in saved["outcomes"]]
    if len(done) != len(set(done)) or not set(done) <= {r["id"] for r in rows}:
        raise ValueError("Saved outcomes contain duplicate/unknown IDs")
    if len(done) == len(rows):
        raise ValueError("Holdout is complete; no second quality pass allowed")
    if saved.get("in_flight"):
        raise ValueError("Previous attempt was interrupted with an in-flight question; cannot safely repeat that ID")
    from app.bootstrap import get_retrieval_service

    retrieval = get_retrieval_service()
    for row in rows:
        if row["id"] in done:
            continue
        if sum(o["cost_usd"] for o in saved["outcomes"]) >= args.budget:
            break  # stop-before-next-question threshold, not a hard billing cap
        saved["in_flight"] = row["id"]
        atomic_write(args.output, saved)
        saved["outcomes"].append(await evaluate_one(args.model, row, retrieval, settings))
        saved["in_flight"] = None
        atomic_write(args.output, saved)
        last = saved["outcomes"][-1]
        if last.get("cost_incomplete") or last.get("error") in {
            "jev_unavailable",
            "answer_unavailable",
            "retrieval_unavailable",
        }:
            saved["stop_reason"] = "provider_unavailable_or_unknown_cost"
            break
    after = await corpus_snapshot(get_session_factory())
    saved["corpus_after"] = after
    saved["corpus_changed"] = before != after
    saved["summary"] = summary(saved["outcomes"], rows)
    saved["complete"] = len(saved["outcomes"]) == len(rows)
    atomic_write(args.output, saved)
    atomic_write(ledger_path, {**binding, "status": "complete" if saved["complete"] else "partial"})
    if saved["corpus_changed"]:
        raise ValueError("Corpus changed during evaluation; saved run cannot support a stable-corpus comparison")
    return saved["summary"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--previous", type=Path, default=SERVICE / "tests/eval/golden_qa.jsonl")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="openai/gpt-4.1")
    parser.add_argument("--mode", choices=["baseline", "jev"], default="baseline")
    parser.add_argument("--budget", type=float, default=0.5)
    parser.add_argument("--resume", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--run", action="store_true", help="make paid model calls")
    mode.add_argument("--preflight", action="store_true", help="read-only corpus fingerprint; no models")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(execute(args)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
