"""Code evaluators for LangSmith experiments (Việc còn dở B3; 0 USD, no model call).

`outputs` is a chat reply (`ChatResponse`: citations, intent, confidence, clarification, trace_id), `reference_outputs`
an example of `smallbiz-golden-qa` (tests/eval/langsmith_datasets.py). The citation and refusal rules are those of
run_eval.py, so a LangSmith score and an old run_eval report mean the same thing.

    from langsmith import evaluate
    evaluate(target, data="smallbiz-golden-qa",
             evaluators=[*GOLDEN_EVALUATORS, trace_cost(db_trace_lookup())])

Cost and model time come from ai_traces (the app's own record; OpenRouter costs are not in LangSmith), looked up by
the reply's trace_id. Latency of the whole turn is LangSmith's own run latency.
"""

import asyncio
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from tests.eval.run_eval import GoldenItem, cites_expected, is_refusal


def _expects_refusal(reference_outputs: dict) -> bool:
    # run_eval.load_items: a question to clarify counts as one the assistant must not answer outright
    return bool(reference_outputs.get("must_refuse") or reference_outputs.get("needs_clarification"))


def _item(reference_outputs: dict, doc: str | None, path: str | None) -> GoldenItem:
    return GoldenItem(id="", question="", expected_document=doc, expected_path=path,
                      must_refuse=_expects_refusal(reference_outputs))


def cites_expected_doc(outputs: dict, reference_outputs: dict) -> dict:
    """A citation of the expected document at (or under) the expected path; not scored on refusal rows."""
    if _expects_refusal(reference_outputs):
        return {"key": "cites_expected", "score": None, "comment": "câu phải từ chối/hỏi lại: không chấm trích dẫn"}
    item = _item(reference_outputs, reference_outputs.get("expected_doc"), reference_outputs.get("expected_path"))
    return {"key": "cites_expected", "score": int(cites_expected(item, outputs))}


def cites_any_expected(outputs: dict, reference_outputs: dict) -> dict:
    """As cites_expected, but the secondary sources of the row also count."""
    if _expects_refusal(reference_outputs):
        return {"key": "cites_any_expected", "score": None, "comment": "câu phải từ chối/hỏi lại"}
    pairs = [(reference_outputs.get("expected_doc"), reference_outputs.get("expected_path")),
             *zip(reference_outputs.get("secondary_docs") or [], reference_outputs.get("secondary_paths") or [],
                  strict=False)]
    hit = any(cites_expected(_item(reference_outputs, doc, path), outputs) for doc, path in pairs if doc)
    return {"key": "cites_any_expected", "score": int(hit)}


def refusal_correct(outputs: dict, reference_outputs: dict) -> dict:
    """Refused (or asked back) exactly when the row expects it."""
    refused, expected = is_refusal(outputs), _expects_refusal(reference_outputs)
    return {"key": "refusal_correct", "score": int(refused == expected),
            "comment": f"từ chối={refused}, cần từ chối={expected}"}


GOLDEN_EVALUATORS = [cites_expected_doc, cites_any_expected, refusal_correct]

# trace_id -> one (estimated_cost, duration_ms) per ai_traces row of that turn
TraceLookup = Callable[[str], Sequence[tuple[float, int]]]


def trace_cost(lookup: TraceLookup) -> Callable[[dict], dict]:
    """Evaluator: model cost (USD), summed model time (ms) and model calls of the turn, from ai_traces."""

    def ai_traces_cost(outputs: dict) -> dict:
        trace_id = outputs.get("trace_id")
        rows = list(lookup(trace_id)) if trace_id else []
        if not rows:
            note = "không có trace_id" if not trace_id else "ai_traces không có dòng nào"
            return {"results": [{"key": k, "score": None, "comment": note}
                                for k in ("cost_usd", "llm_ms", "llm_calls")]}
        return {"results": [{"key": "cost_usd", "score": round(sum(c for c, _ in rows), 6)},
                            {"key": "llm_ms", "score": sum(ms for _, ms in rows)},
                            {"key": "llm_calls", "score": len(rows)}]}

    return ai_traces_cost


def db_trace_lookup(database_url: str | None = None) -> TraceLookup:
    """Read ai_traces of the AI database (DATABASE_URL). Each lookup runs in its own thread and event loop, so it
    works from evaluate() and from aevaluate() alike."""
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.config import get_settings
    from app.infrastructure.persistence.models import AITrace

    url = database_url or get_settings().database_url

    async def fetch(trace_id: str) -> list[tuple[float, int]]:
        engine = create_async_engine(url)
        try:
            async with engine.connect() as conn:
                rows = await conn.execute(select(AITrace.estimated_cost, AITrace.duration_ms)
                                          .where(AITrace.trace_id == trace_id))
                return [(float(cost or 0), int(ms or 0)) for cost, ms in rows]
        finally:
            await engine.dispose()

    def lookup(trace_id: str) -> list[tuple[float, int]]:
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, fetch(trace_id)).result()

    return lookup


def evaluate_saved(outputs_by_row: dict[str, dict], examples: Sequence[Any],
                   evaluators: Sequence[Callable[..., dict]] = tuple(GOLDEN_EVALUATORS)) -> dict[str, dict]:
    """Score saved replies offline, without LangSmith: row id -> {key: score}. For checking the evaluators against an
    old run_eval report before trusting them in an experiment."""
    out: dict[str, dict] = {}
    for example in examples:
        row_id = example.metadata["row_id"]
        if row_id not in outputs_by_row:
            continue
        scores: dict[str, Any] = {}
        for evaluator in evaluators:
            result = evaluator(outputs_by_row[row_id], example.outputs)
            for one in result.get("results", [result]):
                scores[one["key"]] = one["score"]
        out[row_id] = scores
    return out
