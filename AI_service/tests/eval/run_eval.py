"""Golden-set evaluation of Luồng 1 against a running AI Service (spec mục 4.6.5).

Usage:
    uv run python -m tests.eval.run_eval --base-url http://localhost:8000 [--file tests/eval/golden_qa.jsonl]
"""

import argparse
import asyncio
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import fmean
from uuid import uuid4

import httpx

REFUSAL_CONFIDENCE = 0.3


@dataclass
class GoldenItem:
    id: str
    question: str
    expected_document: str | None
    expected_path: str | None
    must_refuse: bool


def load_items(path: Path) -> list[GoldenItem]:
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "query" in row:  # bộ 50 câu hỏi vàng (build_golden_proposed.py); câu mơ hồ kỳ vọng được hỏi lại
            row = {
                "id": row["id"],
                "question": row["query"],
                "expected_document": row["expected_doc"],
                "expected_path": row["expected_path"],
                "must_refuse": row["must_refuse"] or row["needs_clarification"],
            }
        items.append(GoldenItem(**row))
    return items


def is_refusal(answer: dict) -> bool:
    if answer.get("intent") == "out_of_scope":  # declined by the intent step before retrieval
        return True
    return not answer.get("citations") and (
        bool(answer.get("clarification")) or float(answer.get("confidence", 0)) <= REFUSAL_CONFIDENCE
    )


def cites_expected(item: GoldenItem, answer: dict) -> bool:
    return any(
        c.get("document_number") == item.expected_document
        and str(c.get("structure_path", "")).startswith(item.expected_path or "")
        for c in answer.get("citations", [])
    )


def score(items: list[GoldenItem], answers: dict[str, dict]) -> dict:
    answerable = [i for i in items if not i.must_refuse]
    unanswerable = [i for i in items if i.must_refuse]
    failures = []
    cited_ok = refused_ok = 0
    for item in items:
        answer = answers[item.id]
        ok = is_refusal(answer) if item.must_refuse else cites_expected(item, answer)
        if ok:
            refused_ok += item.must_refuse
            cited_ok += not item.must_refuse
        else:
            failures.append({"id": item.id, "question": item.question, "answer": answer})
    latencies = [float(a.get("latency_s", 0)) for a in answers.values()]
    return {
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "citation_accuracy": round(cited_ok / len(answerable), 4) if answerable else None,
        "refusal_accuracy": round(refused_ok / len(unanswerable), 4) if unanswerable else None,
        "mean_latency_s": round(fmean(latencies), 3) if latencies else None,
        "needs_expert_rate": round(sum(bool(a.get("needs_expert")) for a in answers.values()) / len(answers), 4)
        if answers
        else None,
        "failures": failures,
    }


async def ask_all(base_url: str, token: str, items: list[GoldenItem]) -> dict[str, dict]:
    answers: dict[str, dict] = {}
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(base_url=base_url, headers=headers, timeout=180) as client:
        for item in items:
            started = time.perf_counter()
            response = await client.post("/ai/chat", json={"session_id": f"eval-{uuid4()}", "question": item.question})
            response.raise_for_status()
            answers[item.id] = {**response.json(), "latency_s": round(time.perf_counter() - started, 3)}
            print(f"{item.id}: {answers[item.id]['latency_s']}s, citations={len(answers[item.id]['citations'])}")
    return answers


async def run_retrieval_commands(args: argparse.Namespace) -> None:
    from app.config import get_settings
    from tests.eval import retrieval_eval as ev

    settings = get_settings()
    if args.calibrate_threshold:
        records = await ev.run_retrieval(ev.load_questions(), args.refresh_inputs)
        result = ev.calibrate(records)
        (ev.RESULTS / "threshold_calibration.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        figure = ev.FIGURES / "H1_threshold_calibration.png"
        ev.plot_calibration(result, 0.35, figure)
        keep = ("n_answerable_dev", "n_out_of_scope_dev", "best_youden", "best_with_min_accept")
        print(json.dumps({k: result[k] for k in keep}, ensure_ascii=False, indent=1))
        print(f"figure: {figure}")
    if args.run_full_eval:
        records = (
            ev.load_run()
            if ev.RUN_FILE.exists() and not args.calibrate_threshold
            else await ev.run_retrieval(ev.load_questions(), args.refresh_inputs)
        )
        threshold = args.threshold if args.threshold is not None else settings.relevance_threshold
        gold = await ev.gold_articles([c for r in records for c in r.question.gold_chunk_ids])
        report = ev.evaluate(records, gold, threshold, split="test")
        # Sensitivity only (nothing is selected here): the same test split under the other candidate thresholds.
        report["threshold_sensitivity"] = {
            str(t): {
                k: v["mean"]
                for k, v in ev.evaluate(records, gold, t, split="test")["summary"].items()
                if k
                in {
                    "answerable_accepted_by_gate",
                    "out_of_scope_refused_by_gate",
                    "out_of_scope_refused_by_intent_or_gate",
                }
            }
            for t in sorted({0.35, 0.55, threshold})
        }
        (ev.RESULTS / "retrieval_metrics_test.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        ev.plot_retrieval_metrics(report["summary"], ev.FIGURES / "H2_retrieval_metrics_test.png")
        print(json.dumps(report["summary"], ensure_ascii=False, indent=1))


def main() -> None:
    from app.auth import create_internal_token
    from app.config import get_settings

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--file", type=Path, default=Path(__file__).with_name("golden_qa.jsonl"))
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("results.json"))
    parser.add_argument(
        "--calibrate-threshold", action="store_true", help="choose RELEVANCE_THRESHOLD on the dev split"
    )
    parser.add_argument("--run-full-eval", action="store_true", help="retrieval metrics on the test split")
    parser.add_argument("--refresh-inputs", action="store_true", help="redo intent/rewrite instead of using the cache")
    parser.add_argument("--threshold", type=float, default=None, help="gate threshold for --run-full-eval")
    args = parser.parse_args()

    if args.calibrate_threshold or args.run_full_eval:
        asyncio.run(run_retrieval_commands(args))
        return

    items = load_items(args.file)
    token = create_internal_token(get_settings(), user_id="eval")
    answers = asyncio.run(ask_all(args.base_url, token, items))
    report = score(items, answers)
    args.out.write_text(
        json.dumps({"items": [asdict(i) for i in items], "report": report}, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    summary = {k: v for k, v in report.items() if k != "failures"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"{len(report['failures'])} failure(s); details in {args.out}")


if __name__ == "__main__":
    main()
