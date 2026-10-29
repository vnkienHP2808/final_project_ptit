"""One rewrite-only diagnostic for the frozen failing case; --live explicitly enables billing."""

import argparse
import asyncio
import hashlib
import json
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.infrastructure.llm.gateway import LLMGateway
from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.workflows.nodes.understanding import make_nodes
from app.shared.tracing import TraceContext


async def main(args):
    fixture = json.loads(Path("tests/fixtures/product_case_failure_20261028.json").read_text(encoding="utf-8"))
    state = fixture["state"]
    state.update(on_date=date(2026, 10, 28), selected_products=[], tax_type="VAT")
    gateway = LLMGateway(get_settings())
    trace = TraceContext(flow="case_route_only", session_id="frozen-case")
    try:
        result = await make_nodes(TaxQADeps(gateway, None, get_settings(), PromptVersions(
            rewrite="v18", answer="v16", support="v16")), trace)["rewrite_query"](state)
        units = result.get("request_units", [])
        passed = len(units) == 1 and units[0].get("application_intent") == "apply_to_case" and (
            "rate_or_threshold" in units[0].get("requested_kinds", []))
        cost = sum(e.estimated_cost for e in trace.events)
        record = {"kind": "one_live_rewrite_only", "passed": passed, "question": state["question"],
            "result": result, "recorded_cost_usd": cost,
            "prompt_sha256": hashlib.sha256(Path("app/prompts/query_rewrite.v18.md").read_bytes()).hexdigest(),
            "trace": [{"node": e.node_name, "model": e.model_name, "output": e.output_excerpt,
                       "duration_ms": e.duration_ms, "cost": e.estimated_cost} for e in trace.events]}
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2, default=str)
        print(json.dumps({"passed": passed, "units": units, "recorded_cost_usd": cost}, ensure_ascii=False))
    finally:
        await gateway.client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(main(parser.parse_args()))
