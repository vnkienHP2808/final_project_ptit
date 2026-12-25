"""Score the step that names the taxes a question touches (prompt agent_tax_scope) on 107 labelled questions, without
searching or answering: the supermarket set (47), golden_qa (50) and the rates of one item (10).

    python scripts/eval_tax_scope.py                                 # free: the questions and their labels
    python scripts/eval_tax_scope.py --confirm-paid --out FILE       # PAID: one small model call per question and run

The bar (set on 2026-12-09, before the first run): every labelled VAT/CIT/PIT named in 90% of the questions that have
one, the same VAT/CIT/PIT in both runs for 90% of all questions, and at most 4 areas to search per question on average.
The labels are the source families of the question, not a complete list: an extra area is not always wrong.
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TAXES = {"VAT", "CIT", "PIT"}
GROUPS = {"vat": {"VAT"}, "cit": {"CIT"}, "pit": {"PIT"}, "invoices": {"INVOICE"}, "tax_admin": {"TAX_ADMIN"},
          "accounting": {"ACCOUNTING"}, "foreign_services": {"VAT", "CIT"}}


def load_cases() -> list[dict]:
    data = json.loads((ROOT / "tests/eval/supermarket_qa.v1.json").read_text(encoding="utf-8"))
    cases = [{"id": q["id"], "question": q["query"], "company": data["company_context"],
              "labels": sorted(set().union(*(GROUPS.get(g, set()) for g in q["groups"])))} for q in data["questions"]]
    for line in (ROOT / "tests/eval/golden_qa.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            q = json.loads(line)
            cases.append({"id": q["id"], "question": q["query"], "company": {}, "labels": sorted(q["tax_types"])})
    # 22/12: questions on the rate or class of one item; an area outside "allowed" is extra (prompt v7)
    rates = json.loads((ROOT / "tests/eval/product_rate_scope.v1.json").read_text(encoding="utf-8"))
    cases += [{"id": q["id"], "question": q["query"], "company": rates["company_context"], "labels": ["VAT"],
               "allowed": q["allowed"]} for q in rates["questions"]]
    return cases


def summary(cases: list[dict], runs: list[dict[str, dict]]) -> dict:
    """runs: for each run, question id -> {"areas": {code: queries}}; a failed call has "error" and no areas"""
    out: dict = {"runs": []}
    for run in runs:
        rows = [(set(c["labels"]) & TAXES, set(run[c["id"]].get("areas") or {})) for c in cases if c["id"] in run]
        taxed = [(want, got) for want, got in rows if want]
        off = [c["id"] for c in cases if not c["labels"] and c["id"] in run]
        several = [(want, got) for want, got in taxed if len(want) > 1]
        out["runs"].append({
            "questions": len(rows), "errors": sum("error" in r for r in run.values()),
            "all_taxes": [sum(w <= g for w, g in taxed), len(taxed)],
            "all_taxes_when_several": [sum(w <= g for w, g in several), len(several)],
            "areas_per_question": round(sum(len(g) for _, g in rows) / max(1, len(rows)), 2),
            "extra_taxes_per_question": round(sum(len((g & TAXES) - w) for w, g in taxed) / max(1, len(taxed)), 2),
            "off_topic_with_an_area": [sum(bool(run[i].get("areas")) for i in off), len(off)],
            "rate_questions_without_extra": [sum(not set(run[c["id"]].get("areas") or {}) - set(c["allowed"])
                                                 for c in cases if "allowed" in c and c["id"] in run),
                                             sum("allowed" in c and c["id"] in run for c in cases)],
            "rate_questions_extra_areas": {c["id"]: sorted(set(run[c["id"]].get("areas") or {}) - set(c["allowed"]))
                                           for c in cases if "allowed" in c and c["id"] in run
                                           and set(run[c["id"]].get("areas") or {}) - set(c["allowed"])},
            "missed": [c["id"] for c in cases if c["id"] in run
                       and not (set(c["labels"]) & TAXES) <= set(run[c["id"]].get("areas") or {})]})
    if len(runs) > 1:
        both = [c["id"] for c in cases if c["id"] in runs[0] and c["id"] in runs[1]]
        named = [{i: set(run[i].get("areas") or {}) & TAXES for i in both} for run in runs[:2]]
        same = [i for i in both if named[0][i] == named[1][i]]
        out["same_taxes"] = [len(same), len(both)]
        out["differ"] = [i for i in both if i not in same]
    return out


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--confirm-paid", action="store_true", help="acknowledge that this run spends model budget")
    parser.add_argument("--version", choices=["v1", "v2", "v3", "v4", "v5", "v6", "v7"], default="v4")
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--max-cost", type=float, default=0.08, help="stop when this many USD are spent")
    parser.add_argument("--ids", nargs="*", help="only these questions")
    parser.add_argument("--out", type=Path, help="write the results as JSON")
    args = parser.parse_args(argv)
    cases = [c for c in load_cases() if not args.ids or c["id"] in args.ids]
    taxed = [c for c in cases if set(c["labels"]) & TAXES]
    print(f"{len(cases)} questions, {len(taxed)} with a labelled VAT/CIT/PIT, "
          f"{sum(len(set(c['labels']) & TAXES) > 1 for c in taxed)} with several")
    if not args.confirm_paid:
        return 0

    from app.config import get_settings
    from app.infrastructure.llm.gateway import LLMGateway
    from app.modules.tax_qa.workflows.agent_tools import ItemLawReview, ItemReview, TaxReview, TaxScope
    from app.prompts.registry import render_prompt
    from app.shared.tracing import TraceContext
    from app.tax_codes import ALL_CODES, DESCRIPTIONS

    gateway = LLMGateway(get_settings().model_copy(update={"langsmith_tracing": False}))
    codes = "\n".join(f"- {code}: {DESCRIPTIONS[code]}" for code in ALL_CODES if code != "OTHER")
    schema = {"v3": TaxReview, "v4": ItemReview, "v5": ItemLawReview, "v6": ItemReview, "v7": ItemReview}.get(
        args.version, TaxScope)
    limit, cost = asyncio.Semaphore(4), 0.0

    async def one(case: dict) -> dict | None:
        nonlocal cost
        async with limit:
            if cost >= args.max_cost:
                return None
            trace, started = TraceContext(), time.perf_counter()
            system, user = render_prompt("agent_tax_scope", args.version, codes=codes, question=case["question"],
                                         company=json.dumps(case["company"], ensure_ascii=False))
            row: dict = {}
            try:
                found = await gateway.structured_completion("answer", system, user, schema, trace=trace,
                                                            node_name="agent_tax_scope", prompt_version=args.version)
                areas: dict[str, list[str]] = {}
                for code, query in found.searches():
                    areas.setdefault(code, []).append(query)
                row = {"areas": areas, "raw": found.model_dump(by_alias=True)}
            except Exception as exc:  # a failed call is a result: the turn would go on without this step
                row = {"error": type(exc).__name__}
            calls = [e for e in trace.events if e.model_name and e.node_name != "llm_usage"]
            spent = sum(e.estimated_cost for e in calls)
            cost += spent
            return {**row, "seconds": round(time.perf_counter() - started, 2), "cost": spent,
                    "models": [e.model_name for e in calls]}

    runs = []
    for _ in range(args.runs):
        rows = await asyncio.gather(*(one(c) for c in cases))
        runs.append({c["id"]: r for c, r in zip(cases, rows, strict=True) if r is not None})
    result = {"version": args.version, "cost_usd": cost, "summary": summary(cases, runs)}
    seconds = sorted(r["seconds"] for run in runs for r in run.values())
    result["seconds"] = {"p50": seconds[len(seconds) // 2], "p90": seconds[int(len(seconds) * 0.9)], "max": seconds[-1]}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    if args.out:
        args.out.write_text(json.dumps({**result, "cases": cases, "runs": runs}, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(asyncio.run(main()))
