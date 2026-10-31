"""Agent answer nodes (spec 2026-10-31-agent-answer): one model researches and answers; a checker only gives
feedback and the same model revises once; code checks every citation and amount."""

import asyncio
import json
import time
from collections import Counter
from dataclasses import replace
from typing import Any

from pydantic import ValidationError

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.query import pending_question
from app.modules.tax_qa.workflows.agent_answer import (
    FIELD_GUIDE,
    MAX_NEW_PER_ROUND,
    MAX_ROUNDS,
    MAX_SEARCHES,
    AgentTurn,
    CheckResult,
    checked_options,
    has_time,
    numbered,
    passage_entry,
    quoted_chunks,
    remaining_seconds,
    render_answer,
    verify_statements,
)
from app.modules.tax_qa.workflows.nodes import retrieval as retrieval_nodes
from app.modules.tax_qa.workflows.nodes.common import (
    GENERATION_FAILED_ANSWER,
    INSUFFICIENT_CONFIDENCE_CAP,
    NO_BASIS_ANSWER,
    SUPPORT_UNCHECKED_CAVEAT,
    format_context,
    resolve_citations,
    response,
)
from app.modules.tax_qa.workflows.state import TaxQAState
from app.prompts.registry import render_prompt
from app.shared.errors import IncompleteLegalContext, JevUnavailableError, LLMError, RetrievalError
from app.shared.tracing import TraceContext

DRAFT_HEADER = ("\n\nBẢN NHÁP LƯỢT TRƯỚC CỦA BẠN (các trường hợp và truy vấn đã tìm; nguồn mới đã thêm vào cuối "
                "NGUỒN):\n")


ANSWERED_CONFIDENCE = 0.8
FLAGGED_KEPT_CAVEAT = ("Một phần nhận định bị người kiểm tra độc lập góp ý nhưng vẫn được giữ sau khi đối chiếu lại "
                       "nguồn; cần xác minh trước khi áp dụng.")
FLAGGED_UNREVISED_CAVEAT = ("Một phần nhận định bị người kiểm tra độc lập góp ý nhưng chưa được xem lại; cần xác minh "
                            "trước khi áp dụng.")


def build_response_fields(turn: AgentTurn, kept: list[dict], dropped: list[dict], review: dict | None,
                          chunks: list[dict], searches: list[dict]) -> dict[str, Any]:
    """ChatResponse fields (spec §5.4): any statement left ⇒ answered, with the question beside it (choice A)."""
    review = review or {}
    options = checked_options(turn, chunks) if turn.clarification else []
    asked: dict[str, Any] = {}
    if turn.clarification:
        # The field, not the text, is the conversation state (domain/clarification.asking): a question the model
        # did not file under a known fact still waits for the user's reply.
        asked = {"clarification": turn.clarification, "clarification_field": turn.clarification_field or "details",
                 "clarification_options": [{"choice": o["choice"], "rate": None, "label": o["label"]}
                                           for o in options] or None}
    flagged = [f["text"] for f in review.get("flagged", [])]
    flagged_kept = [t for t in flagged if t in {s["text"] for s in kept}]
    unchecked = bool(kept) and (not review or bool(review.get("failed") or review.get("skipped")))
    unrevised = bool(flagged) and not review.get("revised")
    caveats = [SUPPORT_UNCHECKED_CAVEAT] if unchecked else []
    if unrevised:
        caveats.append(FLAGGED_UNREVISED_CAVEAT)
    elif flagged_kept:
        caveats.append(FLAGGED_KEPT_CAVEAT)
    needs_expert = bool(turn.missing) or unchecked or unrevised or bool(flagged_kept)
    cited = [{"label": label, "quote": quote} for s in kept for (label, _), quote in zip(s["refs"], s["quotes"],
                                                                                         strict=True)]
    cited += [{"label": o["label"], "quote": o["quote"]} for o in options]
    base = {"citations": resolve_citations({"citations": cited}, chunks), "caveats": caveats,
            "needs_expert": needs_expert,
            "citation_check": {"agent": {"dropped": dict(Counter(d["reason"] for d in dropped)),
                                         "flagged": len(flagged), "flagged_kept": len(flagged_kept),
                                         "revised": bool(review.get("revised")),
                                         "search_rounds": sum(1 for s in searches if "added" in s)}}}
    if kept:
        return {**base, **asked, "status": "answered", "answer": render_answer(kept, turn.missing),
                "confidence": INSUFFICIENT_CONFIDENCE_CAP if needs_expert else ANSWERED_CONFIDENCE}
    if turn.clarification:
        return {**base, **asked, "status": "needs_clarification", "answer": turn.clarification,
                "confidence": INSUFFICIENT_CONFIDENCE_CAP}
    missing = "\n\nNguồn trong kho chưa có: " + "; ".join(turn.missing) if turn.missing else ""
    return {**base, "status": "insufficient_evidence", "answer": NO_BASIS_ANSWER + missing, "confidence": 0.0}


