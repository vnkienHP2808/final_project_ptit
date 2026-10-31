"""Read-only saved-run/trace audit; no generation, embeddings or paid requests."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from sqlalchemy import select

from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import AITrace, ChatMessage, LegalChunk
from app.modules.tax_qa.domain.citations import quote_in_source, split_claims, text_labels

TRACE_FIELDS = ("node_name", "model_name", "prompt_version", "input_tokens", "output_tokens", "estimated_cost",
                "duration_ms", "used_fallback", "input_excerpt", "output_excerpt")


async def audit(run_paths: list[Path], snapshot: Path):
    report = {"mode": "saved_trace_audit", "new_paid_calls": 0, "runs": [],
              "limitation": "Trace costs are estimates; DB does not persist cost_known; legal quality requires review."}
    frozen = json.loads(snapshot.read_text(encoding="utf-8"))["sources"]
    report["source_snapshot_matches"] = all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == h
                                            for p, h in frozen.items())
    async with get_session_factory()() as session:
        for path in run_paths:
            saved = json.loads(path.read_text(encoding="utf-8"))
            by_id = {c["id"]: c for c in saved["cases"]}
            run = {"source": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "cases": []}
            for item in saved["results"]:
                response = item.get("response", {})
                trace_id = response.get("trace_id")
                events = (await session.scalars(select(AITrace).where(AITrace.trace_id == trace_id)
                                               .order_by(AITrace.created_at, AITrace.id))).all() if trace_id else []
                question = by_id[item["id"]]["request"]["question"]
                actual = await session.scalar(select(ChatMessage.content).where(
                    ChatMessage.session_id == item["session_id"], ChatMessage.role == "user"
                ).order_by(ChatMessage.created_at).limit(1))
                quote_checks = []
                for citation in response.get("citations", []):
                    chunk = await session.get(LegalChunk, citation["chunk_id"])
                    quote_checks.append(bool(chunk and quote_in_source(citation["quote"], chunk.content)))
                claims = split_claims(response.get("answer", ""))
                run["cases"].append({
                    "id": item["id"], "trace_id": trace_id, "status": response.get("status"),
                    "elapsed_seconds": item["elapsed_seconds"], "server_question_exact_match": actual == question,
                    "quotes_match_db": bool(quote_checks) and all(quote_checks),
                    "claims": len(claims), "claims_without_inline_source": sum(not text_labels(t) for t in claims),
                    "estimated_cost": sum(e.estimated_cost for e in events),
                    "trace": [{k: getattr(e, k) for k in TRACE_FIELDS} for e in events],
                })
            run["estimated_cost"] = sum(row["estimated_cost"] for row in run["cases"])
            report["runs"].append(run)
    report["total_chat_estimated_cost"] = sum(run["estimated_cost"] for run in report["runs"])
    await get_engine().dispose()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, nargs="+", required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = asyncio.run(audit(args.runs, args.snapshot))
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
    print(json.dumps({"runs": len(report["runs"]), "snapshot_matches": report["source_snapshot_matches"],
                      "estimated_cost": report["total_chat_estimated_cost"]}))


if __name__ == "__main__":
    main()
