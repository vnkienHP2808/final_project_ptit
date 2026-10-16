# ruff: noqa: E501  (Vietnamese prompt text)
"""Pre-screen the golden-question candidates and flag the doubtful ones for the human reviewer.

    uv run python -m tests.eval.screen_candidates [--judge anthropic/claude-sonnet-4.5] [--no-llm]

Two layers: cheap rule checks (leaked citations, copied wording, weak source, validity window, near-duplicates)
and an LLM judge that is a different model from the generator and reads the FULL source chunk(s). Writes
`golden_candidates_screened.jsonl` (adds a `screen` object per row) and `GOLDEN_CANDIDATES_SCREENING.md`.
The flags are advice for the reviewer, never an automatic removal.
"""

import argparse
import asyncio
import json
import re
from datetime import date
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy import text

from app.db import get_session_factory
from app.services.llm_gateway import LLMError, LLMGateway, ModelRoute

HERE = Path(__file__).parent
CITATION = re.compile(r"\b(điều|khoản|điểm)\s+\d+|\b\d{1,3}/(?:\d{4}/)?[A-ZĐ]{2,}[\w-]*", re.IGNORECASE)
AMENDING = re.compile(r"^\s*(?:Điều\s+\d+\.\s*)?(sửa đổi|bổ sung|thay thế|bãi bỏ)", re.IGNORECASE)

JUDGE_SYSTEM = """Bạn là người kiểm duyệt bộ câu hỏi vàng cho trợ lý hỏi đáp pháp luật thuế Việt Nam (đối tượng: kế toán, chủ doanh nghiệp nhỏ, hộ kinh doanh).
Bạn nhận một câu hỏi ứng viên, đáp án tham chiếu và TOÀN VĂN đoạn luật nguồn. Chấm nghiêm khắc, ngắn gọn. Mã lỗi (issues) chọn trong:
- not_answerable: đoạn nguồn không đủ để trả lời câu hỏi (cần thêm kiến thức/đoạn khác).
- wrong_answer: đáp án tham chiếu sai hoặc thêm điều không có trong đoạn nguồn.
- trivia: câu hỏi về mốc hiệu lực, bố cục, phạm vi điều chỉnh của văn bản... không phải tình huống nghiệp vụ thật.
- vague: câu hỏi quá chung, nhiều đáp án đúng, hoặc không đủ dữ kiện (trừ nhóm ambiguous, nơi mơ hồ là chủ đích).
- copied_wording: câu hỏi chép gần nguyên văn từ ngữ của luật thay vì lời người dùng thật.
- unnatural: câu hỏi gượng, nhiều chi tiết thừa, khó xảy ra trong thực tế.
- wrong_scope: (nhóm out_of_scope) câu hỏi thực ra có khía cạnh thuế/hóa đơn/kế toán nên hệ thống có thể trả lời được; hoặc (nhóm khác) câu hỏi nằm ngoài kho.
- not_ambiguous: (nhóm ambiguous) câu hỏi thực ra trả lời được chắc chắn, hoặc thông tin còn thiếu không làm đổi đáp án.
- same_answer: (nhóm temporal) hai đáp án cũ/mới thực chất giống nhau nên câu hỏi không kiểm tra được hiệu lực theo thời gian.
- wrong_source: đoạn nguồn là văn bản sửa đổi/viện dẫn, trong khi quy định đầy đủ ở văn bản khác nên expected_doc dễ gây tranh cãi.
verdict: ok (giữ nguyên), suspect (nên sửa), bad (nên bỏ). note: 1–2 câu tiếng Việt nói rõ vấn đề và gợi ý sửa."""


class Judgement(BaseModel):
    verdict: str  # ok | suspect | bad
    issues: list[str] = []
    note: str = ""


