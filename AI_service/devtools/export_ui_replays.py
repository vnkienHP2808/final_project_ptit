"""Export a small, explicitly historical UI fixture without modifying evaluation sources."""

import hashlib
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]


def export():
    source = ROOT / "tests/eval/results/baseline_closeout_dev_20261024.json"
    golden = ROOT / "tests/eval/golden_qa.jsonl"
    saved = json.loads(source.read_text(encoding="utf-8"))
    if hashlib.sha256(golden.read_bytes()).hexdigest() != saved["manifest"]["dataset_sha256"]:
        raise ValueError("Source/golden mismatch")
    questions = {r["id"]: r for r in map(json.loads, golden.read_text(encoding="utf-8").splitlines())}
    selected = {"gqa_003", "gqa_009", "gqa_030", "gqa_034", "gqa_045"}
    cases = []
    for row in saved["outcomes"]:
        qid = row["question_id"]
        if qid not in selected:
            continue
        response = {
            k: row.get(k)
            for k in ["answer", "citations", "confidence", "status", "clarification_text", "caveats", "citation_check"]
        }
        response.update(
            session_id=f"replay-{qid}",
            message_id=str(uuid5(NAMESPACE_URL, qid)),
            clarification=response.pop("clarification_text"),
            needs_expert=row.get("needs_expert", False),
            intent="tax_question",
            trace_id=f"historical-{qid}",
            error_code=row.get("error"),
        )
        cases.append(
            {
                "id": qid,
                "question": questions[qid]["query"],
                "date": questions[qid]["as_of_date"],
                "note": "Audit đã phát hiện kết luận thiếu dữ kiện trong output cũ này."
                if qid in {"gqa_003", "gqa_045"}
                else "Output của phiên bản trước sửa; chưa chạy model lại.",
                "response": response,
            }
        )
    target = ROOT / "test_ui/src/mocks/replays.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "source": str(source.relative_to(ROOT)).replace("\\", "/"),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "cases": cases,
    }
    with target.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)
    print(f"Exported {len(cases)} historical UI cases; source unchanged, no provider calls.")


if __name__ == "__main__":
    export()
