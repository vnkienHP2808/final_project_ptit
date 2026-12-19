"""Saved supermarket runs as LangSmith experiments (Việc còn dở B2; 0 USD, no model call, nothing re-run).

    python -m tests.eval.langsmith_import_runs            # dry run: per version, rows and the manual pass count
    python -m tests.eval.langsmith_import_runs --push     # create the experiments that do not exist yet
    python -m tests.eval.langsmith_import_runs --push --replace   # delete and re-create them

One experiment per agent prompt version on the dataset `smallbiz-supermarket-qa` (langsmith_datasets.py). Each saved
answer is one run with its latency (LangSmith only takes runs that start within 24 h of now, so a run starts at
import time and keeps its duration; the time it was answered is the metadata `answered_at`). The manual binary grade
against `check` is the feedback `check_pass` (comment = the grader's reason) and the recorded model cost is `cost_usd`.
A transport error is a run with an error and grade 0, as in the grade tables. Questions no longer in the dataset
(032, 036, 037, removed 14/11) are left out, so the pass counts are over the 47-question set.

Grades: v4 and v5 from the per-question tables `FULL50_V4_V5_20261122/grades_*.md`; v2 from the two SUMMARY files of
11/11 and 13/11, which list every failed question (there is no per-question table). All were graded by the agent
operator, not yet by the user.
"""

import argparse
import json
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from tests.eval.langsmith_datasets import example_id

SERVICE = Path(__file__).resolve().parents[2]
VERIFY = SERVICE / "docs/verification"
DATASET = "smallbiz-supermarket-qa"
NAMESPACE = uuid.UUID("0b8f3e61-5d2a-4f7c-8e19-6a4c2d7b9e05")

# v2 failures (FULL50_PROMPT_V2_20261111/SUMMARY.md §3, FULL50_PROMPT_V2_FINISH_20261113/SUMMARY.md; 024 graded "sai"
# in FULL50_V4_V5_20261122/SUMMARY.md). Every other question 001-050 passed.
V2_FAILED = {
    "004": "chỉ nêu nhánh khuyến mại, thiếu chiết khấu thương mại",
    "008": "không nêu chi phí TNDN của hàng hủy (lý do như các lần trước)",
    "016": "phân biệt sai nội dung bắt buộc hay không chỉ ở dòng \"Nguồn trong kho chưa có\"",
    "021": "cách xử lý hóa đơn/chứng từ đã lập tại quầy không có (lý do như các lần trước)",
    "022": "vẫn sai như v1 (lý do như các lần trước)",
    "023": "không tách tài liệu bắt buộc với hồ sơ hỗ trợ (lý do như các lần trước)",
    "024": "hồ sơ hủy hàng đủ nhưng không nêu phần tổn thất được bồi thường",
    "031": "không phân biệt không có hóa đơn GTGT với không có hóa đơn hợp pháp (lý do như các lần trước)",
    "032": "vẫn sai như v1",
    "036": "vẫn sai như v1",
    "037": "vẫn sai như v1",
    "040": "lỗi context_resolution_unavailable ở bước rewrite (lỗi tính là sai; chạy lại thì đạt)",
    "042": "nói lẫn bên khấu trừ, nộp thay (nền tảng hay doanh nghiệp); sát ranh giới",
    "043": "không nêu yêu cầu nguồn gốc chuyên ngành",
    "044": "lỗi jev_unavailable ở bước xếp hạng (lỗi tính là sai; chạy lại thì đạt)",
    "047": "đổi trả/chiết khấu chỉ nằm ở dòng \"nguồn chưa có\"",
}


@dataclass(frozen=True)
class Version:
    name: str  # experiment name on LangSmith
    label: str
    description: str


VERSIONS = {
    "v2": Version("supermarket-agent-v2-20261111", "v2",
                  "Prompt agent v2, 11/11 (002-039) và 13/11 (001, 040-050); FULL50_PROMPT_V2_*. Chấm tay sơ bộ."),
    "v4": Version("supermarket-agent-v4-20261122", "v4",
                  "Prompt agent v4, 22/11 (001-032); FULL50_V4_V5_20261122. Chấm tay sơ bộ."),
    "v5": Version("supermarket-agent-v5-20261122", "v5",
                  "Prompt agent v5, 22/11 (001-042); FULL50_V4_V5_20261122. Chấm tay sơ bộ."),
}


def answer_file(version: str, qid: str) -> Path:
    if version == "v2":
        late = VERIFY / f"FULL50_PROMPT_V2_FINISH_20261113/v2/retail_{qid}.json"
        return late if qid == "001" or int(qid) >= 40 else VERIFY / f"FULL50_PROMPT_V2_20261111/retail_{qid}.json"
    return VERIFY / f"AGENT_TOOLS_20261118/full50_{version}/retail_{qid}_a.json"


ROW = re.compile(r"^\| (\d{3}) \| ([^|]+) \| ([^|]+) \| (.+) \|\s*$")


