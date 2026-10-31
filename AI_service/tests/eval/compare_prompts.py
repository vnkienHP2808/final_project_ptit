"""Compare answer prompt versions on the SAME frozen context (only the answer step differs).

    # once per split: run intent + rewrite + retrieval + rerank + expansion and store what the answer step receives
    uv run --no-sync python -m tests.eval.compare_prompts --freeze [--split dev]
    # then, as often as needed: replay the stored contexts through the real graph with each prompt version
    uv run --no-sync python -m tests.eval.compare_prompts --models openai/gpt-4.1-mini --versions v1,v2 --budget 0.3

Why: in `compare_generators` every run repeats retrieval, so a change of prompt is mixed with retrieval noise. Here
intent, rewrite, candidates and the expanded passages are served from `frozen/contexts_<split>.json`; only the
`answer` (and the citation `verify`) calls reach the LLM. Resumable per (model, version, question).
"""

import argparse
import asyncio
import json
import time
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.db import get_session_factory
from app.graphs.tax_qa import nodes
from app.graphs.tax_qa.graph import TaxQADeps, run_tax_qa
from app.graphs.tax_qa.schemas import ClarificationResult, IntentResult, RewriteResult
from app.services.embedding import EmbeddingService
from app.services.llm_gateway import LLMGateway, LLMUnavailableError, ModelRoute
from app.services.reranker import get_reranker
from app.services.retrieval import RetrievalService, RetrievedChunk
from app.shared.errors import IncompleteLegalContext
from app.tracing import TraceContext
from tests.eval.compare_generators import load_rows, score_outcomes
from tests.eval.manifest import replay_manifest, require_same_manifest
from tests.eval.smoke_generators import LABEL, Outcome, chunk_texts, normalize

HERE = Path(__file__).parent
FROZEN_DIR = HERE / "frozen"
RESULTS = HERE / "results"
SCHEMAS = {"intent": IntentResult, "rewrite": RewriteResult, "clarify": ClarificationResult}


def frozen_path(split: str, context_tag: str = "") -> Path:
    if context_tag and not all(c.isalnum() or c in "-_" for c in context_tag):
        raise ValueError("context-tag chỉ được chứa chữ, số, dấu - hoặc _")
    return FROZEN_DIR / f"contexts_{split}{'_' + context_tag if context_tag else ''}.json"


class RecordingGateway:
    """Delegates intent/rewrite/clarify to the real gateway and records them; answer and verify never run."""

    def __init__(self, real: LLMGateway) -> None:
        self.real, self.record = real, {}

    async def structured_completion(self, task, system, user, schema, **kwargs):
        if task in SCHEMAS:
            result = await self.real.structured_completion(task, system, user, schema, **kwargs)
            self.record[task] = result.model_dump()
            return result
        raise LLMUnavailableError("freeze stops before the answer step")


class RecordingRetrieval:
    def __init__(self, real: RetrievalService) -> None:
        self.real, self.record = real, {}

    async def hybrid_search(self, *args, **kwargs):
        return await self.real.hybrid_search(*args, **kwargs)

    async def rerank(self, query, candidates, top_k=None):
        ranked = await self.real.rerank(query, candidates, top_k)
        self.record["candidates"] = [asdict(c) for c in ranked]
        return ranked

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        try:
            expanded = await self.real.expand_context(chunks, max_tokens, on_date=on_date)
        except IncompleteLegalContext:
            self.record["context_incomplete"] = True
            raise
        self.record["expanded"] = [asdict(c) for c in expanded]
        return expanded


class FrozenGateway:
    """Serves the stored intent/rewrite/clarify; answer and verify go to the real (cost-tracked) gateway."""

    def __init__(self, real: LLMGateway, frozen: dict) -> None:
        self.real, self.frozen = real, frozen

    async def structured_completion(self, task, system, user, schema, **kwargs):
        if task in SCHEMAS and task in self.frozen["gateway"]:
            return SCHEMAS[task].model_validate(self.frozen["gateway"][task])
        if task in SCHEMAS:  # the frozen run never needed it (e.g. clarify on a question that was answered)
            raise LLMUnavailableError("not frozen")
        return await self.real.structured_completion(task, system, user, schema, **kwargs)


class FrozenRetrieval:
    def __init__(self, frozen: dict) -> None:
        self.frozen = frozen

    async def hybrid_search(self, *args, **kwargs):
        return [RetrievedChunk(**c) for c in self.frozen["candidates"]]

    async def rerank(self, query, candidates, top_k=None):
        return list(candidates)

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        if self.frozen.get("context_incomplete"):
            raise IncompleteLegalContext("Incomplete legal closure recorded at freeze time")
        return [RetrievedChunk(**c) for c in self.frozen["expanded"]]


