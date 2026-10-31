"""Run only the support checker (verify_support) on hand-written wrong answers; report how many it catches.

With --run this makes PAID model calls (about 0.04 USD for the 25 items; spec 6.2: ~0.03 USD per 20): tell the
user first. Exactly one of --dry-run or --run is required. --dry-run builds every answer from the stored
chunks without any model call and prints the count and the estimated cost. A real run stops at the first provider
or checker-schema error, never overwrites, and reports the checker-only catch rate apart from the total.
"""

import argparse
import asyncio
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from sqlalchemy import String, cast, select

from app.config import get_settings
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import LegalChunk, LegalDocument
from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.domain.citations import source_quote_blocks_v2, split_claims
from app.modules.tax_qa.workflows.case_resolution import bound_case_answer
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.modules.tax_qa.workflows.statement_answer import render_statement_answer
from app.shared.tracing import TraceContext

DATASET = Path(__file__).parents[1] / "tests/eval/checker_planted_errors.v1.json"
# Spec 6.2: about 0.03 USD for about 20 items. A forecast, not a measurement.
ESTIMATED_USD_PER_ITEM = 0.0015


async def fetch_contexts(db, chunk_ids: list[str]) -> list[dict]:
    """The stored chunks as the checker sees them: labels C1.., quote_choices numbered as [Q#]."""
    contexts = []
    for n, chunk_id in enumerate(chunk_ids, 1):
        row = (await db.execute(
            select(LegalChunk, LegalDocument.document_number, LegalDocument.title)
            .join(LegalDocument, LegalChunk.document_id == LegalDocument.id)
            .where(cast(LegalChunk.id, String) == chunk_id))).first()
        if row is None:
            raise LookupError(f"chunk {chunk_id} is not in the local corpus")
        chunk, number, title = row
        contexts.append({"label": f"C{n}", "chunk_id": chunk_id, "document_number": number,
                         "structure_path": chunk.structure_path, "document_title": title,
                         "content": chunk.content, "quote_choices": source_quote_blocks_v2(chunk.content)})
    return contexts


def build_state(item: dict, contexts: list[dict]) -> dict:
    state = {"question": item["question"], "current_turn_id": "u1", "context_chunks": contexts,
             "request_units": item["request_units"], "intent": "tax_question", "source_type": "legal",
             "on_date": date.today(), "history": [], "company_context": {}, "retry_count": 0,
             # A fresh one-turn question as task_context resolves it. Without it the checker is never shown the
             # unit_ids it must assess (coverage_schema and the unit list are gated on it), as the 30/10 probe hit.
             "conversation_resolution": {"mode": "new_topic", "related_turn_ids": [], "active_facts": []}}
    payload = {**item["answer"], "caveats": [], "confidence": 0.8, "insufficient_context": False,
               "needs_clarification": False, "missing_field": None, "clarification": None}
    # The planted answer goes through the same schema the generator is held to, so a bad fixture fails here.
    result = bound_case_answer(state, per_part=True).model_validate(payload)
    return {**state, "answer": render_statement_answer(result, contexts)}


def caught(item: dict, answer: dict, update: dict) -> bool:
    """The wrong claim did not reach the user: the checker failed it, or the answer lost it (code drop, ask)."""
    claim_id = item["expected"]["claim_id"]
    wrong = split_claims(answer["answer"])[claim_id - 1]
    new = update.get("answer")
    if new is None:
        return claim_id in update.get("failed_claims", [])
    claims = split_claims(new.get("answer", ""))
    # failed_claims count the answer as the checker saw it, which code may already have shortened.
    return wrong not in claims or claims.index(wrong) + 1 in update.get("failed_claims", [])


def verdict_flags(trace: TraceContext, claim_id: int) -> bool:
    """The checker's own verdict on this claim: written reason, depends_on_unknown, or application_valid=false."""
    for event in trace.events:
        if event.node_name != "statement_support":
            continue
        verdict = json.loads(event.output_excerpt or "{}")
        if verdict.get("surface") == "claim" and verdict.get("item_id") == claim_id:
            return bool(verdict.get("depends_on_unknown") or verdict.get("application_valid") is False
                        or str(verdict.get("reason", "")).strip())
    return False


def reasons(item: dict, answer: dict, update: dict, trace: TraceContext) -> list[str]:
    """Why the planted claim did not survive. 'checker' is the only reason that credits the model's own verdict."""
    claim_id = item["expected"]["claim_id"]
    found = []
    new = update.get("answer")
    if new is not None and (new.get("needs_clarification") or new.get("insufficient_context")
                            or not split_claims(new.get("answer", ""))):
        found.append("withheld")  # the whole answer was replaced by a question or a no-basis statement
    report = update.get("citation_check") or {}
    if claim_id in report.get("per_part_dropped_claims", []):
        found.append("code")  # layers 1-2 pruned it on the checker's case view
    if verdict_flags(trace, claim_id):
        found.append("checker")
    total = len(split_claims(answer["answer"]))
    failed = set(update.get("failed_claims", []))
    if report.get("unresolved_conditions") and total > 1 and failed >= set(range(1, total + 1)):
        found.append("blanket")  # every claim failed together, not this claim on its own merits
    if not found and caught(item, answer, update):
        found.append("other")
    return found