def table_grades(column: int) -> dict[str, tuple[int, str]]:
    """Grades of one version from FULL50_V4_V5_20261122/grades_*.md; column 0 = v5, 1 = v4. "—" (not run) is
    left out."""
    out: dict[str, tuple[int, str]] = {}
    for path in sorted((VERIFY / "FULL50_V4_V5_20261122").glob("grades_*.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            match = ROW.match(line)
            if not match:
                continue
            qid, cells, reason = match.group(1), (match.group(2).strip(), match.group(3).strip()), match.group(4)
            cell = cells[column]
            if cell.startswith("đạt"):
                out[qid] = (1, reason.strip())
            elif cell.startswith("sai"):
                out[qid] = (0, reason.strip() if "lỗi" not in cell else f"{cell}. {reason.strip()}")
    return out


def grades(version: str) -> dict[str, tuple[int, str]]:
    if version == "v2":
        return {f"{n:03d}": ((0, V2_FAILED[f"{n:03d}"]) if f"{n:03d}" in V2_FAILED else (1, ""))
                for n in range(1, 51)}
    return table_grades({"v5": 0, "v4": 1}[version])


@dataclass(frozen=True)
class SavedRun:
    qid: str
    run_id: str
    example_id: str
    question: str
    outputs: dict[str, Any]
    start: datetime
    end: datetime
    error: str | None
    cost_usd: float
    score: int
    reason: str
    prompts: dict[str, str]


def saved_runs(version: str, dataset_ids: set[str]) -> list[SavedRun]:
    out = []
    for qid, (score, reason) in sorted(grades(version).items()):
        row_id = f"retail_{qid}"
        if row_id not in dataset_ids:
            continue
        record = json.loads(answer_file(version, qid).read_text(encoding="utf-8"))
        turn = record["turns"][0]
        response = turn.get("response") or {}
        error = None
        if turn.get("transport_error"):
            error = turn["transport_error"]
        elif response.get("status") == "error":
            error = response.get("error_code") or "error"
        start = datetime.fromisoformat(record["started_at_utc"])
        outputs = {"answer": response.get("answer", ""), "status": response.get("status"),
                   "citations": [{"document_number": c.get("document_number"),
                                  "structure_path": c.get("structure_path")} for c in response.get("citations") or []],
                   "caveats": response.get("caveats") or [], "intent": response.get("intent"),
                   "trace_id": response.get("trace_id")}
        out.append(SavedRun(qid=qid, run_id=str(uuid.uuid5(NAMESPACE, f"{version}:{row_id}")),
                            example_id=example_id(DATASET, row_id), question=turn["request"]["question"],
                            outputs=outputs, start=start, end=start + timedelta(seconds=float(turn["latency_s"])),
                            error=error, cost_usd=float(record.get("trace_cost_recorded_usd") or 0), score=score,
                            reason=reason, prompts=record.get("runtime_prompts") or {}))
    return out


def push(client: Any, version: str, runs: list[SavedRun], *, replace: bool) -> str:
    spec = VERSIONS[version]
    if client.has_project(spec.name):
        if not replace:
            return "exists, skipped"
        client.delete_project(project_name=spec.name)
    dataset = client.read_dataset(dataset_name=DATASET)
    client.create_project(spec.name, description=spec.description, reference_dataset_id=dataset.id,
                          metadata={"agent_prompt": spec.label, "graded_by": "agent operator (sơ bộ)",
                                    "source": "docs/verification", "imported": "langsmith_import_runs.py",
                                    **{f"prompt_{k}": v for k, v in (runs[0].prompts if runs else {}).items()}})
    now = datetime.now(UTC)
    for i, run in enumerate(runs):
        start = now + timedelta(milliseconds=i)
        client.create_run("tax_qa_saved", {"question": run.question}, "chain", id=run.run_id,
                          project_name=spec.name, reference_example_id=run.example_id, outputs=run.outputs,
                          start_time=start, end_time=start + (run.end - run.start), error=run.error,
                          extra={"metadata": {"row_id": f"retail_{run.qid}", "agent_prompt": spec.label,
                                              "answered_at": run.start.isoformat()}})
    client.flush()
    for run in runs:
        client.create_feedback(run.run_id, "check_pass", score=run.score, comment=run.reason or None)
        client.create_feedback(run.run_id, "cost_usd", score=round(run.cost_usd, 6))
    client.flush()
    return "created"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--push", action="store_true", help="send to LangSmith (default: dry run)")
    parser.add_argument("--replace", action="store_true", help="with --push: delete and re-create the experiments")
    args = parser.parse_args()
    from tests.eval.langsmith_datasets import supermarket_examples

    dataset_ids = {e.metadata["row_id"] for e in supermarket_examples()}
    client = None
    if args.push:
        from langsmith import Client

        from app.config import get_settings

        settings = get_settings()
        if not settings.langsmith_api_key:
            raise SystemExit("LANGSMITH_API_KEY is not set (root .env)")
        client = Client(api_key=settings.langsmith_api_key, api_url=settings.langsmith_endpoint or None)
    for version in VERSIONS:
        runs = saved_runs(version, dataset_ids)
        passed, errors = sum(r.score for r in runs), sum(bool(r.error) for r in runs)
        state = push(client, version, runs, replace=args.replace) if client else "dry run"
        print(f"{VERSIONS[version].name}: {len(runs)} runs, check_pass {passed}/{len(runs)}, errors {errors}, "
              f"cost {sum(r.cost_usd for r in runs):.4f} USD [{state}]")


if __name__ == "__main__":
    main()
