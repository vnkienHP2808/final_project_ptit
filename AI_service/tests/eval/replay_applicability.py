"""Replay deterministic validation on saved answers, with no model clients or generated answers."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from app.config import Settings
from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.workflows.nodes.verification import make_nodes

HERE = Path(__file__).resolve().parent


async def replay(source: Path, output: Path):
    if output.exists() or output.resolve() == source.resolve():
        raise ValueError("Replay output must be new")
    golden = HERE / "golden_qa.jsonl"
    saved = json.loads(source.read_text(encoding="utf-8"))
    if saved["manifest"]["dataset_sha256"] != hashlib.sha256(golden.read_bytes()).hexdigest():
        raise ValueError("Saved answers use a different golden dataset")
    questions = {r["id"]: r for r in map(json.loads, golden.read_text(encoding="utf-8").splitlines())}
    validate = make_nodes(TaxQADeps(None, None, Settings(_env_file=None)), None)["validate_answer"]
    checked = []
    for row in saved["outcomes"]:
        if row["status"] != "answered":
            continue
        state = {
            "question": questions[row["question_id"]]["query"],
            "history": [], "company_context": {}, "intent": "tax_question", "source_type": "legal", "answer": row,
            "context_chunks": [{**c, "label": f"C{i}"} for i, c in enumerate(row["retrieval"]["expanded"], 1)],
        }
        first = await validate(state)
        last = await validate({**state, "retry_count": 1})
        checked.append({
            "id": row["question_id"], "first_validation_error": first["validation_error"],
            "application_risks": (first.get("citation_check") or {}).get("applicability_guard", []),
            "unchanged_draft_after_retry": last.get("answer", {}), "final_validation_error": last["validation_error"],
        })
    record = {
        "kind": "deterministic_validation_of_saved_answers_not_new_generation_or_accuracy",
        "context_assumption": "original baseline questions, empty user history and company profile",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "paid_calls": 0,
        "checked_answered": len(checked),
        "intercepted": [r["id"] for r in checked if r["application_risks"]], "reviews": checked,
    }
    with output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in record.items() if k != "reviews"}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(replay(args.source, args.output))


if __name__ == "__main__":
    main()
