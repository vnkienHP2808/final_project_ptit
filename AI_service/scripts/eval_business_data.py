"""Score the business_data node on tests/eval/business_data.v2.json: which figures does it read for each question?

    python scripts/eval_business_data.py                  # free: which questions the local screen lets through
    python scripts/eval_business_data.py --confirm-paid   # PAID: one small model call per question that passes it

The ERP is a stub that records what is read, so a case passes only when the whole node (screen, model, checks on numbers
and names, periods) ends at the right figures, split, names and days. Nothing is written to a database.
"""

import argparse
import asyncio
import json
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CASES = ROOT / "tests" / "eval" / "business_data.v2.json"
NAMES = {
    "product": ["Sữa tươi TH True Milk", "Nước ngọt Coca Cola", "Mì Hảo Hảo", "Gạo ST25", "Mì Omachi",
                "Sữa ca cao Milo", "Sữa tươi Vinamilk", "Bút bi Thiên Long"],
    "category": ["Đồ uống", "Bánh kẹo", "Gia dụng", "Thực phẩm khô"],
    "warehouse": ["Cửa hàng Thủ Đức", "Cửa hàng Quận 1"],
    "supplier": ["Cong ty TNHH An Phat", "Minh Long"],
}


def items(kind: str) -> list[dict]:
    return [{"id": n, "product_id": n, "category_id": 1, "name": name, "unit": "hộp", "live": True}
            for n, name in enumerate(NAMES[kind], 1)]


class StubErp:
    """Data since 2000, so every comparison is possible; what was read is kept."""

    def __init__(self) -> None:
        self.days: list[list[str]] = []
        self.filters: dict = {}
        self.payment: str | None = None

    async def names(self, kind: str) -> list[dict]:
        return items(kind)

    async def data_days(self, source: str, first: date, last: date) -> dict:
        self.days.append([first.isoformat(), last.isoformat()])
        return {"first": date(2000, 1, 1), "last": last}

    async def sales(self, first, last, by="none", filters=None, payment=None) -> list[dict]:
        from app.modules.tax_qa.domain.business_answer import EMPTY

        self.filters, self.payment = filters or {}, payment
        key = first if by in {"day", "week", "month"} else "CASH" if by == "payment" else 1
        return [{**EMPTY, "key": key, "label": "x", "revenue": Decimal(2), "total": Decimal(2), "sales": 1}]

    async def purchases(self, first, last, by="none", filters=None) -> list[dict]:
        self.filters = filters or {}
        return [{"key": first if by in {"day", "week", "month"} else 1, "label": "x", "total": Decimal(2),
                 "net": Decimal(2), "orders": 1}]

    async def stock(self, by="none", filters=None, low=False) -> list[dict]:
        self.filters = filters or {}
        return [{"key": 1, "label": "x", "quantity": Decimal(2), "value": Decimal(2), "items": 1, "minimum": Decimal(3),
                 "unit": "hộp"}]

    async def debts(self, today, filters=None) -> list[dict]:
        self.filters = filters or {}
        return [{"key": 1, "label": "x", "debt": Decimal(2), "overdue": Decimal(1), "opening": Decimal(0), "orders": 1,
                 "overdue_orders": 1}]


def state_of(case: dict) -> dict:
    previous = case.get("previous")
    history = [] if previous is None else [
        {"role": "user", "content": previous["question"]},
        {"role": "assistant", "content": "…", "conversation_state": {"business_data": {"question": previous["read"]}}}]
    return {"question": case["question"], "history": history, "user_roles": ["OWNER"]}


async def run_case(case: dict, deps_for, trace) -> dict:
    """What the node did with the question of one case."""
    from app.modules.tax_qa.workflows.nodes.business_data import make_nodes

    erp = StubErp()
    result = await make_nodes(deps_for(erp), trace)["business_data"](state_of(case))
    logged = next((json.loads(e.output_excerpt) for e in trace.events if e.node_name == "business_data_answer"), {})
    read = (result.get("business_data") or {}).get("question") or {}
    return {"outcome": logged.get("outcome", "screened"), "about": logged.get("about"),
            "measures": read.get("measures"), "by": read.get("by", "none"), "order": read.get("order", "highest"),
            "limit": read.get("limit"), "overdue": read.get("overdue", False), "payment": erp.payment,
            "filters": erp.filters, "period": erp.days[0] if erp.days else None,
            "compare": erp.days[1] if len(erp.days) > 1 else None,
            "answer": (result.get("response") or {}).get("answer")}


