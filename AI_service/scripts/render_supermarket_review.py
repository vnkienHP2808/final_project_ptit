"""Bind manually authored verdicts to saved evidence; render without DB or model calls."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = {
    "pass": "Đạt sơ bộ",
    "partial": "Đạt một phần",
    "material_issue": "Vấn đề căn cứ trọng yếu",
    "clarification_only": "Chỉ hỏi thêm",
    "withheld": "Chưa trả lời",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(args):
    audit = json.loads(args.audit.read_text(encoding="utf-8"))
    manual = json.loads(args.review.read_text(encoding="utf-8"))
    source = json.loads(args.source.read_text(encoding="utf-8"))
    if digest(args.source) != audit["source_sha256"] or args.source.name != manual["reviewed_source"]:
        raise ValueError("Manual review and audit must bind the exact saved run")
    expected = {c["id"] for c in audit["cases"]}
    reviews = manual["cases"]
    if len(reviews) != 50 or len({c["id"] for c in reviews}) != 50 or {c["id"] for c in reviews} != expected:
        raise ValueError("Review must contain exactly the same 50 distinct cases")
    by_id = {c["id"]: c for c in audit["cases"]}
    cases = []
    for review in reviews:
        if review["verdict"] not in LABELS or not review["reason"].strip() or not review["action"].strip():
            raise ValueError("A verdict, reason or next action is missing")
        evidence = by_id[review["id"]]
        if review["verdict"] == "pass" and (
            evidence["response"]["status"] != "answered"
            or not evidence["citation_checks"]
            or any(not c["quote_matches"] or not c["metadata_valid_on_date"] for c in evidence["citation_checks"])
            or evidence["answer_labels_without_citation"]
            or evidence["caveat_labels_without_citation"]
        ):
            raise ValueError("A provisional pass still needs an answered response with structurally valid citations")
        cases.append(
            {
                **review,
                "question": evidence["question"],
                "review_criterion": evidence["review_criterion"],
                "original_response": evidence["response"],
                "citation_checks": evidence["citation_checks"],
            }
        )
    counts = Counter(c["verdict"] for c in cases)
    summary = {
        "total": len(cases),
        "verdict_counts": {k: counts[k] for k in LABELS},
        "strict_provisional_pass_ratio": counts["pass"] / len(cases),
        "original_status_counts": source["summary"]["statuses"],
        "original_answered_cases": sum(c["original_response"]["status"] == "answered" for c in cases),
        "paid_model_calls_this_review": 0,
        "root_cause_tags_not_exclusive_or_proven_causality": dict(Counter(t for c in cases for t in c["root_causes"])),
    }
    result = {
        "kind": manual["kind"],
        "reviewer": manual["reviewer"],
        "review_date": manual["review_date"],
        "source_sha256": digest(args.source),
        "source_dataset_sha256": audit["dataset_sha256"],
        "audit_sha256": digest(args.audit),
        "manual_review_sha256": digest(args.review),
        "render_script_sha256": digest(Path(__file__)),
        "version_evaluated": source["runtime_prompts"],
        "independent_holdout": False,
        "summary": summary,
        "rubric": manual["rubric"],
        "limitations": manual["limitations"],
        "external_cross_checks": manual["external_cross_checks"],
        "cases": cases,
    }
    lines = [
        "# Chấm nội dung 50 phản hồi siêu thị đã lưu — 26/10/2026",
        "",
        "Đánh giá thủ công của Codex trên lượt v5 đã lưu; không gọi model trả phí. "
        "Đây không phải kết quả toàn bộ codev7 đang chạy, xác nhận của chuyên gia thuế hay phép đo trên tập độc lập.",
        "",
        "## Kết quả",
        "",
        "| Nhóm | Số câu | Tỷ lệ trên50 |",
        "|---|---:|---:|",
    ]
    for key, label in LABELS.items():
        lines.append(f"| {label} | {counts[key]} | {counts[key] / len(cases):.0%} |")
    lines.extend(
        [
            "",
            "Tỷ lệ32/50answered trước đây chỉ là trạng thái luồng. Lần chấm này chỉ coi10/50 đạt sơ bộ theo rubric. "
            "Không chuyển tỷ lệ này thành độ chính xác pháp lý của hệ thống hiện tại.",
            "",
            "## Tiêu chí và giới hạn",
            "",
        ]
    )
    for key, description in manual["rubric"].items():
        lines.append(f"- **{LABELS[key]}:** {description}")
    lines.extend(
        [
            "",
            *["- " + t for t in manual["limitations"]],
            "",
            "## Tổng hợp từng câu",
            "",
            "| Câu | Chấm | Lý do |",
            "|---|---|---|",
        ]
    )
    for c in cases:
        lines.append(f"| [{c['id']}](#{c['id']}) | {LABELS[c['verdict']]} | {c['reason']} |")
    lines.extend(["", "## Bằng chứng từng câu", ""])
    for c in cases:
        response = c["original_response"]
        lines.extend(
            [
                f"### {c['id']}",
                "",
                c["question"],
                "",
                "**Tiêu chí:** " + c["review_criterion"],
                "",
                f"**Chấm:** {LABELS[c['verdict']]} — {c['reason']}",
                "",
                "**Phản hồi đã lưu:**",
                "",
                response["answer"],
                "",
            ]
        )
        if response.get("clarification"):
            lines.extend(["**Hỏi thêm:** " + response["clarification"], ""])
        if response.get("caveats"):
            lines.extend(["**Caveats đã trả:**", "", *["- " + t for t in response["caveats"]], ""])
        for cite in c["citation_checks"]:
            lines.append(f"- [{cite['label']}] {cite['document_number']} — {cite['structure_path']}: {cite['quote']}")
        lines.extend(
            ["", "**Bằng chứng/đối chiếu:** " + "; ".join(c["evidence"]), "", "**Cần làm:** " + c["action"], ""]
        )
    lines.extend(["## Nguồn chính thức đã kiểm tra chọn mẫu", ""])
    for item in manual["external_cross_checks"]:
        lines.append(f"- [{item['key']}]({item['url']}): {item['purpose']}")
    lines.extend(
        [
            "",
            "## Tái lập phần kỹ thuật",
            "",
            "Việc gán verdict là đọc/chấm thủ công trong file review, không được script tự suy từ status hay từ khóa. "
            "Script chỉ kiểm tra đủ50ID, ràng buộc hash, tính tổng và dựng tài liệu.",
            "",
            f"Source SHA256: `{result['source_sha256']}`",
            "",
            f"Manual review SHA256: `{result['manual_review_sha256']}`",
            "",
        ]
    )
    outputs = [args.output.with_suffix(".json"), args.output.with_suffix(".md")]
    if any(p.exists() for p in outputs):
        raise FileExistsError("Use new output paths; never overwrite historical review artifacts")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with outputs[0].open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    with outputs[1].open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines))
    print(json.dumps(summary, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "tests/eval/results/supermarket_live_50_v5_20261026.json")
    parser.add_argument(
        "--audit", type=Path, default=ROOT / "docs/verification/SUPERMARKET_SAVED_SOURCE_AUDIT_V2_20261026.json"
    )
    parser.add_argument("--review", type=Path, default=ROOT / "tests/eval/reviews/supermarket_v5_manual_20261026.json")
    parser.add_argument("--output", type=Path, required=True, help="New basename for .json and .md artifacts")
    render(parser.parse_args())


if __name__ == "__main__":
    main()
