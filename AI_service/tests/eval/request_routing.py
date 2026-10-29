"""Prepare or measure rewrite classification alone, without retrieval or answer calls.

Default is offline prompt preparation. --live requires explicit --ids and performs
paid rewrite calls only; SDK repair/retry/fallback policy remains in effect.
Never interpret offline preparation as a measured routing score.
"""

import argparse
import asyncio
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from app.config import Settings, get_settings
from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.workflows.nodes.understanding import make_nodes, rewrite_prompt
from app.shared.tracing import TraceContext

CASES = Path(__file__).with_name("request_routing.cases.json")
VERSION = "v14"


def prepare_case(case: dict, version: str = VERSION, settings: Settings | None = None) -> dict:
    settings = settings or Settings(_env_file=None)
    system, user, focus = rewrite_prompt(case, settings, version)
    return {
        "id": case["id"],
        "question": case["question"],
        "history": case.get("history", []),
        "company_context": case.get("company_context", {}),
        "tax_type": case.get("tax_type"),
        "question_sha256": hashlib.sha256(case["question"].encode("utf-8")).hexdigest(),
        "expected_types": case["expected_types"],
        "request_focus": focus,
        "system": system,
        "user": user,
    }


async def measure_case(case: dict, gateway, settings: Settings, version: str = VERSION) -> dict:
    trace = TraceContext(flow="request_routing_eval")
    deps = TaxQADeps(gateway=gateway, retrieval=None, settings=settings, prompts=PromptVersions(rewrite=version))
    state = {
        "question": case["question"],
        "history": case.get("history", []),
        "tax_type": case.get("tax_type"),
        "company_context": case.get("company_context", {}),
    }
    outcome = await make_nodes(deps, trace)["rewrite_query"](state)
    events = [asdict(event) for event in trace.events]
    # Node fallback is a valid safe branch, but not a successful semantic classification.
    selection = next(json.loads(e["output_excerpt"]) for e in events if e["node_name"] == "request_profile_selection")
    status = selection.get("classification_status", "legacy_uninstrumented")
    valid = status in {"resolved", "uncertain"} if version in {"v11", "v12", "v13", "v14", "v15"} else None
    label_match = outcome["request_types"] == case["expected_types"]
    repairs = [json.loads(e["output_excerpt"]) for e in events if e["node_name"] == "structured_output_repair"]
    return {
        "id": case["id"],
        "expected_types": case["expected_types"],
        "actual_types": outcome["request_types"],
        "matches_expected": label_match and valid is not False,
        "label_matches_expected": label_match,
        "classification_valid": valid,
        "classification_status": status,
        "schema_repairs": repairs,
        "selected_by": selection["selected_by"],
        "selection": selection,
        "traces": events,
        "recorded_cost_usd": sum(e["estimated_cost"] for e in events),
        "billing_unknown": any(not e["cost_known"] for e in events),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--version", choices=["v10", "v11", "v12", "v13", "v14", "v15"], default=VERSION)
    parser.add_argument("--live", action="store_true", help="Explicitly enable paid rewrite-only calls")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))["questions"]
    known = {c["id"] for c in cases}
    if args.live and not args.ids:
        parser.error("--live requires explicit --ids; it never defaults to a full paid batch")
    if args.ids and set(args.ids) - known:
        parser.error("Unknown case IDs")
    selected = [c for c in cases if not args.ids or c["id"] in args.ids]
    service = Path(__file__).resolve().parents[2]
    prompt = service / "app/prompts" / f"query_rewrite.{args.version}.md"
    report = {
        "kind": "request_routing_only",
        "status": "prepared_offline",
        "rewrite_version": args.version,
        "cases_file": args.cases.name,
        "cases_sha256": hashlib.sha256(args.cases.read_bytes()).hexdigest(),
        "prompt_sha256": hashlib.sha256(prompt.read_bytes()).hexdigest(),
        "cases": [prepare_case(c, version=args.version) for c in selected],
        "source_sha256": {
            name: hashlib.sha256((service / name).read_bytes()).hexdigest()
            for name in (
                "app/modules/tax_qa/workflows/schemas.py",
                "app/modules/tax_qa/workflows/nodes/understanding.py",
                "app/modules/tax_qa/domain/request_profiles.py",
                "app/modules/tax_qa/domain/query.py",
                "app/infrastructure/llm/gateway.py",
                "tests/eval/request_routing.py",
            )
        },
        "outcomes": [],
        "quality_score": None,
        "paid_mode": args.live,
        "note": "Expected labels are dev annotations. Offline prompt preparation does not measure the model.",
    }
    # Refuse overwriting evidence before any live call is made.
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    async def run():
        from app.infrastructure.llm.gateway import LLMGateway

        settings = get_settings()
        gateway = LLMGateway(settings)
        report["model_rewrite"] = settings.model_rewrite
        report["cases"] = [prepare_case(c, version=args.version, settings=settings) for c in selected]
        report["status"] = "running"
        for case in selected:
            report["outcomes"].append(await measure_case(case, gateway, settings, version=args.version))
            args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["status"] = "completed"
        report["exact_matches"] = sum(item["matches_expected"] for item in report["outcomes"])
        report["invalid_classifications"] = sum(item["classification_valid"] is False for item in report["outcomes"])
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.live:
        asyncio.run(run())
    print(f"{args.out}: {report['status']}; {len(selected)} cases; no retrieval or answer calls")


if __name__ == "__main__":
    main()