async def freeze(split: str, context_tag: str = "") -> None:
    target = frozen_path(split, context_tag)
    if target.exists():
        raise ValueError("Context đã đóng băng; dùng --context-tag mới, không ghi đè.")
    settings = get_settings()
    real_retrieval = RetrievalService(
        get_session_factory(), EmbeddingService(settings), get_reranker(settings), settings
    )
    manifest = replay_manifest([], [nodes.current_prompt_versions().answer], split, None, settings)
    frozen: dict[str, dict] = {}
    for row in load_rows(split):
        gateway, retrieval = RecordingGateway(LLMGateway(settings)), RecordingRetrieval(real_retrieval)
        request = {
            "session_id": f"freeze-{row['id']}",
            "question": row["query"],
            "on_date": date.fromisoformat(row["as_of_date"]),
        }
        result = await run_tax_qa(request, TaxQADeps(gateway, retrieval, settings))
        if result.get("status") == "error" and result.get("error_code") != "answer_unavailable":
            raise RuntimeError(f"Cannot freeze {row['id']}: {result.get('error_code')}")
        frozen[row["id"]] = {
            "gateway": gateway.record,
            "candidates": retrieval.record.get("candidates", []),
            "expanded": retrieval.record.get("expanded", []),
            "context_incomplete": retrieval.record.get("context_incomplete", False),
        }
        print(f"{row['id']} frozen: {len(frozen[row['id']]['expanded'])} passages")
    FROZEN_DIR.mkdir(exist_ok=True)
    with target.open("x", encoding="utf-8") as stream:
        json.dump(
            {"frozen_at": date.today().isoformat(), "manifest": manifest, "legal_closure": True, "questions": frozen},
            stream,
            ensure_ascii=False,
            indent=1,
        )


async def run_one(model: str, version: str, row: dict, frozen: dict) -> Outcome:
    settings = get_settings()
    real = LLMGateway(settings)
    real.routes["answer"] = ModelRoute(model, None, 120)  # no fallback: a failure must be visible
    trace = TraceContext(flow="compare_prompts")
    deps = TaxQADeps(
        FrozenGateway(real, frozen),
        FrozenRetrieval(frozen),
        settings,
        prompts=replace(nodes.current_prompt_versions(), answer=version),
    )
    request = {
        "session_id": f"prompts-{row['id']}",
        "question": row["query"],
        "on_date": date.fromisoformat(row["as_of_date"]),
    }
    started = time.perf_counter()
    result = await run_tax_qa(request, deps, trace)
    latency = time.perf_counter() - started
    tokens_in, tokens_out = trace.total_tokens
    check = result.get("citation_check") or {}
    out = Outcome(
        model=f"{model}@{version}",
        question_id=row["id"],
        kind=row["category"],
        ok=result.get("status") not in {"error"},
        latency_s=round(latency, 2),
        answer_calls=sum(e.node_name == "generate_with_citation" for e in trace.events),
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
        citation_check=check,
        error=result.get("error_code"),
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


def store_path(split: str, tag: str) -> Path:
    return RESULTS / f"compare_prompts_{split}{'_' + tag if tag else ''}.json"


async def replay(
    models: list[str],
    versions: list[str],
    split: str,
    budget: float,
    tag: str,
    score_only: bool,
    context_tag: str = "",
) -> None:
    out_path = store_path(split, tag)
    saved = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
    store = saved.get("outcomes", [])
    rows = load_rows(split)
    if not score_only:
        manifest = replay_manifest(models, versions, split, frozen_path(split, context_tag), get_settings())
        require_same_manifest(saved, manifest)  # before any paid call
        frozen = json.loads(frozen_path(split, context_tag).read_text(encoding="utf-8"))["questions"]
        spent = sum(o["cost_usd"] for o in store)
        for model in models:
            for version in versions:
                done = {o["question_id"] for o in store if o["model"] == f"{model}@{version}"}
                for row in rows:
                    if row["id"] in done:
                        continue
                    if spent > budget:
                        print(f"budget {budget} USD reached, stopping")
                        break
                    try:
                        outcome = await run_one(model, version, row, frozen[row["id"]])
                    except Exception as exc:  # keep the comparison going
                        outcome = Outcome(
                            f"{model}@{version}",
                            row["id"],
                            row["category"],
                            False,
                            0,
                            0,
                            0,
                            0,
                            0,
                            error=repr(exc)[:300],
                        )
                    spent += outcome.cost_usd
                    store.append(asdict(outcome))
                    out_path.write_text(
                        json.dumps(
                            {"run_at": date.today().isoformat(), "manifest": manifest, "outcomes": store},
                            ensure_ascii=False,
                            indent=1,
                        ),
                        encoding="utf-8",
                    )
                    label = f"{model.split('/')[1]}@{version}"
                    print(f"{label} {row['id']} {outcome.status or outcome.error} ${outcome.cost_usd}")
    report = await score_outcomes(store, rows)
    scores = out_path.with_name(out_path.stem + "_scores.json")
    scores.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true", help="store intent/rewrite/retrieval for the split")
    parser.add_argument("--models", default="openai/gpt-4.1-mini")
    parser.add_argument("--versions", default="v1,v3")
    parser.add_argument("--context-tag", default="", help="new snapshot suffix; frozen files are never overwritten")
    parser.add_argument("--split", default="dev", choices=["dev", "test"])
    parser.add_argument("--budget", type=float, default=0.5, help="total USD for this run")
    parser.add_argument("--tag", default="")
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()
    if args.freeze:
        asyncio.run(freeze(args.split, args.context_tag))
        return
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    versions = [v.strip() for v in args.versions.split(",") if v.strip()]
    asyncio.run(replay(models, versions, args.split, args.budget, args.tag, args.score_only, args.context_tag))


if __name__ == "__main__":
    main()