def _grams(value: str, n: int = 4) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", value.lower())
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def rule_checks(row: dict, source_text: str, doc_info: dict, rows: list[dict]) -> list[str]:
    flags: list[str] = []
    query = row["query"]
    if CITATION.search(query):
        flags.append("rò rỉ trích dẫn: câu hỏi nhắc Điều/Khoản/số hiệu")
    q_grams = _grams(query)
    if q_grams and source_text and len(q_grams & _grams(source_text)) / len(q_grams) > 0.2:
        flags.append("chép từ vựng: >20% cụm 4 từ của câu hỏi trùng nguồn")
    if len(query) < 40:
        flags.append("câu hỏi quá ngắn")
    if len(query) > 450:
        flags.append("câu hỏi quá dài")
    if row["category"] in ("single_clause", "ambiguous", "multi_hop", "temporal_validity"):
        info = doc_info.get(row["expected_doc"], {})
        if info.get("document_type") == "cong_van":
            flags.append("nguồn là công văn (không phải quy phạm gốc)")
        if AMENDING.search(source_text[:200]):
            flags.append("đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc")
        if row["category"] == "temporal_validity":
            start, end = info.get("effective_from"), info.get("effective_to")
            as_of = date.fromisoformat(row["as_of_date"])
            if (start and as_of < start) or (end and as_of >= end):
                flags.append(f"mốc {as_of} nằm ngoài hiệu lực của {row['expected_doc']} ({start} → {end})")
    for other in rows:
        if other["id"] >= row["id"] or other["category"] != row["category"]:
            continue
        a, b = set(query.lower().split()), set(other["query"].lower().split())
        jaccard = len(a & b) / max(1, len(a | b))
        same_place = row["expected_doc"] and (row["expected_doc"], row["expected_path"]) == (
            other["expected_doc"],
            other["expected_path"],
        )
        if jaccard > 0.55 and row["category"] != "temporal_validity":
            flags.append(f"gần trùng câu {other['id']} (Jaccard {jaccard:.2f})")
        elif same_place and row["category"] != "temporal_validity":
            flags.append(f"cùng đích với {other['id']} ({row['expected_doc']} · {row['expected_path']})")
    return flags


async def load_sources(session, rows: list[dict]) -> tuple[dict[str, str], dict[str, dict]]:
    ids = sorted({cid for r in rows for cid in r["source_chunk_ids"]})
    contents = {}
    if ids:
        res = await session.execute(
            text("SELECT id::text AS id, content FROM legal_chunks WHERE id = ANY(CAST(:ids AS uuid[]))"), {"ids": ids}
        )
        contents = {r.id: r.content for r in res}
    numbers = sorted({r["expected_doc"] for r in rows if r["expected_doc"]})
    res = await session.execute(
        text(
            "SELECT document_number, document_type, effective_from, effective_to FROM legal_documents "
            "WHERE document_number = ANY(:n)"
        ),
        {"n": numbers},
    )
    return contents, {r.document_number: dict(r._mapping) for r in res}