def wrong(case: dict, got: dict) -> list[str]:
    """The parts of a case the node got wrong; empty when it passes."""
    from app.modules.tax_qa.domain.business_catalog import match_names

    if case["outcome"] == "other":
        return [] if got["outcome"] in {"screened", "other"} else ["outcome"]
    if got["outcome"] != case["outcome"]:
        return ["outcome"]
    if case["outcome"] == "cannot":
        return [] if got["about"] in case["about"] else ["about"]
    expected = {kind: [i["id"] for i in match_names(case[kind], items(kind))] for kind in NAMES if kind in case}
    checks = {
        "measures": set(got["measures"] or ()) in [set(m) for m in case["measures"]], "by": got["by"] in case["by"],
        "period": got["period"] == case["period"], "compare": got["compare"] == case["compare"],
        "names": got["filters"] == expected, "overdue": got["overdue"] == case.get("overdue", False),
        "payment": got["payment"] == {"cash": "CASH", "transfer": "TRANSFER"}.get(case.get("payment")),
        "order": "order" not in case or got["order"] == case["order"],
        "limit": "limit" not in case or got["limit"] == case["limit"]}
    return [name for name, ok in checks.items() if not ok]


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--confirm-paid", action="store_true", help="acknowledge that this run spends model budget")
    parser.add_argument("--model", help="read the questions with this model instead of MODEL_BUSINESS_DATA")
    parser.add_argument("--max-cost", type=float, default=0.1, help="stop when this many USD are spent (default 0.1)")
    parser.add_argument("--cases", type=Path, default=CASES, help="another set with the same fields")
    parser.add_argument("--ids", nargs="*", help="only these cases")
    parser.add_argument("--out", type=Path, help="write the results as JSON")
    args = parser.parse_args(argv)

    from app.bootstrap import get_embedding_service
    from app.config import get_settings
    from app.modules.tax_qa.application.business_screen import BusinessScreen
    from app.modules.tax_qa.domain.business_catalog import asks_tax

    data = json.loads(args.cases.read_text(encoding="utf-8"))
    cases = [c for c in data["cases"] if not args.ids or c["id"] in args.ids]
    settings = get_settings().model_copy(update={"tax_qa_business_data_enabled": True,
                                                 **({"model_business_data": args.model} if args.model else {})})
    screen = BusinessScreen(get_embedding_service(), settings)
    passes = {c["id"]: not asks_tax(c["question"]) and (bool(c.get("previous"))
                                                        or (await screen.screen(c["question"]))["figures"])
              for c in cases}
    missed = [c["id"] for c in cases if c["outcome"] != "other" and not passes[c["id"]]]
    extra = [c["id"] for c in cases if c["outcome"] == "other" and passes[c["id"]]]
    print(f"{len(cases)} questions, {sum(passes.values())} reach the model; figure questions missed: {missed or 0}; "
          f"other questions let through: {extra or 0}")
    if not args.confirm_paid:
        return 1 if missed else 0

    from app.infrastructure.llm.gateway import LLMGateway
    from app.modules.tax_qa.application.ports import TaxQADeps
    from app.modules.tax_qa.workflows.nodes import business_data as node
    from app.shared.tracing import TraceContext

    node.vn_today = lambda: date.fromisoformat(data["today"])
    gateway = LLMGateway(settings)

    def deps_for(erp):
        return TaxQADeps(gateway=gateway, retrieval=None, settings=settings, figures_reader=erp, business_screen=screen)

    results, cost = [], 0.0
    for case in cases:
        if cost >= args.max_cost:
            print(f"stopped at {cost:.5f} USD, {len(results)} of {len(cases)} questions done")
            break
        trace, started = TraceContext(), time.perf_counter()
        got = await run_case(case, deps_for, trace)
        calls = [e for e in trace.events if e.model_name and e.node_name != "llm_usage"]
        spent = sum(e.estimated_cost for e in calls)
        cost += spent
        results.append({"id": case["id"], "question": case["question"], "wrong": wrong(case, got), "got": got,
                        "expected": {k: v for k, v in case.items() if k not in {"id", "question", "previous"}},
                        "seconds": round(time.perf_counter() - started, 2), "cost": spent,
                        "models": [e.model_name for e in calls], "read": calls[-1].output_excerpt if calls else None})
        if results[-1]["wrong"]:
            print("FAIL", json.dumps(results[-1], ensure_ascii=False))
    ok = sum(not r["wrong"] for r in results)
    print(f"passed {ok}/{len(results)}, model calls {sum(len(r['models']) for r in results)}, cost {cost:.5f} USD")
    for outcome in ("answered", "cannot", "other"):
        group = [r for r in results if r["expected"]["outcome"] == outcome]
        print(f"  {outcome}: {sum(not r['wrong'] for r in group)}/{len(group)}")
    if seconds := sorted(r["seconds"] for r in results if r["models"]):
        print(f"  median {seconds[len(seconds) // 2]} s, slowest {seconds[-1]} s")
    if args.out:
        args.out.write_text(json.dumps({"cost_usd": cost, "results": results}, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    return 0 if ok == len(cases) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(asyncio.run(main()))
