"""Run the Luồng 2 scan once outside the worker (spec 2026-11-19-tax-alert-scan §4).

usage: python scripts/run_tax_scan.py OUTPUT.json [--on-date YYYY-MM-DD] [--product-ids 1,2] [--dry-run]
--dry-run writes nothing to the AI database: the findings go to the output file instead. The ERP is only read.
Model calls are billed (route "answer"); the result carries the trace cost.
"""

import argparse
import asyncio
import json
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bootstrap import get_tax_scan_deps  # noqa: E402
from app.modules.tax_alert.workflow import run_scan  # noqa: E402
from app.shared.tracing import TraceContext  # noqa: E402


class DryRunStore:
    """The real store for reads; save_scan only keeps what it would write."""

    def __init__(self, real) -> None:
        self.real, self.findings, self.decided = real, [], []

    async def latest_feedback(self, ids):
        return await self.real.latest_feedback(ids)

    async def category_mappings(self, on_date):
        return await self.real.category_mappings(on_date)

    async def save_scan(self, job_id, decided_ids, findings):
        self.decided, self.findings = list(decided_ids), findings
        return {"alerts_created": len(findings), "alerts_updated": 0, "alerts_stale": 0, "dry_run": True}


def finding_row(f: dict) -> dict:
    p = f["product"]
    return {"product_id": p["id"], "name": p.get("name"), "category": p.get("category"),
            "current": f"{p.get('treatment')} {p.get('rate')}", "suggested": f"{f['suggested_treatment']} "
            f"{f['suggested_rate']}", "severity": f["severity"], "source": f["source"], "rule_code": f["rule_code"],
            "reasoning": f["reasoning"], "basis": f["legal_basis"]}


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    parser.add_argument("--on-date")
    parser.add_argument("--product-ids")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    scope = {k: v for k, v in {"on_date": args.on_date, "product_ids": [int(i) for i in args.product_ids.split(",")]
                                if args.product_ids else None}.items() if v}
    deps = get_tax_scan_deps()
    dry = DryRunStore(deps.store) if args.dry_run else None
    if dry:
        deps = replace(deps, store=dry)
    trace = TraceContext(flow="tax_alert")
    result = await run_scan(deps, scope, trace=trace)
    calls = [e for e in trace.events if e.model_name]
    result["model_calls"] = len(calls)
    result["cost_usd"] = round(sum(e.estimated_cost for e in calls), 6)
    result["model_seconds"] = round(sum(e.duration_ms for e in calls) / 1000, 1)
    if dry:
        result["findings"] = [finding_row(f) for f in dry.findings]
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    keys = ("scanned", "rule_ok", "model_evaluated", "model_ok", "model_verified", "alerts_created", "model_calls",
            "cost_usd")
    print(json.dumps({k: result[k] for k in keys}, ensure_ascii=False))
    print("unsure", len(result["unsure"]), "errors", [(e["code"], e.get("error"), len(e["product_ids"]))
                                                      for e in result["errors"]])


asyncio.run(main())