def judge_prompt(row: dict, sources: list[str], pair_answer: str | None) -> str:
    parts = [
        f"Nhóm: {row['category']}  ·  mốc ngày áp dụng: {row['as_of_date']}",
        f"must_refuse={row['must_refuse']}  needs_clarification={row['needs_clarification']}",
        f"Câu hỏi: {row['query']}",
        f"Đáp án tham chiếu: {row['reference_answer']}",
    ]
    if row.get("note"):
        parts.append(f"Ghi chú của bộ sinh: {row['note']}")
    if pair_answer:
        parts.append(f"Đáp án của câu cặp (mốc thời gian còn lại): {pair_answer}")
    for number, content in zip([row["expected_doc"], *row["secondary_docs"]][: len(sources)], sources, strict=False):
        parts.append(f"--- ĐOẠN NGUỒN ({number}) ---\n{content}")
    if not sources:
        parts.append(
            "(Không có đoạn nguồn: nhóm ngoài phạm vi. Kho chỉ gồm văn bản thuế, hóa đơn, kế toán, quản lý thuế, phí, hộ kinh doanh.)"
        )
    return "\n".join(parts)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--judge", default="anthropic/claude-sonnet-4.5")
    parser.add_argument("--fallback", default="google/gemini-2.5-pro")
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument(
        "--manual", type=Path, help="JSON {id: {verdict, issues, note}} from a human or agent read-through"
    )
    args = parser.parse_args()

    rows = [
        json.loads(line) for line in (HERE / "golden_candidates.jsonl").read_text(encoding="utf-8").splitlines() if line
    ]
    async with get_session_factory()() as session:
        contents, doc_info = await load_sources(session, rows)

    gateway = LLMGateway()
    gateway.routes["golden_judge"] = ModelRoute(args.judge, args.fallback, 120)
    sem = asyncio.Semaphore(4)
    by_note = {}
    for r in rows:
        if r["category"] == "temporal_validity":
            by_note.setdefault(r["note"].split(";")[0], []).append(r)

    async def judge(row: dict) -> Judgement | None:
        sources = [contents[c] for c in row["source_chunk_ids"] if c in contents]
        pair = None
        if row["category"] == "temporal_validity":
            others = [o for o in by_note.get(row["note"].split(";")[0], []) if o["id"] != row["id"]]
            pair = others[0]["reference_answer"] if others else None
        async with sem:
            for _ in range(4):
                try:
                    return await gateway.structured_completion(
                        "golden_judge", JUDGE_SYSTEM, judge_prompt(row, sources, pair), Judgement, temperature=0.0
                    )
                except LLMError:
                    continue
        return None  # judge unavailable (for example no credits): rules only for this row

    if args.manual:
        manual = json.loads(args.manual.read_text(encoding="utf-8"))
        judgements = [Judgement(**manual[r["id"]]) if r["id"] in manual else None for r in rows]
    elif args.no_llm:
        judgements = [None] * len(rows)
    else:
        judgements = await asyncio.gather(*(judge(r) for r in rows))
    for row, judgement in zip(rows, judgements, strict=True):
        source = " ".join(contents.get(c, "") for c in row["source_chunk_ids"])
        flags = rule_checks(row, source, doc_info, rows)
        verdict = judgement.verdict if judgement else "unjudged"
        if (
            flags and verdict in ("ok", "unjudged") and not args.manual
        ):  # a manual verdict already weighed the rule flags
            verdict = "suspect"
        row["screen"] = {
            "verdict": verdict,
            "rule_flags": flags,
            "llm_issues": judgement.issues if judgement else [],
            "llm_note": judgement.note if judgement else "",
        }
    (HERE / "golden_candidates_screened.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
    )

    icon = {"ok": "✅", "suspect": "⚠️", "bad": "❌", "unjudged": "⚪"}
    count = {v: sum(r["screen"]["verdict"] == v for r in rows) for v in icon}
    lines = [
        "# Sơ lọc câu hỏi vàng ứng viên",
        "",
        f"Chấm bởi luật kiểm tra + {'đọc tay toàn văn đoạn nguồn (manual_screening.json)' if args.manual else f'`{args.judge}` (khác model sinh)'}. Chỉ là gợi ý: quyết định giữ/sửa/bỏ là của bạn.",
        f"Tổng {len(rows)} câu — ✅ {count['ok']} · ⚠️ {count['suspect']} · ❌ {count['bad']} · ⚪ chưa chấm bằng LLM (không có cờ luật) {count['unjudged']}.",
        "",
        "| Mã | Nhóm | | Vấn đề |",
        "|---|---|---|---|",
    ]
    for r in rows:
        s = r["screen"]
        problems = "; ".join([*s["llm_issues"], *s["rule_flags"]]) or "—"
        lines.append(f"| {r['id']} | {r['category']} | {icon[s['verdict']]} | {problems} |")
    lines += ["", "## Chi tiết các câu cần xem lại", ""]
    for r in rows:
        s = r["screen"]
        if s["verdict"] in ("ok", "unjudged"):
            continue
        lines += [
            f"### {icon[s['verdict']]} {r['id']} ({r['category']})",
            f"- **Câu hỏi:** {r['query']}",
            f"- **Đích:** {r['expected_doc']} · {r['expected_path']}  ·  mốc {r['as_of_date']}",
            f"- **Nhận xét:** {s['llm_note'] or '—'}",
        ]
        lines += [f"- **Cờ luật:** {flag}" for flag in s["rule_flags"]]
        lines.append("")
    (HERE / "GOLDEN_CANDIDATES_SCREENING.md").write_text("\n".join(lines), encoding="utf-8")
    print("Kết quả:", json.dumps(count, ensure_ascii=False))
    by_cat: dict[str, dict[str, int]] = {}
    for r in rows:
        by_cat.setdefault(r["category"], {}).setdefault(r["screen"]["verdict"], 0)
        by_cat[r["category"]][r["screen"]["verdict"]] += 1
    print(json.dumps(by_cat, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
