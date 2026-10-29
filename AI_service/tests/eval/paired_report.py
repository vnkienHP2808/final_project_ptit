"""Compare saved baseline/JEV results after checking experimental controls. No API calls."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_pair(baseline: dict, jev: dict, expected_questions=50) -> None:
    for source, enabled in [(baseline, False), (jev, True)]:
        manifest = source["manifest"]
        if not source.get("complete") or source.get("corpus_changed"):
            raise ValueError("Both answer runs must be complete with unchanged corpus")
        if manifest.get("settings", {}).get("enable_jev") is not enabled:
            raise ValueError("Wrong baseline/JEV mode")
        if not manifest.get("corpus") or source.get("corpus_after") != manifest.get("corpus"):
            raise ValueError("Corpus fingerprint missing or inconsistent")
        ids = [o["question_id"] for o in source["outcomes"]]
        if len(ids) != expected_questions or len(set(ids)) != expected_questions:
            raise ValueError("Wrong question count or duplicate IDs")
    if {o["question_id"] for o in baseline["outcomes"]} != {o["question_id"] for o in jev["outcomes"]}:
        raise ValueError("Different question sets")
    left, right = baseline["manifest"], jev["manifest"]
    if left.get("reference_policy") != right.get("reference_policy"):
        raise ValueError("Reference date policy differs between modes")
    for key in [
        "models",
        "versions",
        "prompts",
        "runtime_prompt_versions",
        "source_sha256",
        "dataset_sha256",
        "corpus",
    ]:
        if key not in left or key not in right or left[key] != right[key]:
            raise ValueError(f"Experimental control changed: {key}")
    if {k: v for k, v in left["settings"].items() if k != "enable_jev"} != {
        k: v for k, v in right["settings"].items() if k != "enable_jev"
    }:
        raise ValueError("Settings differ beyond the JEV switch")


def validate_judge(source: Path, outcomes: dict, judge: dict) -> None:
    eligible = {o["question_id"] for o in outcomes["outcomes"] if o["status"] == "answered" and o.get("citations")}
    judged = [r["id"] for r in judge["judged"]]
    if not judge.get("complete") or set(judged) != eligible or len(judged) != len(set(judged)):
        raise ValueError("RAGAS coverage incomplete; do not publish a full comparison")
    if judge["source_sha256"] != hashlib.sha256(source.read_bytes()).hexdigest():
        raise ValueError("RAGAS is bound to a different answer source")


def write_report(baseline_path, jev_path, baseline_judge_path, jev_judge_path, output):
    if output.exists() or output.resolve() in {
        p.resolve() for p in [baseline_path, jev_path, baseline_judge_path, jev_judge_path]
    }:
        raise ValueError("Comparison output must be new")
    baseline, jev = read(baseline_path), read(jev_path)
    validate_pair(baseline, jev)
    judges = read(baseline_judge_path), read(jev_judge_path)
    for path, source, judge in zip([baseline_path, jev_path], [baseline, jev], judges, strict=True):
        validate_judge(path, source, judge)
    if any(judges[0].get(k) != judges[1].get(k) for k in ["judge", "prompts", "max_tokens"]):
        raise ValueError("Judge/model/prompt protocol differs between modes")
    model = baseline["manifest"]["models"][0]
    scores = baseline["scores"][model], jev["scores"][model]
    applicable = bool(baseline["manifest"].get("reference_policy"))
    reference_label = "theo ngày" if applicable else "legacy"
    lines = [
        "# Baseline RAG vs RAG + JEV",
        "",
        "50 câu đã dùng trước đây; đây là đối chứng mô tả, không phải holdout độc lập.",
        "",
        "| Chỉ số | Baseline | RAG + JEV |",
        "|---|---|---|",
    ]
    for title, key in [
        (
            f"Recall@5 văn bản + Điều {reference_label}",
            "recall_applicable_article_at5" if applicable else "recall_article_at5",
        ),
        (f"Recall@5 chunk {reference_label}", "recall_applicable_chunk_at5" if applicable else "recall_chunk_at5"),
        (f"MRR@5 chunk {reference_label}", "mrr_applicable_chunk_at5" if applicable else "mrr_chunk_at5"),
        ("Hit văn bản vàng", "cites_expected_doc"),
        ("Quote khớp", "quotes_verbatim"),
        ("Độ trễ trung bình graph (giây)", "latency_mean_s"),
        ("Chi phí trace (USD)", "cost_total_usd"),
    ]:
        lines.append(f"| {title} | {scores[0].get(key, 'chưa đo')} | {scores[1].get(key, 'chưa đo')} |")
    for metric in ["faithfulness", "answer_relevancy"]:
        values = [j["summary"].get(metric, {}) for j in judges]
        lines.append(
            f"| RAGAS {metric} (mean; n) | {values[0].get('mean')}; {values[0].get('n', 0)} | "
            f"{values[1].get('mean')}; {values[1].get('n', 0)} |"
        )
    for source in [baseline, jev]:
        mode = "JEV" if source["manifest"]["settings"]["enable_jev"] else "baseline"
        lines += [
            "",
            f"Trạng thái {mode}: "
            + json.dumps(dict(Counter(o["status"] for o in source["outcomes"])), ensure_ascii=False),
        ]
    lines += [
        "",
        "Chỉ số nguồn theo ngày dùng cùng policy và metadata đã khóa ở hai mode; "
        "nguồn ngoài khoảng hiệu lực được lưu riêng. Các chỉ số legacy vẫn nằm trong JSON gốc."
        if applicable
        else "Nguồn của lượt cũ chưa có policy theo ngày; các chỉ số trên dùng legacy gold.",
        "",
        "RAGAS chỉ chấm câu có trả lời/citation; phải đọc cùng độ phủ, từ chối và lỗi. "
        "Hit văn bản/quote không thay chấm nội dung pháp lý. "
        "Không tự kết luận cải thiện nếu số liệu không hỗ trợ.",
        "",
    ]
    output.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["baseline", "jev", "baseline-judge", "jev-judge", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    write_report(args.baseline, args.jev, args.baseline_judge, args.jev_judge, args.output)


if __name__ == "__main__":
    main()
