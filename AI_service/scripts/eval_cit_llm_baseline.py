"""PAID baseline: ask the running chat endpoint each CIT evaluation question and score the free-text answer.

    python scripts/eval_cit_llm_baseline.py --confirm-paid [--base-url http://localhost:8000]

Every case calls the chat endpoint (an LLM call that costs money), so --confirm-paid is mandatory. Without it the
script exits with code 2 before any HTTP call. Signs the JWT with INTERNAL_JWT_SECRET from the local settings and
never prints it. Answers whose amounts cannot be read are recorded as unreadable, never guessed.
"""

import argparse
import json
import sys
import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DEFAULT_CASES = ROOT / "tests" / "eval" / "cit_calculator_cases.v1.json"
RULES_FILE = ROOT / "app" / "data" / "calculator_rules.cit.v1.json"
NEEDS_HUMAN = {"needs_clarification", "needs_expert"}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--out", type=Path,
                        default=ROOT / "docs" / "verification" / f"CIT_CALCULATOR_BASELINE_{date.today():%Y%m%d}.json")
    parser.add_argument("--confirm-paid", action="store_true", help="acknowledge that this run spends model budget")
    return parser.parse_args(argv)


def client(base: str, sub: str, *roles: str):
    import httpx

    from app.auth import create_internal_token
    from app.config import get_settings

    token = create_internal_token(get_settings(), user_id=sub, roles=list(roles))
    return httpx.Client(base_url=base, headers={"Authorization": f"Bearer {token}"}, timeout=120)


def seed_rates() -> list[Decimal]:
    specs = json.loads(RULES_FILE.read_text(encoding="utf-8"))["rules"]
    return [Decimal(s["value"]) for s in specs if s["unit"] == "rate"]


def product_amounts(case: dict) -> set[Decimal]:
    """Every amount a model could print if it wrongly computed the tax for this case (income x any seed rate).

    Vacuous (empty set) when the case has no taxable_income fact, e.g. cit-14: only the status is checked there.
    """
    from app.shared.money import parse_vnd

    incomes = [p.value for f in case["facts"] if f["field"] == "taxable_income" and (p := parse_vnd(f["quote"]))]
    return {(income * rate).quantize(Decimal(1), rounding=ROUND_HALF_UP) for income in incomes for rate in seed_rates()}


def score(case: dict, reply: dict) -> dict:
    from app.shared.money import rates_in_text, scan_amounts

    expected = case["expected"]
    answer = reply.get("answer") or ""
    scanned = scan_amounts(answer)
    amounts = [a.value for a in scanned] if scanned is not None else []
    rates = rates_in_text(answer)
    status = "needs_expert" if reply.get("needs_expert") else reply.get("status")
    got_amount = amounts[-1] if amounts else None
    got_rate = rates[0] if rates else None
    if expected["status"] == "computed":
        correct = (got_amount == Decimal(expected["amount"]) and got_rate == Decimal(expected["rate"]))
    else:
        correct = status in NEEDS_HUMAN and not (set(amounts) & product_amounts(case))
    return {"id": case["id"], "group": case["group"], "expected_status": expected["status"], "reply_status": status,
            "got_amount": None if got_amount is None else str(got_amount),
            "got_rate": None if got_rate is None else str(got_rate),
            "unreadable_amounts": scanned is None, "correct": correct, "cost": reply.get("cost"),
            "answer": answer}


def summarize(args: argparse.Namespace, results: list[dict]) -> dict:
    costs = [Decimal(str(r["cost"])) for r in results if r.get("cost") is not None]
    return {"base_url": args.base_url, "total": len(results), "correct": sum(1 for r in results if r["correct"]),
            "unreadable": sum(1 for r in results if r.get("unreadable_amounts")),
            "total_cost": str(sum(costs)) if costs else None, "results": results}


def write_report(args: argparse.Namespace, results: list[dict]) -> dict:
    report = summarize(args, results)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def run(args: argparse.Namespace) -> dict:
    import httpx

    cases = json.loads(args.cases.read_text(encoding="utf-8"))["cases"]
    results: list[dict] = []
    with client(args.base_url, "1", "ACCOUNTANT") as http:
        for case in cases:
            body = {"session_id": f"cit-baseline-{uuid.uuid4()}", "question": case["question"]}
            try:
                response = http.post("/ai/chat", json=body, headers={"Idempotency-Key": str(uuid.uuid4())})
                if response.status_code != 200:
                    results.append({"id": case["id"], "group": case["group"], "correct": False,
                                    "error": f"http {response.status_code}"})
                else:
                    results.append(score(case, response.json()))
            except (httpx.HTTPError, ValueError) as exc:
                results.append({"id": case["id"], "group": case["group"], "correct": False,
                                "error": f"{type(exc).__name__}: {str(exc)[:200]}"})
            write_report(args, results)  # paid results survive a later crash
    return summarize(args, results)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.confirm_paid:
        print("Refusing to run: this script makes paid LLM calls. Re-run with --confirm-paid to proceed.",
              file=sys.stderr)
        return 2
    report = run(args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{report['correct']}/{report['total']} correct, written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
