"""Readable questions, responses and trace links; never infer legal correctness from status."""

import argparse
import json
from pathlib import Path


def render(record: dict, artifact_name: str) -> str:
    turns = record.get("turns", [])
    lines = ["# Hội thoại kiểm thử — câu hỏi và phản hồi", "",
             f"Dữ liệu gốc: `{artifact_name}`. Session: `{record.get('session_id')}`.", "",
             "Trạng thái answered và kiểm tra đủ ý do hệ thống trả về không phải điểm chấm đúng pháp lý độc lập.", "",
             "| Lượt | Trạng thái | Đủ ý theo checker | Giây | Chi phí ghi nhận USD |",
             "|---|---|---|---:|---:|"]
    for item in turns:
        response = item.get("response", {})
        checks = (response.get("citation_check") or {}).get("request_checks", [])
        coverage = f"{sum(c['status'] == 'answered' for c in checks)}/{len(checks)}" if checks else "chưa có"
        cost = sum(t.get("estimated_cost_usd", 0) for t in item.get("traces", []))
        lines.append(f"| {item.get('index')} | {response.get('status')} | {coverage} | "
                     f"{item.get('latency_s')} | {cost:.9f} |")
    lines.extend(["", f"Tổng chi phí ghi nhận: {record.get('trace_cost_recorded_usd', 0):.9f} USD.", ""])
    for item in turns:
        response = item.get("response", {})
        lines.extend([f"## Lượt {item.get('index')}: {item.get('id')}", "",
                      "**Người dùng:** " + item.get("request", {}).get("question", ""), "",
                      "**Chatbot:**", "", response.get("answer", ""), ""])
        if response.get("clarification"):
            lines.extend(["**Câu hỏi làm rõ:** " + response["clarification"], ""])
        if response.get("caveats"):
            lines.extend(["**Giới hạn được trả về:**", "", *[f"- {c}" for c in response["caveats"]], ""])
        sources = list(dict.fromkeys(c["document_number"] + " — " + c["structure_path"]
                                     for c in response.get("citations", [])))
        if sources:
            lines.extend(["**Nguồn đã dẫn:**", "", *[f"- {s}" for s in sources], ""])
        lines.extend([f"Trace: `{response.get('trace_id')}`; trạng thái: `{response.get('status')}`; "
                      f"confidence: {response.get('confidence')}; needs_expert: {response.get('needs_expert')}.", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    record = json.loads(args.artifact.read_text(encoding="utf-8"))
    args.output.write_text(render(record, args.artifact.name), encoding="utf-8")
    print(str(args.output))


if __name__ == "__main__":
    main()
