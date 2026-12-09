"""Draft PAIRS of questions for the missing-fact detector: one that leaves out a key fact, one that supplies it.

    uv run --no-sync python -m tests.eval.generate_ambiguous_pairs [--model anthropic/claude-sonnet-4.5] [--seed 41]

Why pairs: the detector must ask back on the first and answer the second. The second question is its negative control,
built from the same passage, so precision is measured on questions that look alike. Chunks are sampled where the law
has a threshold, an exception or a condition (that is where a missing fact changes the conclusion), and chunks
already used by the golden set or its candidates are skipped.

The output (`ambiguous_pairs_candidates.jsonl`, `AMBIGUOUS_PAIRS_REVIEW.md`) is a DRAFT written by a model that saw one
passage: a person must check each row (is the fact really missing, is the field right, does the twin really answer?)
before it is used as ground truth. Rows carry `provenance: llm_proposed`, `reviewed: false`.
"""

# ruff: noqa: E501  (Vietnamese prompt text)
import argparse
import asyncio
import json

from pydantic import BaseModel
from sqlalchemy import text

from app.db import get_session_factory
from tests.eval.generate_golden_candidates import (
    CHUNK_SQL,
    GOOD,
    HERE,
    TODAY,
    Chunk,
    Drafter,
    _block,
    _chunk,
    _excerpt,
    _tax_types_of,
)

QUOTA = {"VAT": 5, "PIT": 3, "HKD": 3, "CIT": 3, "INVOICE": 2, "TAX_ADMIN": 2}  # 18 pairs
OVERSAMPLE = 1.5
CONDITION = r"(trừ |trở xuống|không áp dụng|vượt|tối đa|tối thiểu|trường hợp|nếu )"
FIELDS = (
    "tax_method, revenue, business_type, industry, product, purpose, tax_period, application_date, "
    "transaction_type, document"
)


class Pair(BaseModel):
    feasible: bool
    missing_field: str = ""
    ambiguous_query: str = ""
    complete_query: str = ""
    fact_supplied: str = ""
    branches: list[str] = []
    answer_complete: str = ""


def prompt(chunk: Chunk) -> str:
    return (
        "Đoạn luật dưới đây có điều kiện, ngưỡng, ngoại lệ hoặc phân loại làm kết luận thay đổi. Viết MỘT CẶP câu hỏi cùng một tình huống:\n"
        "- ambiguous_query: câu hỏi thực tế BỎ QUA đúng MỘT dữ kiện then chốt (nên không thể trả lời chắc chắn nếu không hỏi lại).\n"
        "- complete_query: giống hệt nhưng đã nói rõ dữ kiện đó (chọn một nhánh), để đoạn luật trả lời dứt khoát. Chỉ khác ambiguous_query ở dữ kiện được bổ sung.\n"
        f"- missing_field: dữ kiện bị bỏ qua, chọn đúng một trong: {FIELDS}.\n"
        "- fact_supplied: dữ kiện đã bổ sung ở complete_query (ngắn).\n"
        "- branches: hai kết luận KHÁC NHAU về kết quả pháp lý cuối cùng tùy dữ kiện đó.\n"
        "- answer_complete: kết luận cho complete_query theo đoạn luật (1 đến 3 câu).\n"
        "Cả hai câu phải không có số hiệu văn bản, không nói trước kết luận, và dữ kiện bị bỏ qua không được lộ qua cách đặt câu.\n\n"
        + _block("ĐOẠN", chunk)
    )


async def used_chunk_ids() -> set[str]:
    ids: set[str] = set()
    for name in ("golden_qa.jsonl", "golden_candidates.jsonl"):
        for line in (HERE / name).read_text(encoding="utf-8").splitlines():
            if line.strip():
                ids.update(json.loads(line).get("source_chunk_ids") or [])
    return ids


