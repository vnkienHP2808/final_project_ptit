"""Measure how dialogue and business questions are routed, and how fast dialogue is answered.

Modes (plan docs/plans/2026-11-13-conversation-fast-path.md):
  router  in-process: only the routing step(s) for every case (JEV or the intent LLM, plus the local screen when
          TAX_QA_CONVERSATION_FAST_PATH_ENABLED). One small paid call per case; no retrieval, no answer.
  http    real /ai/chat on a running server, a fresh session per case and repetition, history seeded from the
          case without model calls. Business cases here run the whole tax path (slow, more expensive): pass
          --groups social to time dialogue only.

Makes live model calls and may incur provider charges. Output files are never overwritten.
"""

import argparse
import asyncio
import json
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import select

from app.auth import create_internal_token
from app.config import get_settings


def cases(path: Path, groups: set[str] | None, ids: set[str] | None) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [c for c in data["cases"] if (not groups or c["group"] in groups) and (not ids or c["id"] in ids)]


def pairs(history: list[dict]) -> list[tuple[dict, dict]]:
    return [(history[i], history[i + 1]) for i in range(0, len(history) - 1, 2)]


def saved_exchanges(history: list[dict]) -> list[tuple[str, str, dict]]:
    """(user message id, question, saved reply) as ChatService stores them: each reply carries the outcome of its
    request in conversation_state, which is what tells a later turn whether something is still pending."""
    exchanges = []
    for user, assistant in pairs(history):
        turn_id = str(uuid4())
        exchanges.append((turn_id, user["content"], {
            "_user_message_id": turn_id, "answer": assistant["content"],
            "clarification": assistant.get("clarification"), "intent": "tax_question", "confidence": 0.9,
            "_conversation_state": {"version": 1, "facts": [], "requests": [
                {"turn_id": turn_id, "question": user["content"], "status": assistant.get("status", "answered"),
                 "clarification": assistant.get("clarification")}]}}))
    return exchanges


def saved_history(history: list[dict]) -> list[dict]:
    """The same history as recent_history() returns it to the graph."""
    messages = []
    for turn_id, question, reply in saved_exchanges(history):
        messages += [{"role": "user", "content": question, "message_id": turn_id},
                     {"role": "assistant", "content": reply["answer"], "clarification": reply["clarification"],
                      "conversation_state": reply["_conversation_state"]}]
    return messages


def branch(intent: str | None) -> str:
    return "conversation" if intent == "conversation" else "business"


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, max(0, round(q * len(ordered) + 0.5) - 1))], 3)


def summary(rows: list[dict], latency_key: str) -> dict:
    ok = [r for r in rows if "error" not in r]
    social = [r[latency_key] for r in ok if r["expected"] == "conversation"]
    return {
        "cases": len(rows), "errors": len(rows) - len(ok),
        "routed_correctly": sum(r["branch"] == r["expected"] for r in ok),
        "business_answered_as_dialogue": [r["id"] for r in ok if r["expected"] == "business"
                                          and r["branch"] == "conversation"],
        "dialogue_sent_to_business": [r["id"] for r in ok if r["expected"] == "conversation"
                                      and r["branch"] == "business"],
        "dialogue_latency_s": {"n": len(social), "p50": percentile(social, 0.5), "p90": percentile(social, 0.9),
                               "max": max(social) if social else None,
                               "mean": round(statistics.mean(social), 3) if social else None},
        "cost_usd": round(sum(r.get("cost_usd", 0) for r in rows), 6),
    }


def settings_snapshot(settings) -> dict:
    return {"enable_jev": settings.enable_jev, "model_intent": settings.model_intent,
            "model_conversation": getattr(settings, "model_conversation", settings.model_answer),
            "fast_path": getattr(settings, "tax_qa_conversation_fast_path_enabled", False)}


