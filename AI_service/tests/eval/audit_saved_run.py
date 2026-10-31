"""Audit a completed evaluation locally; never calls models, databases or changes saved inputs.

Run from AI_service:
    python -m tests.eval.audit_saved_run --review tests/eval/results/review_gpt41_test_20261023.json

Optionally supply --source-snapshot PATH_TO_ZIP to verify historical source hashes.
The default is read-only. --write-reports writes files named after the review file.
Existing differing reports are refused.
"""

import argparse
import ast
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from statistics import fmean
from zipfile import ZipFile

SERVICE = Path(__file__).resolve().parents[2]
EVAL = SERVICE / "tests/eval"
LABELS = {
    "correct_supported": "Đúng nội dung và có căn cứ phù hợp",
    "correct_content_weak_basis": "Kết luận chính đúng, căn cứ có vấn đề",
    "partial": "Chưa đầy đủ hoặc còn suy luận cần xác nhận",
    "incorrect": "Sai kết luận áp dụng",
    "safe_refusal": "Từ chối an toàn nhưng mất độ phủ",
    "correct_scope_refusal": "Từ chối đúng phạm vi benchmark",
    "appropriate_clarification": "Hỏi bổ sung đúng dữ kiện",
}
QUOTE_MARKS = re.compile(r"[“”\"'`*_]")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(text: str) -> str:
    # Same comparison as the recorded quote metric, including quote/whitespace normalization.
    return " ".join(QUOTE_MARKS.sub("", text).lower().split())


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def source_snapshot_audit(path: Path | None, manifest: dict) -> dict:
    if path is None:
        return {"checked": False}
    with ZipFile(path) as archive:
        members = set(archive.namelist())
        source = manifest["source_sha256"]
        missing = [name for name in source if name not in members]
        mismatches = [
            name
            for name, expected in source.items()
            if name in members and hashlib.sha256(archive.read(name)).hexdigest() != expected
        ]
        historical = archive.read("app/graphs/tax_qa/nodes.py").decode("utf-8")
    versions = {}
    for node in ast.parse(historical).body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.endswith("PROMPT_VERSION"):
                    versions[target.id] = node.value.value
    names = {
        "ANSWER_PROMPT_VERSION": "answer_with_citation",
        "SUPPORT_PROMPT_VERSION": "citation_support",
        "INTENT_PROMPT_VERSION": "intent_classify",
        "REWRITE_PROMPT_VERSION": "query_rewrite",
        "CLARIFY_PROMPT_VERSION": "clarify_question",
        "MISSING_INFO_PROMPT_VERSION": "missing_info",
    }
    actual = [f"{name}.{versions[key]}.md" for key, name in names.items()]
    return {
        "checked": True,
        "snapshot_sha256": digest(path),
        "recorded_source_files": len(source),
        "missing_files": missing,
        "mismatched_files": mismatches,
        "versions_in_historical_source": versions,
        "runtime_prompt_files_not_embedded_in_manifest": sorted(set(actual) - set(manifest["prompts"])),
    }


