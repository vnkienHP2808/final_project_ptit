"""Smoke test: the same 3 representative dev questions through the full tax Q&A graph with each candidate answer model.

    uv run --no-sync python -m tests.eval.smoke_generators [--models a,b,c]

Only the `answer` route changes (no fallback model, so a failure is visible instead of silently served by another
model). Intent, rewrite and retrieval are identical for every candidate. Output: `results/smoke_generators.json`
and a comparison table on stdout.
"""

import argparse
import asyncio
import json
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from sqlalchemy import select

from app.config import get_settings
from app.db import get_session_factory
from app.graphs.tax_qa.citations import normalize
from app.graphs.tax_qa.graph import TaxQADeps, run_tax_qa
from app.models.ai_tables import LegalChunk
from app.services.embedding import EmbeddingService
from app.services.llm_gateway import LLMGateway, ModelRoute
from app.services.reranker import get_reranker
from app.services.retrieval import RetrievalService
from app.tracing import TraceContext
from tests.eval.capture import CapturingRetrieval

HERE = Path(__file__).parent
OUT = HERE / "results" / "smoke_generators.json"
CANDIDATES = ["anthropic/claude-sonnet-4.5", "openai/gpt-4.1", "deepseek/deepseek-v4-pro"]
# One single-clause, one multi-source and one ambiguous question, all from the dev split.
QUESTION_IDS = {"gqa_009": "single_clause", "gqa_025": "multi_hop", "gqa_049": "ambiguous"}
LABEL = re.compile(r"\[C\d+\]")


@dataclass
class Outcome:
    model: str
    question_id: str
    kind: str
    ok: bool
    latency_s: float
    answer_calls: int
    cost_usd: float
    tokens_in: int
    tokens_out: int
    n_citations: int = 0
    labels_in_text: int = 0
    quotes_verbatim: int = 0
    confidence: float | None = None
    needs_expert: bool | None = None
    clarification: bool = False
    clarification_text: str | None = None
    insufficient_or_caveat: bool = False
    answer: str = ""
    error: str | None = None
    citations: list[dict] = field(default_factory=list)
    status: str = ""  # answered | needs_clarification | insufficient_evidence | out_of_scope | error
    citation_check: dict = field(default_factory=dict)
    caveats: list[str] = field(default_factory=list)
    evaluation_mode: str = "baseline"
    cost_incomplete: bool = False
    retrieval: dict = field(default_factory=dict)
    trace_events: list[dict] = field(default_factory=list)
    retrieval_recorded: bool = False


def load_questions() -> list[dict]:
    rows = [json.loads(x) for x in (HERE / "golden_qa.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if r["id"] in QUESTION_IDS]


async def chunk_texts(chunk_ids: list[str]) -> dict[str, str]:
    if not chunk_ids:
        return {}
    async with get_session_factory()() as session:
        rows = await session.execute(select(LegalChunk.id, LegalChunk.content).where(LegalChunk.id.in_(chunk_ids)))
        return {r.id: r.content for r in rows}


async def run_one(model: str, row: dict, retrieval: RetrievalService, *, use_jev: bool = False) -> Outcome:
    retrieval = CapturingRetrieval(retrieval)
    settings = get_settings()
    settings = settings.model_copy(update={"enable_jev": use_jev})
    jev = None
    if use_jev:
        from app.infrastructure.llm.typesafe import TypeSafeDecisionClient
        from app.modules.tax_qa.application.jev_guard import JevGuard

        jev = JevGuard(TypeSafeDecisionClient(settings), settings)
    gateway = LLMGateway(settings)
    gateway.routes["answer"] = ModelRoute(model, None, 120)
    answer_calls = 0
    original = gateway._call

    async def counting_call(task, *args, **kwargs):
        nonlocal answer_calls
        answer_calls += task == "answer"
        return await original(task, *args, **kwargs)

    gateway._call = counting_call  # type: ignore[method-assign]
    trace = TraceContext(flow="smoke_generators")
    request = {
        "session_id": f"smoke-{row['id']}",
        "question": row["query"],
        "on_date": date.fromisoformat(row["as_of_date"]),
    }
    started = time.perf_counter()
    result = await run_tax_qa(
        request, TaxQADeps(gateway=gateway, retrieval=retrieval, settings=settings, jev=jev), trace
    )
    latency = time.perf_counter() - started
    tokens_in, tokens_out = trace.total_tokens
    out = Outcome(
        model=model,
        question_id=row["id"],
        kind=row["category"],
        ok=result.get("status") != "error" and bool(result.get("answer")),
        latency_s=round(latency, 2),
        answer_calls=answer_calls,
        cost_usd=round(sum(e.estimated_cost for e in trace.events), 5),
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        confidence=result.get("confidence"),
        needs_expert=result.get("needs_expert"),
        clarification=bool(result.get("clarification")),
        clarification_text=result.get("clarification"),
        insufficient_or_caveat=bool(result.get("caveats")),
        caveats=list(result.get("caveats") or []),
        answer=result.get("answer", ""),
        status=result.get("status", ""),
        citation_check=result.get("citation_check") or {},
        error=result.get("error_code"),
        evaluation_mode="jev" if use_jev else "baseline",
        cost_incomplete=any(not e.cost_known for e in trace.events),
        retrieval=retrieval.record,
        trace_events=[asdict(e) for e in trace.events],
        retrieval_recorded=True,
    )
    citations = result.get("citations", [])
    texts = await chunk_texts([c["chunk_id"] for c in citations])
    out.n_citations = len(citations)
    out.labels_in_text = len(LABEL.findall(out.answer))
    out.quotes_verbatim = sum(
        bool(c.get("quote")) and normalize(c["quote"]) in normalize(texts.get(c["chunk_id"], "")) for c in citations
    )
    out.citations = [{k: c[k] for k in ("label", "document_number", "structure_path", "quote")} for c in citations]
    return out


async def main_async(models: list[str]) -> None:
    settings = get_settings()
    retrieval = RetrievalService(get_session_factory(), EmbeddingService(settings), get_reranker(settings), settings)
    outcomes: list[Outcome] = []
    for model in models:
        for row in load_questions():
            try:
                outcome = await run_one(model, row, retrieval)
            except Exception as exc:  # report the failure, keep comparing the other models
                outcome = Outcome(
                    model, row["id"], QUESTION_IDS[row["id"]], False, 0, 0, 0, 0, 0, error=repr(exc)[:300]
                )
            outcomes.append(outcome)
            print(
                f"{model:28} {row['id']} ok={outcome.ok} {outcome.latency_s}s "
                f"cites={outcome.n_citations} cost={outcome.cost_usd}"
            )
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(
        json.dumps(
            {"run_at": date.today().isoformat(), "outcomes": [asdict(o) for o in outcomes]},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", default=",".join(CANDIDATES))
    asyncio.run(main_async([m.strip() for m in parser.parse_args().models.split(",") if m.strip()]))


if __name__ == "__main__":
    main()