async def run_router(args, selected: list[dict]) -> dict:
    from app.bootstrap import get_conversation_screen, get_gateway, get_jev_guard, get_retrieval_service
    from app.modules.tax_qa.workflows.nodes import TaxQADeps, make_nodes
    from app.shared.tracing import TraceContext

    settings = get_settings()
    deps = TaxQADeps(gateway=get_gateway(), retrieval=get_retrieval_service(), settings=settings,
                     jev=get_jev_guard(), conversation_screen=get_conversation_screen())
    rows = []
    for case in selected:
        trace = TraceContext(flow="tax_qa", session_id=f"routing-{uuid4()}")
        nodes = make_nodes(deps, trace)
        state = {"question": case["question"], "history": saved_history(case.get("history", [])), "company_context": {},
                 "conversation_memory": {}, "selected_products": [], "product_candidates": []}
        started = time.perf_counter()
        update: dict = {}
        if "screen_conversation" in nodes:
            update = await nodes["screen_conversation"](state)
        if not update.get("intent"):
            update = {**update, **await nodes["classify_intent"]({**state, **update})}
        row = {"id": case["id"], "group": case["group"], "expected": case["expected"],
               "intent": update.get("intent"), "branch": branch(update.get("intent")),
               "screen": update.get("conversation_screen"),
               "latency_s": round(time.perf_counter() - started, 3),
               "events": [{"node": e.node_name, "model": e.model_name, "duration_ms": e.duration_ms,
                           "cost_usd": e.estimated_cost} for e in trace.events],
               "cost_usd": sum(e.estimated_cost or 0 for e in trace.events)}
        if update.get("response"):
            row["error"] = update["response"].get("error_code")
        rows.append(row)
        print(json.dumps({k: row[k] for k in ("id", "expected", "branch", "latency_s")}, ensure_ascii=False),
              flush=True)
    return {"rows": rows, "summary": summary(rows, "latency_s")}


async def run_http(args, selected: list[dict]) -> dict:
    from app.infrastructure.persistence.chat_repository import get_or_create_session, save_exchange
    from app.infrastructure.persistence.database import get_session_factory
    from app.infrastructure.persistence.models import AITrace

    settings = get_settings()
    headers = {"Authorization": f"Bearer {create_internal_token(settings)}"}
    rows = []
    async with httpx.AsyncClient(base_url=args.base_url, headers=headers, timeout=args.timeout,
                                 trust_env=False) as client:
        ready = (await client.get("/ready", timeout=10)).json()
        for rep in range(1, args.repeat + 1):
            for case in selected:
                session_id = f"routing-{uuid4()}"
                if case.get("history"):
                    async with get_session_factory()() as db:
                        await get_or_create_session(db, session_id, None, {}, case["history"][0]["content"])
                        for _, question, reply in saved_exchanges(case["history"]):
                            await save_exchange(db, session_id, question, reply)
                        await db.commit()
                started = time.perf_counter()
                row = {"id": case["id"], "rep": rep, "group": case["group"], "expected": case["expected"]}
                try:
                    reply = await client.post("/ai/chat", json={"session_id": session_id,
                                                                "question": case["question"], "company_context": {}})
                    reply.raise_for_status()
                    body = reply.json()
                except Exception as exc:  # noqa: BLE001 - recorded, the run goes on
                    row.update(error=type(exc).__name__, latency_s=round(time.perf_counter() - started, 3),
                               branch="error")
                    rows.append(row)
                    continue
                row.update(latency_s=round(time.perf_counter() - started, 3), status=body.get("status"),
                           intent=body.get("intent"), branch=branch(body.get("intent")),
                           server_timing=reply.headers.get("server-timing"), answer=body.get("answer"))
                async with get_session_factory()() as db:
                    traces = list(await db.scalars(select(AITrace).where(AITrace.trace_id == body["trace_id"])
                                                   .order_by(AITrace.created_at)))
                row["events"] = [{"node": t.node_name, "model": t.model_name, "duration_ms": t.duration_ms,
                                  "input_tokens": t.input_tokens, "output_tokens": t.output_tokens,
                                  "cost_usd": t.estimated_cost, "used_fallback": t.used_fallback}
                                 for t in traces]
                row["cost_usd"] = sum(t.estimated_cost or 0 for t in traces)
                if body.get("status") == "error":
                    row["error"] = body.get("error_code")
                rows.append(row)
                print(json.dumps({k: row.get(k) for k in ("id", "rep", "expected", "branch", "latency_s",
                                                          "cost_usd")}, ensure_ascii=False), flush=True)
    return {"ready": ready, "rows": rows, "summary": summary(rows, "latency_s")}


async def main_async(args):
    selected = cases(args.cases, set(args.groups.split(",")) if args.groups else None,
                     set(args.ids.split(",")) if args.ids else None)
    record = {"label": args.label, "mode": args.mode, "cases_file": str(args.cases).replace("\\", "/"),
              "started_at_utc": datetime.now(UTC).isoformat(), "settings": settings_snapshot(get_settings())}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:  # never overwrite a measurement
        json.dump(record, stream)
    record.update(await (run_router if args.mode == "router" else run_http)(args, selected))
    record["finished_at_utc"] = datetime.now(UTC).isoformat()
    args.output.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"label": args.label, **record["summary"]}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("router", "http"), required=True)
    parser.add_argument("--cases", type=Path, default=Path("tests/eval/conversation_routing.v1.json"))
    parser.add_argument("--groups", help="comma list: social,business,mixed")
    parser.add_argument("--ids", help="comma list of case ids")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--base-url", default="http://127.0.0.1:8001")
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--label", required=True)
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(main_async(parser.parse_args()))
