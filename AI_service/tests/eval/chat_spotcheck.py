"""Replay UTF-8 case files through the local chat API, preserving every response.

Preparation is offline by default. --live and explicit --ids enable paid calls.
Questions are never embedded in a shell pipeline; stdout carries ASCII progress
only, and each response is checkpointed before printing. POSTs are never retried.
"""

import argparse
import hashlib
import json
import re
import time
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

import httpx


def validate_question(question: str) -> None:
    if not question.strip():
        raise ValueError("Empty question")
    if "\ufffd" in question or re.search(r"\w\?+\w", question):
        raise ValueError("Question contains likely encoding damage; restore the UTF-8 source before calling the API")


def prepare_cases(path: Path, ids: list[str], on_date: str) -> list[dict]:
    date.fromisoformat(on_date)
    cases = json.loads(path.read_text(encoding="utf-8"))["questions"]
    known = {case["id"] for case in cases}
    if len(known) != len(cases) or len(set(ids)) != len(ids) or set(ids) - known:
        raise ValueError("Duplicate or unknown case IDs")
    selected = []
    for case in cases:
        if case["id"] not in ids:
            continue
        validate_question(case["question"])
        # Verify the exact UTF-8 JSON round trip used by the transport.
        payload = {
            "session_id": f"spotcheck-{case['id']}-{uuid4()}",
            "question": case["question"],
            "company_context": case.get("company_context", {}),
            "as_of_date": on_date,
        }
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        assert json.loads(encoded)["question"] == case["question"]
        selected.append({
            "id": case["id"],
            "request": payload,
            "question_sha256": hashlib.sha256(case["question"].encode("utf-8")).hexdigest(),
            "expected_points": case.get("expected_points", []),
        })
    return selected


def run_cases(cases: list[dict], client, token: str, report: dict, out: Path) -> None:
    for case in cases:
        started = time.perf_counter()
        result = {"id": case["id"], "session_id": case["request"]["session_id"]}
        try:
            response = client.post(
                "http://127.0.0.1:8000/ai/chat",
                content=json.dumps(case["request"], ensure_ascii=False).encode("utf-8"),
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=utf-8"},
            )
            result["http_status"] = response.status_code
            result["response"] = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            result.update(error_type=type(exc).__name__, error=str(exc))
        result["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        report["results"].append(result)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # A display failure must never cause a second paid POST.
        try:
            print(json.dumps({"id": case["id"], "status": result.get("response", {}).get("status"),
                              "elapsed_seconds": result["elapsed_seconds"]}, ensure_ascii=True), flush=True)
        except (OSError, UnicodeError):
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--ids", nargs="+", required=True)
    parser.add_argument("--on-date", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    cases = prepare_cases(args.cases, args.ids, args.on_date)
    report = {
        "created_at_utc": datetime.now(UTC).isoformat(),
        "status": "running" if args.live else "prepared_offline",
        "paid_mode": args.live,
        "cases_sha256": hashlib.sha256(args.cases.read_bytes()).hexdigest(),
        "cases": cases,
        "results": [],
    }
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
    if not args.live:
        return
    from app.auth import create_internal_token
    from app.config import get_settings

    with httpx.Client(timeout=240, trust_env=False) as client:
        client.get("http://127.0.0.1:8000/ready").raise_for_status()
        run_cases(cases, client, create_internal_token(get_settings()), report, args.out)
    report["status"] = "completed"
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