def company(state: TaxQAState) -> str:
    return json.dumps(state.get("company_context", {}), ensure_ascii=False)


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings
    deadline = settings.chat_deadline_seconds
    margin = settings.tax_qa_agent_margin_seconds
    retrieve = retrieval_nodes.make_nodes(deps, trace)["retrieve"]

    def record(node: str, payload: dict, started: float) -> None:
        if trace is not None:
            trace.record(node, started, prompt_version="v1", output_excerpt=json.dumps(payload, ensure_ascii=False))

    def bound(state: TaxQAState) -> float | None:
        """Time a step after the first model turn may take: what is left minus the margin kept for the response
        (spec 6.1). None when the graph start is unknown."""
        left = remaining_seconds(state, deadline)
        return None if left is None else max(left - margin, 0.0)

    async def search(state: TaxQAState, question: str, chunks: list[dict], searches: list,
                     room: int) -> tuple[list, int, list]:
        """Spike-2 search: each query is one retrieval lane; each new seed is expanded alone inside the room left,
        and its passages are appended after the old context (never reshaping it)."""
        lanes = [{"unit_id": f"S{i}", "request_quote": question, "query": s.query + "\n" + question,
                  "fallback_query": s.query, "keywords": [], "tax_type": s.tax_type, "requested_kinds": []}
                 for i, s in enumerate(searches[:MAX_SEARCHES], 1)]
        found = await retrieve({**state, "request_units": lanes})
        if found.get("response"):  # the retrieve node turned a store failure into its safe answer
            raise RetrievalError("search failed")
        known = {c["chunk_id"] for c in chunks}
        added, log = [], []
        for seed in found.get("candidates", []):
            if len(added) >= MAX_NEW_PER_ROUND or seed.chunk_id in known:
                continue
            try:
                passages = await deps.retrieval.expand_context([replace(seed, unit_ids=[])], room,
                                                               on_date=state.get("on_date"))
            except IncompleteLegalContext:
                log.append({"seed": seed.chunk_id, "skipped": "budget"})
                continue
            passages = [p for p in passages if p.chunk_id not in known]
            cost = sum(p.token_count for p in passages)
            if not passages or cost > room:
                log.append({"seed": seed.chunk_id, "skipped": "budget" if passages else "known"})
                continue
            room -= cost
            for p in passages:
                known.add(p.chunk_id)
                added.append(passage_entry(f"C{len(chunks) + len(added) + 1}", p))
            log.append({"seed": seed.chunk_id, "added": [p.chunk_id for p in passages]})
        return added, room, log

    async def agent_research(state: TaxQAState) -> dict[str, Any]:
        started = time.perf_counter()
        question = pending_question(state)  # the owed request plus the user's reply, not the short reply alone
        chunks = quoted_chunks(state.get("context_chunks", []))
        room = settings.max_context_tokens + settings.tax_qa_agent_extra_context_tokens - sum(
            c.get("token_count") or len(c["content"]) // 3 for c in chunks)
        # A search round must leave time for the answer turn after it; the checker and the revision have their own
        # thresholds (spec §6.1), else the second round of the spike would almost never run.
        search_need = settings.tax_qa_agent_search_seconds + settings.tax_qa_agent_call_seconds
        turns, log, previous, current = [], [], "", None
        for round_no in range(MAX_ROUNDS + 1):
            left = MAX_ROUNDS - round_no
            system, user = render_prompt(
                "agent_answer", "v1", fields=FIELD_GUIDE, on_date=state["on_date"], company=company(state),
                question=question,
                rounds_left=f"{left}" + (" (không còn lượt tìm: searches phải là [])" if not left else ""),
                previous=previous, context=format_context(numbered(chunks)))
            step = time.perf_counter()
            try:
                # The first turn is unbounded here (the outer deadline covers it; without it there is nothing to
                # answer with); later turns must leave the margin.
                current = await asyncio.wait_for(deps.gateway.structured_completion(
                    "answer", system, user, AgentTurn, trace=trace, node_name="agent_research", prompt_version="v1"),
                    timeout=bound(state) if turns else None)
            except (LLMError, ValidationError, TimeoutError) as exc:
                if not turns and isinstance(exc, TimeoutError):
                    raise
                record("agent_research_failed", {"round": round_no, "error": type(exc).__name__}, step)
                if not turns:
                    return {"response": response(state, answer=GENERATION_FAILED_ANSWER, status="error",
                                                 error_code="answer_unavailable")}
                current = AgentTurn.model_validate(turns[-1])  # the last turn the model completed
                break
            turns.append(current.model_dump())
            if not current.searches or not left:
                break
            if not has_time(state, deadline, search_need):
                log.append({"round": round_no + 1, "skipped": "time_budget"})
                break
            step = time.perf_counter()
            try:
                added, room, steps = await asyncio.wait_for(
                    search(state, question, chunks, current.searches, room), timeout=bound(state))
            except TimeoutError:
                record("agent_search_failed", {"round": round_no + 1, "error": "timeout"}, step)
                log.append({"round": round_no + 1, "failed": "timeout"})
                break
            except JevUnavailableError:
                log.append({"round": round_no + 1, "failed": "jev"})
                break
            except (RetrievalError, OSError):
                log.append({"round": round_no + 1, "failed": "retrieval"})
                break
            log.append({"round": round_no + 1, "searches": [s.model_dump() for s in current.searches],
                        "added": [f"{c['label']} {c['document_number']} | {c['structure_path']}" for c in added],
                        "log": steps, "seconds": round(time.perf_counter() - step, 1)})
            chunks = [*chunks, *added]
            previous = DRAFT_HEADER + json.dumps(
                {"cases": [c.model_dump() for c in current.cases],
                 "searches_done": [s.model_dump() for s in current.searches],
                 "found": [c["label"] for c in added] or "không thêm được đoạn mới"}, ensure_ascii=False)
        # Every turn in full: a 500-character model-output excerpt hid the cases and missing list (DIAGNOSIS 31/10).
        record("agent_research", {"turns": len(turns), "searches": log, "context": len(chunks),
                                  "turn_outputs": turns}, started)
        return {"agent_chunks": chunks, "agent_turns": turns, "agent_turn": current.model_dump(),
                "agent_searches": log}

    async def agent_check(state: TaxQAState) -> dict[str, Any]:
        started = time.perf_counter()
        question = pending_question(state)
        current = AgentTurn.model_validate(state["agent_turn"])
        chunks = state["agent_chunks"]
        kept, dropped = verify_statements(current, chunks, question)
        review = None
        if kept and not has_time(state, deadline, settings.tax_qa_agent_check_seconds):
            review = {"skipped": "time_budget", "flagged": []}
        elif kept:
            listing = "\n\n".join(f"Statement {n}: {s['text']}\nCâu nguồn được trích:\n"
                                  + "\n".join(f"- {q}" for q in s["quotes"]) for n, s in enumerate(kept, 1))
            system, user = render_prompt("agent_check", "v1", question=question, company=company(state),
                                         statements=listing)
            try:
                result = await asyncio.wait_for(deps.gateway.structured_completion(
                    "verify", system, user, CheckResult, trace=trace, node_name="agent_check", prompt_version="v1"),
                    timeout=bound(state))
            except (LLMError, ValidationError, TimeoutError) as exc:
                record("agent_check_failed", {"error": type(exc).__name__}, started)
                review = {"failed": True, "flagged": []}
            else:
                # Feedback only: a flag is sent back to the model that holds the whole task, never deleted here.
                flags = [v for v in result.verdicts if not v.supported and 1 <= v.statement <= len(kept)]
                review = {"verdicts": [v.model_dump() for v in result.verdicts], "revised": False,
                          "flagged": [{"statement": v.statement, "text": kept[v.statement - 1]["text"],
                                       "problem": v.problem} for v in flags]}
        record("agent_check", {"kept": len(kept), "dropped": [d["reason"] for d in dropped],
                               "flagged": len((review or {}).get("flagged", [])),
                               "checker": "skipped" if review and review.get("skipped")
                               else "failed" if review and review.get("failed") else "ran" if review else "none"},
               started)
        return {"agent_kept": kept, "agent_dropped": dropped, "agent_review": review}

    async def agent_revise(state: TaxQAState) -> dict[str, Any]:
        started = time.perf_counter()
        question = pending_question(state)
        review = state["agent_review"]
        if not has_time(state, deadline, settings.tax_qa_agent_call_seconds):
            record("agent_revise", {"skipped": "time_budget"}, started)
            return {"agent_review": {**review, "revise_skipped": "time_budget"}}
        chunks = state["agent_chunks"]
        notes = "\n".join(f"- Statement {f['statement']} «{f['text']}»: {f['problem']}" for f in review["flagged"])
        system, user = render_prompt(
            "agent_revise", "v1", fields=FIELD_GUIDE, on_date=state["on_date"], company=company(state),
            question=question, previous=json.dumps(state["agent_turn"], ensure_ascii=False), notes=notes,
            context=format_context(numbered(chunks)))
        try:
            revised = await asyncio.wait_for(deps.gateway.structured_completion(
                "answer", system, user, AgentTurn, trace=trace, node_name="agent_revise", prompt_version="v1"),
                timeout=bound(state))
        except (LLMError, ValidationError, TimeoutError) as exc:
            record("agent_revise", {"failed": type(exc).__name__}, started)
            return {"agent_review": {**review, "revise_failed": True}}
        kept, dropped = verify_statements(revised, chunks, question)
        record("agent_revise", {"kept": len(kept), "dropped": [d["reason"] for d in dropped],
                               "turn_output": revised.model_dump()}, started)
        return {"agent_turn": revised.model_dump(), "agent_turns": [*state.get("agent_turns", []),
                                                                    revised.model_dump()],
                "agent_kept": kept, "agent_dropped": dropped, "agent_review": {**review, "revised": True}}

    async def agent_respond(state: TaxQAState) -> dict[str, Any]:
        started = time.perf_counter()
        result = build_response_fields(AgentTurn.model_validate(state["agent_turn"]), state.get("agent_kept", []),
                                       state.get("agent_dropped", []), state.get("agent_review"),
                                       state["agent_chunks"], state.get("agent_searches", []))
        record("agent_respond", {"status": result["status"]}, started)
        return {"response": response(state, **result)}

    return {"agent_research": agent_research, "agent_check": agent_check, "agent_revise": agent_revise,
            "agent_respond": agent_respond}
