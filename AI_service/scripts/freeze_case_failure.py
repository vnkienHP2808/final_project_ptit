"""Freeze existing paid-run sources/answer for offline replay; read-only, no provider calls."""

import asyncio
import hashlib
import json
from pathlib import Path

from sqlalchemy import select

from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import LegalChunk, LegalDocument


async def main():
    run_path = Path("docs/verification/TASK_CONTEXT_SINGLE_SCHEMA_FIX_RERUN_20261028.json")
    run = json.loads(run_path.read_text(encoding="utf-8"))
    turn = run["turns"][0]
    chunks = [json.loads(t["output_excerpt"]) for t in turn["traces"] if t["node"] == "retrieval_context_chunk"]
    context = []
    async with get_session_factory()() as db:
        for item in chunks:
            row = (await db.execute(select(LegalChunk.content, LegalDocument.document_number, LegalDocument.title).join(
                LegalDocument, LegalDocument.id == LegalChunk.document_id).where(
                    LegalChunk.id == item["chunk_id"]))).one()
            assert hashlib.sha256(row.content.encode()).hexdigest() == item["sha256"], item["chunk_id"]
            context.append({**item, "content": row.content, "context_role": item["role"], "document_title": row.title})
    frame = next(json.loads(t["output_excerpt"]) for t in turn["traces"] if t["node"] == "task_context_binding")
    seed = json.loads(Path(".run/task-context-single-schema-fix.seed.json").read_text(encoding="utf-8"))
    response = seed["turns"][0]["response"]
    question = seed["turns"][0]["request"]["question"]
    uid = response["_user_message_id"]
    assert frame["root_turn_ids"] == [uid]
    fixture = {"kind": "immutable_source_replay_of_existing_failure", "provider_calls": 0,
        "baseline_path": str(run_path), "baseline_sha256": hashlib.sha256(run_path.read_bytes()).hexdigest(),
        "state": {"question": turn["request"]["question"], "current_turn_id": "case-replay-current",
            "company_context": turn["request"]["company_context"], "source_type": "legal", "intent": "tax_question",
            "conversation_memory": response["_conversation_state"], "selected_products":
            response["_conversation_state"]["product_selection"]["products"], "context_chunks": context,
            "history": [{"role": "user", "message_id": uid, "content": question},
                        {"role": "assistant", "content": response["answer"],
                         "conversation_state": response["_conversation_state"]}],
            "request_units": [{"unit_id": "U1", "application_intent": "apply_to_case",
                "request_quote": turn["request"]["question"], "query": "Thuế GTGT đối với trà xanh nhập khẩu?"}]},
        "baseline_response": turn["response"], "baseline_trace_id": turn["response"]["trace_id"]}
    path = Path("tests/fixtures/product_case_failure_20261028.json")
    path.parent.mkdir(exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(fixture, stream, ensure_ascii=False, indent=2)
    print(json.dumps({"chunks_verified": len(context), "provider_calls": 0, "fixture": str(path)}))
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
