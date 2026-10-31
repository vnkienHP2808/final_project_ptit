"""Stage 3 of the stage diagnosis (30/10): one question end to end in process, keeping every model call's FULL output.

PAID (about 0.006-0.01 USD a question with the measurement models): tell the user first. Traces keep only an excerpt
of each output, which hid where a required point was lost (live 30/10, 022: the first draft had both branches and
the schema repair dropped one). Here every provider reply, schema repairs included, is saved whole, in order."""

import argparse
import asyncio
import json
import time
from dataclasses import asdict
from datetime import date
from pathlib import Path
from uuid import uuid4

from app.bootstrap import get_embedding_service, get_jev_guard, get_retrieval_service
from app.config import get_settings
from app.infrastructure.llm import gateway as llm_gateway
from app.infrastructure.llm.gateway import LLMGateway
from app.infrastructure.persistence.database import get_engine
from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.workflows import graph as tax_graph
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.shared.tracing import TraceContext

QUESTIONS = Path("tests/eval/supermarket_qa.v1.json")
COMPANY = {"business_type": "Doanh nghiệp", "industry": "Siêu thị bán lẻ nhiều loại hàng hóa/tạp hóa"}


class CapturingGateway(LLMGateway):
    """The real gateway; each provider reply is also kept whole."""

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self.calls: list[dict] = []

    async def _call(self, task, messages, response_format, temperature):
        result = await super()._call(task, messages, response_format, temperature)
        self.calls.append({"task": task, "model": result.model, "repair": messages[-1]["role"] == "user"
                           and len(messages) > 2, "cost": result.cost, "content": result.content})
        return result


def checker_flag_only() -> None:
    """Ablation (31/10): the support checker still runs and is paid, but its verdict changes nothing in the answer.

    Only this one variable differs from the normal chain, to learn whether the gain of the single-model spike came
    from removing the checker's power to delete. What the checker would have done is kept in the trace."""
    build = tax_graph.make_nodes

    def make_nodes(deps, trace):
        nodes = build(deps, trace)
        check = nodes["verify_support"]

        async def verify_support(state):
            update = await check(state)
            if trace is not None:
                before = (state.get("answer") or {}).get("answer", "")
                after = (update.get("answer") or {}).get("answer", before) if "answer" in update else before
                trace.record("ablation_checker_flags", time.perf_counter(), output_excerpt=json.dumps({
                    "validation_error": update.get("validation_error"),
                    "failed_claims": update.get("failed_claims"),
                    "would_change_answer": after != before}, ensure_ascii=False, default=str))
            return {"validation_error": None}
        return {**nodes, "verify_support": verify_support}

    tax_graph.make_nodes = make_nodes


async def main(args) -> None:
    if args.checker_flag_only:
        checker_flag_only()
    for model in args.reasoning_model:
        # A model under trial that takes reasoning effort instead of temperature, registered for this run only.
        llm_gateway.NO_TEMPERATURE_REASONING.setdefault(model, "low")
        llm_gateway.SEEDED_MODELS.add(model)
    questions = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]}
    settings = get_settings()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    # As the API lifespan does: a cold local model load (37 s on 31/10) would spend the first question's deadline.
    await get_embedding_service().warmup()
    total = 0.0
    for qid in args.ids:
        out = args.out_dir / f"retail_{qid}.json"
        if out.exists():
            raise FileExistsError(f"{out} exists; pass a fresh --out-dir")
        gateway = CapturingGateway(settings)
        deps = TaxQADeps(gateway, get_retrieval_service(), settings, jev=get_jev_guard())
        trace = TraceContext(flow="stage_answer")
        q = questions["retail_" + qid]
        request = {"session_id": f"stage-{uuid4()}", "question": q["query"], "company_context": COMPANY,
                   "on_date": date(2026, 10, 26), "history": [], "conversation_memory": {}}
        result = await run_tax_qa(request, deps, trace)
        usd = sum(e.estimated_cost for e in trace.events)
        total += usd
        out.write_text(json.dumps({"id": qid, "query": q["query"], "check": q["check"], "usd": round(usd, 6),
                                   "response": result, "calls": gateway.calls,
                                   "trace": [asdict(e) for e in trace.events]},
                                  ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
        print(qid, result.get("status"), f"usd={usd:.5f} total={total:.5f}", flush=True)
        if total >= args.cap:
            print("CAP REACHED")
            break
    await get_engine().dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="+")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--cap", type=float, default=0.05)
    parser.add_argument("--reasoning-model", action="append", default=[])
    parser.add_argument("--checker-flag-only", action="store_true")
    asyncio.run(main(parser.parse_args()))