async def sample(session, tax_type: str, n: int, seed: int, exclude: set[str]) -> list[Chunk]:
    sql = text(
        f"{CHUNK_SQL} WHERE {GOOD} AND :tt = ANY(d.tax_types) AND d.document_type <> 'cong_van' "
        "AND c.content ~* :pattern ORDER BY md5(c.id::text || :seed) LIMIT :n"
    )
    rows = (
        await session.execute(
            sql, {"today": TODAY, "tt": tax_type, "seed": str(seed), "n": n * 4, "pattern": CONDITION}
        )
    ).all()
    return [c for c in (_chunk(r) for r in rows) if c.chunk_id not in exclude][:n]


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="anthropic/claude-sonnet-4.5")
    parser.add_argument("--fallback", default="anthropic/claude-sonnet-4.5")
    parser.add_argument("--seed", type=int, default=41)
    args = parser.parse_args()
    drafter = Drafter(args.model, args.fallback)
    exclude = await used_chunk_ids()
    rows: list[dict] = []
    async with get_session_factory()() as session:
        for tax_type, quota in QUOTA.items():
            picks = await sample(session, tax_type, int(quota * OVERSAMPLE) + 1, args.seed, exclude)
            exclude |= {c.chunk_id for c in picks}
            drafts = await asyncio.gather(*(drafter.ask(prompt(c), Pair) for c in picks))
            made = 0
            for chunk, d in zip(picks, drafts, strict=True):
                if made >= quota or not (d.feasible and d.ambiguous_query and d.complete_query):
                    continue
                if len({b.strip().lower() for b in d.branches}) < 2:
                    continue
                made += 1
                rows.append(
                    {
                        "id": f"amb_{len(rows) + 1:02d}",
                        "tax_types": _tax_types_of(chunk, tax_type),
                        "as_of_date": TODAY.isoformat(),
                        "expected_doc": chunk.number,
                        "expected_path": chunk.path,
                        "source_chunk_ids": [chunk.chunk_id],
                        "source_excerpt": _excerpt(chunk),
                        "missing_field": d.missing_field.strip(),
                        "ambiguous_query": d.ambiguous_query.strip(),
                        "complete_query": d.complete_query.strip(),
                        "fact_supplied": d.fact_supplied.strip(),
                        "branches": d.branches,
                        "answer_complete": d.answer_complete.strip(),
                        "provenance": "llm_proposed",
                        "reviewed": False,
                    }
                )
            print(f"{tax_type}: {made}/{quota}", flush=True)
    out = HERE / "ambiguous_pairs_candidates.jsonl"
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    lines = [
        "# Cặp câu hỏi thiếu / đủ dữ kiện (bản nháp, chưa duyệt)",
        "",
        f"Sinh bởi `{args.model}` ngày {TODAY}. Với mỗi cặp: kiểm tra (1) câu 'thiếu' có THỰC SỰ thiếu dữ kiện làm đổi kết luận, "
        "(2) trường `missing_field` đúng, (3) câu 'đủ' trả lời được dứt khoát từ đoạn nguồn. Sửa hoặc xóa dòng sai trong "
        "`ambiguous_pairs_candidates.jsonl`, rồi đặt `reviewed: true`.",
        "",
    ]
    for r in rows:
        lines += [
            f"## {r['id']} — {r['expected_doc']} {r['expected_path']} (trường: `{r['missing_field']}`)",
            f"- **Thiếu:** {r['ambiguous_query']}",
            f"- **Đủ:** {r['complete_query']}  _(dữ kiện bổ sung: {r['fact_supplied']})_",
            f"- **Nhánh:** {' | '.join(r['branches'])}",
            f"- **Đáp án (câu đủ):** {r['answer_complete']}",
            f"- **Nguồn:** {r['source_excerpt']}",
            "",
        ]
    (HERE / "AMBIGUOUS_PAIRS_REVIEW.md").write_text("\n".join(lines), encoding="utf-8")
    print(
        f"{len(rows)} cặp -> {out.name}, AMBIGUOUS_PAIRS_REVIEW.md | cost {drafter.gateway_cost():.4f}"
        if hasattr(drafter, "gateway_cost")
        else f"{len(rows)} cặp"
    )


if __name__ == "__main__":
    asyncio.run(main())