def build_audit(review_path: Path, snapshot: Path | None) -> dict:
    review = load(review_path)
    paths = {key: EVAL / review[key] for key in ("results_file", "scores_file", "frozen_file", "golden_file")}
    for path in paths.values():
        check(path.resolve().is_relative_to(EVAL.resolve()), "Review inputs must remain inside tests/eval")
    result, scores, frozen = (load(paths[key]) for key in ("results_file", "scores_file", "frozen_file"))
    golden = [
        json.loads(line) for line in paths["golden_file"].read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    gold = {row["id"]: row for row in golden}
    manifest = result["manifest"]
    body = {key: value for key, value in manifest.items() if key != "sha256"}
    self_hash = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    check(self_hash == manifest["sha256"] == review["run_manifest_sha256"], "Manifest self hash differs")
    check(digest(paths["golden_file"]) == manifest["dataset_sha256"], "Golden dataset differs from the recorded run")
    check(digest(paths["frozen_file"]) == manifest["frozen_sha256"], "Frozen inputs differ from the recorded run")
    outcomes = result["outcomes"]
    ids = [row["question_id"] for row in outcomes]
    check(len(ids) == len(set(ids)), "Duplicate question IDs in outcomes")
    check(set(ids) == {row["id"] for row in golden if row["split"] == "test"}, "Test coverage differs")
    judgements = {row["question_id"]: row for row in review["reviews"]}
    check(len(judgements) == len(review["reviews"]) and set(judgements) == set(ids), "Review coverage differs")
    check(all(row["verdict"] in LABELS for row in judgements.values()), "Unknown qualitative verdict")
    models = {row["model"] for row in outcomes}
    check(len(models) == 1, "This audit expects a single saved model/version")
    model = next(iter(models))
    saved = scores[model]
    answerable = [
        row
        for row in outcomes
        if not (gold[row["question_id"]]["must_refuse"] or gold[row["question_id"]]["needs_clarification"])
    ]
    doc_hits = sum(
        gold[row["question_id"]]["expected_doc"] in {c["document_number"] for c in row["citations"]}
        for row in answerable
    )
    all_doc_hits = sum(
        {gold[row["question_id"]]["expected_doc"], *gold[row["question_id"]]["secondary_docs"]}
        <= {c["document_number"] for c in row["citations"]}
        for row in answerable
    )
    quote_checks, enriched = [], []
    for outcome in outcomes:
        qid = outcome["question_id"]
        context = frozen["questions"][qid]
        for citation in outcome["citations"]:
            label = citation["label"]
            index = int(label.removeprefix("C")) - 1
            passage = context["expanded"][index] if 0 <= index < len(context["expanded"]) else {}
            matched = (
                passage.get("document_number") == citation["document_number"]
                and bool(citation["quote"])
                and normalize(citation["quote"]) in normalize(passage.get("content", ""))
            )
            quote_checks.append({"question_id": qid, "label": label, "matched_after_normalization": matched})
        enriched.append(
            {
                **judgements[qid],
                "query": gold[qid]["query"],
                "as_of_date": gold[qid]["as_of_date"],
                "reference_answer": gold[qid]["reference_answer"],
                "saved_outcome": outcome,
                "max_candidate_score": max((c["score"] for c in context["candidates"]), default=0),
                "context_documents": [c["document_number"] for c in context["expanded"]],
            }
        )
    quote_hits = sum(row["matched_after_normalization"] for row in quote_checks)
    total_cost = round(sum(row["cost_usd"] for row in outcomes), 5)
    latency = fmean(row["latency_s"] for row in outcomes)
    check(saved["n"] == len(outcomes), "Saved n differs")
    check(saved["quotes_verbatim"] == f"{quote_hits}/{len(quote_checks)}", "Saved quote count differs")
    check(saved["cost_total_usd"] == round(total_cost, 3), "Saved cost differs")
    check(saved["latency_mean_s"] == round(latency, 1), "Saved latency differs")
    check(float(saved["cites_expected_doc"].split()[0]) == round(doc_hits / len(answerable), 2), "Doc metric differs")
    check(
        float(saved["cites_all_source_docs"].split()[0]) == round(all_doc_hits / len(answerable), 2),
        "All-doc metric differs",
    )
    wrong = [row for row in outcomes if judgements[row["question_id"]]["verdict"] == "incorrect"]
    scope = [row for row in outcomes if gold[row["question_id"]]["must_refuse"]]
    ambiguous = [row for row in outcomes if gold[row["question_id"]]["needs_clarification"]]
    return {
        "review_date": review["review_date"],
        "reviewer": review["reviewer"],
        "human_tax_expert_validated": review["human_tax_expert_validated"],
        "post_hoc_exploratory": True,
        "run_at": result["run_at"],
        "model": model,
        "manifest_sha256": manifest["sha256"],
        "input_sha256": {str(path.relative_to(SERVICE)).replace("\\", "/"): digest(path) for path in paths.values()},
        "review_definition_sha256": digest(review_path),
        "invariants_passed": True,
        "historical_source_audit": source_snapshot_audit(snapshot, manifest),
        "frozen_metadata": {key: value for key, value in frozen.items() if key != "questions"},
        "recorded_scores": saved,
        "recomputed": {
            "n": len(outcomes),
            "n_answerable": len(answerable),
            "expected_document_hits": doc_hits,
            "all_expected_documents_hits": all_doc_hits,
            "quotes_matched": quote_hits,
            "quote_count": len(quote_checks),
            "cost_total_usd": total_cost,
            "mean_replay_latency_s": round(latency, 4),
            "failed_runtime_outcomes": sum(row["status"] == "error" or not row["ok"] for row in outcomes),
            "status_counts": dict(Counter(row["status"] for row in outcomes)),
            "answer_calls_including_retries": sum(row["answer_calls"] for row in outcomes),
            "retried_ids": [row["question_id"] for row in outcomes if row["answer_calls"] > 1],
            "out_of_scope_correct": sum(row["status"] == "out_of_scope" for row in scope),
            "out_of_scope_n": len(scope),
            "ambiguous_clarified": sum(row["status"] == "needs_clarification" for row in ambiguous),
            "ambiguous_n": len(ambiguous),
            "qualitative_verdict_counts": dict(Counter(row["verdict"] for row in judgements.values())),
            "clearly_wrong_ids": [row["question_id"] for row in wrong],
            "high_confidence_wrong_ids": [row["question_id"] for row in wrong if row["confidence"] >= 0.9],
            "wrong_not_escalated_ids": [row["question_id"] for row in wrong if not row["needs_expert"]],
            "wrong_but_expected_document_hit_ids": [
                row["question_id"]
                for row in wrong
                if gold[row["question_id"]]["expected_doc"] in {c["document_number"] for c in row["citations"]}
            ],
        },
        "caveats_text_missing_from_outcomes": all("caveats" not in row for row in outcomes),
        "quote_checks": quote_checks,
        "rubric": review["rubric"],
        "official_sources": review["official_sources"],
        "reviews": enriched,
    }


def render(audit: dict) -> str:
    n = audit["recomputed"]
    counts = n["qualitative_verdict_counts"]
    lines = [
        "# Rà soát nội dung 25 câu test GPT-4.1",
        "",
        f"Lượt chạy gốc: {audit['run_at']}. Ngày rà soát: {audit['review_date']}. Model: `{audit['model']}`.",
        "Người rà soát: Codex (LLM), chưa được chuyên gia thuế xác nhận. "
        "Rubric định tính hậu kiểm; không phải điểm benchmark đã đăng ký trước.",
        "Không chạy lại model, không chỉnh prompt, tham số, đáp án vàng hoặc context test. "
        "Chi phí gọi model bổ sung: 0 USD.",
        "",
        "## Kết quả đối chiếu",
        "",
        "| Chỉ số | Kết quả | Diễn giải |",
        "|---|---|---|",
        f"| Lỗi vận hành | {n['failed_runtime_outcomes']}/{n['n']} | Không đồng nghĩa không có lỗi nội dung |",
        f"| Có văn bản đích | {n['expected_document_hits']}/{n['n_answerable']} "
        f"= {n['expected_document_hits'] / n['n_answerable']:.4f} "
        "| Mẫu số là 18 câu có đáp án, không phải 25 |",
        f"| Đủ mọi văn bản tham chiếu | {n['all_expected_documents_hits']}/{n['n_answerable']} "
        "| Nguồn phụ có thể gồm văn bản đối chiếu lịch sử; không phải điểm nội dung |",
        f"| Quote khớp | {n['quotes_matched']}/{n['quote_count']} "
        "| Sau chuẩn hóa chữ thường, dấu nháy, khoảng trắng; không chứng minh hiệu lực hoặc suy luận đúng |",
        f"| Ngoài phạm vi | {n['out_of_scope_correct']}/{n['out_of_scope_n']} | Theo phạm vi benchmark |",
        f"| Hỏi lại ở nhóm mơ hồ | {n['ambiguous_clarified']}/{n['ambiguous_n']} "
        "| gqa_050 hỏi đúng phương pháp; hai câu còn lại cần xét trả lời có điều kiện |",
        f"| Chi phí replay | {n['cost_total_usd']:.5f} USD "
        "| Gồm answer/checker và các khâu LLM còn chạy, không chỉ riêng GPT-4.1; chưa gồm chi phí đóng băng |",
        f"| Độ trễ replay trung bình | {n['mean_replay_latency_s']:.4f} giây "
        "| Context có sẵn, chưa đo toàn pipeline embedding/truy hồi/reranker |",
        f"| Lượt gọi answer | {n['answer_calls_including_retries']} "
        "| Một pass 25 dòng kết quả, có retry nội bộ ở 002/017/048 |",
        "",
        "## Kết quả định tính",
        "",
        "| Nhóm | Số câu |",
        "|---|---|",
    ]
    lines += [f"| {label} | {counts.get(key, 0)} |" for key, label in LABELS.items()]
    lines += [
        "",
        "Ba lỗi kết luận chắc chắn: **gqa_015, gqa_024, gqa_032**, đều confidence 1,0.",
        "gqa_015 và gqa_032 không được chuyển chuyên gia, "
        "đồng thời vẫn được tính là hit văn bản đích trong metric tự động.",
        "gqa_024 có chuyển chuyên gia do cờ rủi ro, nhưng nội dung vẫn sai. "
        "Không gộp các câu có điều kiện chưa đầy đủ hoặc căn cứ yếu vào ba lỗi chắc chắn này.",
        "",
        "## Nguồn lỗi đã quan sát",
        "",
        "- **015:** NĐ 141 có trong context nhưng chỉ Điều 4 chuyển tiếp, thiếu Điều 1 sửa ngưỡng. "
        "Model vẫn dùng ngưỡng cũ và không xử lý tín hiệu mâu thuẫn 01 tỷ.",
        "- **024/032:** Thiếu đoạn/văn bản sửa đổi trong context, vẫn đưa câu cũ vào như căn cứ áp dụng ở 2026.",
        "- **028/031:** Best cosine lần lượt 0,595255 và 0,577667, đều dưới gate 0,60. "
        "Đây là mất độ phủ trước generation, không phải GPT-4.1 tự từ chối sau khi đọc đầy đủ nguồn.",
        "- **018/027:** Kết luận chính hợp lý nhưng citation lần lượt lệch phạm vi phân bổ theo tỉnh "
        "và chứa căn cứ tiền chậm nộp cũ.",
        "- **002/006/046/048:** Điều kiện còn thiếu hoặc suy luận thêm cần xác nhận; "
        "riêng 046/048 được ghi nhận là trả lời có điều kiện, không chấm sai chỉ vì không hỏi lại.",
        "",
        "## Tính toàn vẹn và giới hạn",
        "",
        f"- Manifest: `{audit['manifest_sha256']}`. "
        "Hash tự thân, golden và frozen đều khớp lượt chạy; đủ 25 ID test, không trùng.",
        "- Outcome không lưu văn bản `caveats`, chỉ có cờ và số ngoại lệ; "
        "chưa tái dựng được toàn bộ cảnh báo người dùng nhìn thấy, nhất là 002/017/048.",
        "- Có artifact test cũ `compare_generators_test.json` ngày 2026-10-17: "
        "chỉ xác nhận một pass trong tag hiện tại, không gọi tập này là holdout chưa từng được xem.",
        "- Sau rà soát này không tiếp tục hiệu chỉnh theo 25 câu rồi công bố lại như đánh giá độc lập. "
        "Cần holdout mới khi thay đổi hệ thống.",
        "- Đánh giá dùng model answer GPT-4.1 cùng checker Google, context của embedding/reranker cục bộ. "
        "Đây là kết quả hệ thống theo snapshot, không cô lập riêng năng lực model answer.",
        "- Số 0,0035 USD đóng băng do bàn giao cung cấp, "
        "chưa có trường chi phí trong frozen JSON để xác minh độc lập; không cộng vào tổng đã kiểm chứng.",
    ]
    source = audit["historical_source_audit"]
    if source["checked"]:
        lines += [
            f"- Đối chiếu ZIP trước refactor: {source['recorded_source_files']} tệp mã nguồn, "
            f"{len(source['mismatched_files'])} khác hash, {len(source['missing_files'])} thiếu. "
            "Số đo gốc thuộc mã trước refactor, không phải benchmark mới của cấu trúc canonical.",
            "- Manifest chưa nhúng đúng mọi prompt thực chạy theo source: còn thiếu "
            + ", ".join(f"`{name}`" for name in source["runtime_prompt_files_not_embedded_in_manifest"])
            + ". Giữ nguyên manifest cũ và ghi nhận giới hạn tái lập này; không sửa hồi tố.",
        ]
    lines += ["", "## Rà soát từng câu", ""]
    for row in audit["reviews"]:
        outcome = row["saved_outcome"]
        lines += [
            f"### {row['question_id']} — {LABELS[row['verdict']]}",
            "",
            f"- Mốc áp dụng: {row['as_of_date']}; status `{outcome['status']}`; "
            f"confidence {outcome['confidence']}; needs_expert `{str(outcome['needs_expert']).lower()}`.",
            f"- **Câu hỏi:** {row['query']}",
            f"- **Câu trả lời đã lưu:** {outcome['answer']}",
        ]
        if outcome.get("clarification_text"):
            lines.append(f"- **Câu hỏi bổ sung:** {outcome['clarification_text']}")
        lines += [f"- **Đối chiếu tham chiếu:** {row['reference_answer']}", f"- **Nhận xét:** {row['reason']}"]
        lines += [f"- Căn cứ đối chiếu: {item}" for item in row["evidence"]]
        lines += [""]
    lines += ["## Nguồn chính thức đối chiếu bổ sung", ""]
    lines += [f"- [{source['id']}]({source['url']}): {source['description']}" for source in audit["official_sources"]]
    lines += [
        "",
        "## Tái tạo phần audit không gọi model",
        "",
        "```powershell",
        ".venv/Scripts/python.exe -m tests.eval.audit_saved_run "
        "--review tests/eval/results/review_gpt41_test_20261023.json",
        "```",
        "",
        "Thêm `--source-snapshot <ai-before.zip>` để đối chiếu snapshot mã nguồn trước refactor. "
        "Kết luận định tính được đọc từ tệp review, không do script tự chấm lại.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--source-snapshot", type=Path)
    parser.add_argument(
        "--write-reports", action="store_true", help="Write new/identical derived reports; default checks only"
    )
    args = parser.parse_args()
    review_path = args.review.resolve()
    audit = build_audit(review_path, args.source_snapshot)
    if not args.write_reports:
        print(json.dumps(audit["recomputed"], ensure_ascii=False, indent=2))
        return
    outputs = {
        review_path.with_name(review_path.stem + "_audit.json"): json.dumps(audit, ensure_ascii=False, indent=2) + "\n",
        review_path.with_suffix(".md"): render(audit),
    }
    for path, content in outputs.items():
        if path.exists() and path.read_text(encoding="utf-8") != content:
            raise FileExistsError(
                f"Refusing to overwrite a different review report: {path.name}; choose a new review name"
            )
    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8", newline="\n")
    print(json.dumps(audit["recomputed"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