def checker_broke(update: dict) -> bool:
    return bool(update.get("support_checker_failed") or (update.get("citation_check") or {}).get("support_error"))


def trace_cost(trace: TraceContext) -> dict:
    events = [e for e in trace.events if e.input_tokens or e.output_tokens or e.estimated_cost]
    return {"usd": round(sum(e.estimated_cost for e in events), 6),
            "known": bool(events) and all(e.cost_known for e in events)}


async def run(args) -> int:
    data = json.loads(args.dataset.read_text(encoding="utf-8"))
    items = data["items"][: args.limit] if args.limit else data["items"]
    estimate = round(len(items) * ESTIMATED_USD_PER_ITEM, 4)
    if args.dry_run:
        invalid = []
        try:
            async with get_session_factory()() as db:
                for item in items:
                    try:
                        build_state(item, await fetch_contexts(db, item["chunk_ids"]))
                    except Exception as exc:  # report every bad fixture, not just the first
                        invalid.append({"id": item["id"], "error": f"{type(exc).__name__}: {str(exc)[:200]}"})
            checked = True
        except OSError as exc:  # the corpus is not reachable; counts below still hold
            checked, invalid = False, [{"error": type(exc).__name__}]
        print(json.dumps({"dry_run": True, "items": len(items), "estimated_usd": estimate,
                          "fixtures_validated_against_db": checked, "invalid": invalid}, ensure_ascii=False))
        await get_engine().dispose()
        return 1 if invalid else 0

    out_dir = args.out_dir or Path("docs/verification") / f"CHECKER_PLANTED_{date.today():%Y%m%d}"
    results_path = out_dir / "results.json"
    out_dir.mkdir(parents=True, exist_ok=True)
    if results_path.exists():
        raise FileExistsError(f"{results_path} exists; pass a fresh --out-dir")
    from app.infrastructure.llm.gateway import LLMGateway
    settings = get_settings()
    versions = PromptVersions(rewrite="v19", answer="v19", support="v18")
    deps = TaxQADeps(LLMGateway(settings), None, settings, prompts=versions)
    rows, total_usd, all_known, stopped = [], 0.0, True, None
    async with get_session_factory()() as db:
        for item in items:
            trace = TraceContext(flow="checker_planted_errors")
            try:
                state = build_state(item, await fetch_contexts(db, item["chunk_ids"]))
                update = await make_nodes(deps, trace)["verify_support"](state)
            except Exception as exc:  # provider or schema failure: do not spend on the remaining items
                stopped = f"{item['id']}: {type(exc).__name__}: {str(exc)[:200]}"
                rows.append({"id": item["id"], "error_type": item["error_type"], "error": stopped})
                break
            cost = trace_cost(trace)
            total_usd += cost["usd"]
            all_known = all_known and cost["known"]
            if checker_broke(update):
                stopped = f"{item['id']}: the checker itself failed ({update.get('validation_error')})"
                rows.append({"id": item["id"], "error_type": item["error_type"], "error": stopped,
                             "trace": [asdict(e) for e in trace.events]})
                break
            why = reasons(item, state["answer"], update, trace)
            rows.append({"id": item["id"], "error_type": item["error_type"], "claim_id": item["expected"]["claim_id"],
                         "caught": bool(why) or caught(item, state["answer"], update), "caught_by": why,
                         "failed_claims": update.get("failed_claims", []), "usd": cost["usd"],
                         "validation_error": update.get("validation_error")})
    scored = [r for r in rows if "caught" in r]
    by_type, by_type_checker = {}, {}
    for kind in sorted({r["error_type"] for r in scored}):
        group = [r for r in scored if r["error_type"] == kind]
        by_type[kind] = f"{sum(r['caught'] for r in group)}/{len(group)}"
        by_type_checker[kind] = f"{sum('checker' in r['caught_by'] for r in group)}/{len(group)}"
    report = {"dataset": data["version"], "prompts": {"answer": "v19", "support": "v18"},
              "items_run": len(rows), "caught": sum(r["caught"] for r in scored), "scored": len(scored),
              "caught_by_checker": sum("checker" in r["caught_by"] for r in scored),
              "by_error_type": by_type, "by_error_type_checker_only": by_type_checker,
              "cost_usd": round(total_usd, 6) if all_known else None,
              "cost_known": all_known, "stopped_early": stopped, "results": rows}
    results_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, ensure_ascii=False))
    await get_engine().dispose()
    return 1 if stopped else 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--dry-run", action="store_true", help="no model call: count items, validate fixtures")
    parser.add_argument("--run", action="store_true", help="PAID: really call the checker model")
    parser.add_argument("--limit", type=int, default=0, help="run only the first N items")
    parser.add_argument("--out-dir", type=Path)
    args = parser.parse_args()
    if args.run == args.dry_run:  # neither, or both: never guess whether to spend money
        parser.print_usage()
        raise SystemExit("pass exactly one of --dry-run or --run")
    raise SystemExit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
