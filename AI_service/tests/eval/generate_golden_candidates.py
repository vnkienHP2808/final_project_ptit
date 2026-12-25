"""Sample the legal corpus (stratified) and have an independent LLM draft ~80 candidate golden questions.

    uv run python -m tests.eval.generate_golden_candidates [--model anthropic/claude-sonnet-4.5] [--seed 7] [--dry-run]

Reads the `ai` database (DATABASE_URL), calls OpenRouter through the project's LLMGateway with a model that is
different from the answering model, and writes `golden_candidates.jsonl` and `GOLDEN_CANDIDATES_REVIEW.md`
next to this file. The output is a draft: every row must be reviewed by a person before it becomes
`golden_qa.jsonl` (the generator only sees one or two chunks and can be wrong about the wider law).
"""

# ruff: noqa: E501  (Vietnamese prompt text)
import argparse
import asyncio
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session_factory
from app.services.llm_gateway import LLMError, LLMGateway, ModelRoute

HERE = Path(__file__).parent
TODAY = date(2026, 10, 16)
OVERSAMPLE = 2.0  # draft more than needed: the model may declare a sample unusable
MIN_TOKENS, MAX_TOKENS = 80, 450

SINGLE_QUOTA = {"VAT": 7, "INVOICE": 5, "PIT": 4, "CIT": 4, "HKD": 5, "ACCOUNTING": 4, "TAX_ADMIN": 3}  # 32
AMBIGUOUS_QUOTA = {"VAT": 3, "PIT": 2, "HKD": 2, "CIT": 1}  # 8
MULTI_HOP_COUNT = 14
TEMPORAL_PAIRS = 7  # each pair gives two rows (before / after the change) = 14
EASY_TOPICS = ["nấu ăn", "thời tiết", "lập trình Python", "bóng đá", "du lịch", "sức khỏe và thể dục"]
HARD_TOPICS = [
    "tỷ lệ đóng bảo hiểm xã hội bắt buộc của người lao động và doanh nghiệp năm 2026",
    "thủ tục đăng ký bảo hộ nhãn hiệu độc quyền tại Cục Sở hữu trí tuệ",
    "mức bồi thường khi công ty sa thải người lao động trái pháp luật",
    "thủ tục giải thể công ty cổ phần theo Luật Doanh nghiệp",
    "mức xử phạt người điều khiển xe ô tô vi phạm nồng độ cồn",
    "thời hạn và thủ tục xin giấy phép an toàn thực phẩm cho cơ sở kinh doanh ăn uống",
]

SYSTEM = """Bạn là chuyên gia thuế và kế toán Việt Nam, đang soạn bộ câu hỏi kiểm thử cho một trợ lý hỏi đáp pháp luật thuế
dành cho doanh nghiệp nhỏ và hộ kinh doanh. Quy tắc bắt buộc cho MỌI câu hỏi bạn viết:
- Viết như người thật hỏi (kế toán, chủ cửa hàng, chủ doanh nghiệp nhỏ), bằng tiếng Việt đời thường, nêu một tình huống cụ thể.
- CẤM chép lại thuật ngữ và cấu trúc câu của văn bản luật. Đổi sang ngôn ngữ thường ngày
  (ví dụ luật ghi "cá nhân cư trú có thu nhập từ tiền lương, tiền công" thì hỏi "nhân viên ký hợp đồng 1 năm ở công ty tôi...").
- KHÔNG nhắc số hiệu văn bản, số Điều, số Khoản, tên cơ quan ban hành trong câu hỏi.
- Câu hỏi phải trả lời được hoàn toàn bằng đoạn luật được cung cấp, không cần kiến thức ngoài.
- reference_answer: 1 đến 3 câu, nêu đúng kết luận (mức thuế, điều kiện, thời hạn...) theo đoạn luật, không bịa thêm.
- Nếu đoạn luật được đưa vào không đủ để đặt một câu hỏi hợp lệ theo yêu cầu, đặt feasible=false."""


class Single(BaseModel):
    feasible: bool
    query: str = ""
    reference_answer: str = ""


class MultiHop(BaseModel):
    feasible: bool
    query: str = ""
    reference_answer: str = ""


class Temporal(BaseModel):
    feasible: bool
    query_old: str = ""
    answer_old: str = ""
    query_new: str = ""
    answer_new: str = ""


class Ambiguous(BaseModel):
    feasible: bool
    query: str = ""
    missing_info: str = ""
    reference_answer: str = ""


class OutOfScope(BaseModel):
    query: str


@dataclass
class Chunk:
    chunk_id: str
    document_id: str
    number: str
    doc_type: str
    title: str
    path: str
    content: str
    tax_types: list[str]
    effective_from: date | None
    effective_to: date | None


@dataclass
class Row:
    category: str
    query: str
    tax_types: list[str]
    as_of_date: str
    expected_doc: str | None
    expected_path: str | None
    secondary_docs: list[str] = field(default_factory=list)
    secondary_paths: list[str] = field(default_factory=list)
    must_refuse: bool = False
    needs_clarification: bool = False
    reference_answer: str = ""
    source_excerpt: str = ""
    source_chunk_ids: list[str] = field(default_factory=list)
    note: str = ""


CHUNK_SQL = """
SELECT c.id::text AS chunk_id, d.id::text AS document_id, d.document_number AS number, d.document_type AS doc_type,
       d.title, c.structure_path AS path, c.content, d.tax_types, c.effective_from, c.effective_to
FROM legal_chunks c JOIN legal_documents d ON d.id = c.document_id
"""
GOOD = (
    "c.level = 'khoan' AND c.status = 'active' AND d.status = 'active' AND c.embedding IS NOT NULL "
    f"AND c.token_count BETWEEN {MIN_TOKENS} AND {MAX_TOKENS} "
    "AND (c.effective_to IS NULL OR c.effective_to > :today) AND (d.effective_to IS NULL OR d.effective_to > :today) "
    "AND (c.effective_from IS NULL OR c.effective_from <= :today)"
)


def _chunk(row) -> Chunk:
    return Chunk(**row._mapping)


def _excerpt(chunk: Chunk, limit: int = 600) -> str:
    text_ = " ".join(chunk.content.split())
    return text_ if len(text_) <= limit else text_[:limit].rstrip() + "…"


async def sample_by_tax_type(session: AsyncSession, tax_type: str, n: int, seed: int, exclude: set[str]) -> list[Chunk]:
    """Deterministic pseudo-random sample; at most ~15% from công văn (they are numerous but loosely structured)."""
    sql = text(
        f"{CHUNK_SQL} WHERE {GOOD} AND :tt = ANY(d.tax_types) AND d.document_type <> 'cong_van' "
        "ORDER BY md5(c.id::text || :seed) LIMIT :n"
    )
    rows = (await session.execute(sql, {"today": TODAY, "tt": tax_type, "seed": str(seed), "n": n * 3})).all()
    chosen = [_chunk(r) for r in rows if r.chunk_id not in exclude][:n]
    extra = max(1, round(n * 0.15))
    cv = text(
        f"{CHUNK_SQL} WHERE {GOOD} AND :tt = ANY(d.tax_types) AND d.document_type = 'cong_van' "
        "ORDER BY md5(c.id::text || :seed) LIMIT :n"
    )
    rows = (await session.execute(cv, {"today": TODAY, "tt": tax_type, "seed": str(seed), "n": extra * 3})).all()
    cong_van = [_chunk(r) for r in rows if r.chunk_id not in exclude][:extra]
    return (chosen[: max(0, n - len(cong_van))] + cong_van)[:n] if cong_van else chosen


async def nearest_chunk(session: AsyncSession, source_chunk_id: str, document_id: str) -> Chunk | None:
    """Chunk of `document_id` closest in meaning to `source_chunk_id` (cosine), ignoring validity windows."""
    sql = text(
        f"{CHUNK_SQL} WHERE c.level = 'khoan' AND c.status = 'active' AND c.embedding IS NOT NULL "
        "AND c.token_count BETWEEN 60 AND 500 AND c.document_id = CAST(:doc AS uuid) "
        "ORDER BY c.embedding <=> (SELECT embedding FROM legal_chunks WHERE id = CAST(:src AS uuid)) LIMIT 1"
    )
    row = (await session.execute(sql, {"src": source_chunk_id, "doc": document_id})).first()
    return _chunk(row) if row else None


async def random_chunk_of(session: AsyncSession, document_id: str, seed: int, ended: bool) -> Chunk | None:
    validity = "" if ended else "AND (c.effective_to IS NULL OR c.effective_to > :today)"
    sql = text(
        f"{CHUNK_SQL} WHERE c.level = 'khoan' AND c.status = 'active' AND c.embedding IS NOT NULL "
        f"AND c.token_count BETWEEN {MIN_TOKENS} AND {MAX_TOKENS} AND c.document_id = CAST(:doc AS uuid) {validity} "
        "ORDER BY md5(c.id::text || :seed) LIMIT 1"
    )
    row = (await session.execute(sql, {"doc": document_id, "seed": str(seed), "today": TODAY})).first()
    return _chunk(row) if row else None


def _block(label: str, chunk: Chunk) -> str:
    window = f"{chunk.effective_from or '?'} đến {chunk.effective_to or 'nay'}"
    return (
        f"[{label}] {chunk.number} ({chunk.doc_type}), hiệu lực {window}\nVị trí: {chunk.path}\n"
        f"Nội dung:\n{chunk.content}\n"
    )


class Drafter:
    def __init__(self, model: str, fallback: str | None, concurrency: int = 4) -> None:
        self.gateway = LLMGateway()
        self.gateway.routes["golden_gen"] = ModelRoute(model, fallback, 120)
        self.sem = asyncio.Semaphore(concurrency)

    async def ask(self, user: str, schema):
        async with self.sem:
            for attempt in range(5):
                try:
                    return await self.gateway.structured_completion("golden_gen", SYSTEM, user, schema, temperature=0.7)
                except LLMError as error:
                    print(f"  lỗi lần {attempt + 1} ({schema.__name__}): {error}", flush=True)
        if schema is OutOfScope:
            raise LLMError("không sinh được câu ngoài phạm vi")
        return schema.model_construct(feasible=False)  # unusable sample: the caller skips it


def _tax_types_of(chunk: Chunk, preferred: str | None = None) -> list[str]:
    known = [t for t in chunk.tax_types if t in SINGLE_QUOTA or t in ("SCT", "FEE", "PENALTY")]
    ordered = ([preferred] if preferred else []) + [t for t in known if t != preferred]
    return ordered[:2] or chunk.tax_types[:2]


async def build_single(session, drafter: Drafter, seed: int, dry: bool) -> list[Row]:
    rows: list[Row] = []
    used: set[str] = set()
    for tax_type, quota in SINGLE_QUOTA.items():
        picks = await sample_by_tax_type(session, tax_type, int(quota * OVERSAMPLE) + 1, seed, used)
        used |= {c.chunk_id for c in picks}
        user = lambda c: (  # noqa: E731
            "Đoạn luật dưới đây chứa nguyên đáp án. Viết MỘT câu hỏi tình huống mà đáp án nằm trọn trong đoạn này.\n\n"
            + _block("ĐOẠN", c)
        )
        drafts = [None] * len(picks) if dry else await asyncio.gather(*(drafter.ask(user(c), Single) for c in picks))
        made = 0
        for chunk, draft in zip(picks, drafts, strict=True):
            if made >= quota:
                break
            if draft is not None and not (draft.feasible and draft.query):
                continue
            rows.append(
                Row(
                    "single_clause",
                    draft.query if draft else "(dry-run)",
                    _tax_types_of(chunk, tax_type),
                    TODAY.isoformat(),
                    chunk.number,
                    chunk.path,
                    reference_answer=draft.reference_answer if draft else "",
                    source_excerpt=_excerpt(chunk),
                    source_chunk_ids=[chunk.chunk_id],
                )
            )
            made += 1
    return rows


async def build_multi_hop(session, drafter: Drafter, seed: int, dry: bool) -> list[Row]:
    relations = (
        await session.execute(
            text(
                "SELECT r.document_id::text AS new_id, r.related_document_id::text AS old_id, r.relation_type "
                "FROM legal_document_relations r ORDER BY md5(r.id::text || :seed)"
            ),
            {"seed": str(seed)},
        )
    ).all()
    pairs: list[tuple[Chunk, Chunk, str]] = []
    for rel in relations:
        new_chunk = await random_chunk_of(session, rel.new_id, seed, ended=False)
        if not new_chunk:
            continue
        old_chunk = await nearest_chunk(session, new_chunk.chunk_id, rel.old_id)
        if old_chunk:
            pairs.append((new_chunk, old_chunk, rel.relation_type))
    pairs = pairs[: int(MULTI_HOP_COUNT * OVERSAMPLE)]
    verb = {"replaces": "thay thế", "amends": "sửa đổi, bổ sung"}

    def user(p) -> str:
        return (
            f"Văn bản B {verb.get(p[2], p[2])} văn bản A. Viết MỘT câu hỏi mà muốn trả lời đúng phải dùng cả đoạn B lẫn đoạn A "
            "(ví dụ quy định gốc ở A và điều chỉnh ở B, hoặc hai điều kiện nằm ở hai nơi). Nếu hai đoạn không liên quan nhau "
            "đủ để đặt câu hỏi như vậy thì feasible=false.\n\n" + _block("B", p[0]) + "\n" + _block("A", p[1])
        )

    drafts = [None] * len(pairs) if dry else await asyncio.gather(*(drafter.ask(user(p), MultiHop) for p in pairs))
    rows: list[Row] = []
    for (b, a, relation), draft in zip(pairs, drafts, strict=True):
        if len(rows) >= MULTI_HOP_COUNT:
            break
        if draft is not None and not (draft.feasible and draft.query):
            continue
        rows.append(
            Row(
                "multi_hop",
                draft.query if draft else "(dry-run)",
                _tax_types_of(b),
                TODAY.isoformat(),
                b.number,
                b.path,
                secondary_docs=[a.number],
                secondary_paths=[a.path],
                reference_answer=draft.reference_answer if draft else "",
                source_excerpt=f"[B {b.number}] {_excerpt(b, 350)}\n[A {a.number}] {_excerpt(a, 350)}",
                source_chunk_ids=[b.chunk_id, a.chunk_id],
                note=f"quan hệ: B {relation} A",
            )
        )
    return rows


async def build_temporal(session, drafter: Drafter, seed: int, dry: bool) -> list[Row]:
    relations = (
        await session.execute(
            text(
                "SELECT r.document_id::text AS new_id, r.related_document_id::text AS old_id, "
                "o.effective_from AS old_from, o.effective_to AS old_to, n.effective_from AS new_from "
                "FROM legal_document_relations r "
                "JOIN legal_documents o ON o.id = r.related_document_id JOIN legal_documents n ON n.id = r.document_id "
                "WHERE r.relation_type = 'replaces' AND o.effective_to IS NOT NULL AND o.effective_to <= :today "
                "AND n.effective_from IS NOT NULL ORDER BY md5(r.id::text || :seed)"
            ),
            {"seed": str(seed), "today": TODAY},
        )
    ).all()
    cases = []
    for rel in relations:
        old_chunk = await random_chunk_of(session, rel.old_id, seed, ended=True)
        if not old_chunk:
            continue
        new_chunk = await nearest_chunk(session, old_chunk.chunk_id, rel.new_id)
        if not new_chunk:
            continue
        before = rel.old_to - timedelta(days=120)
        if rel.old_from and before < rel.old_from:
            before = rel.old_from
        after = min(TODAY, rel.new_from + timedelta(days=60))
        cases.append((old_chunk, new_chunk, before, after))
    cases = cases[: int(TEMPORAL_PAIRS * OVERSAMPLE) + 1]

    def user(c) -> str:
        old, new, before, after = c
        return (
            "Văn bản cũ A đã bị văn bản mới B thay thế. Viết HAI câu hỏi gần như giống nhau về chủ đề nhưng gắn mốc thời gian: "
            f"query_old hỏi cho thời điểm năm {before.year} (áp dụng A), query_new hỏi cho thời điểm năm {after.year} "
            "(áp dụng B). Mỗi câu phải tự nêu năm hoặc kỳ tính thuế một cách tự nhiên. Hai đáp án phải KHÁC nhau theo đúng từng đoạn. "
            "Nếu hai đoạn quy định cùng một nội dung (không có khác biệt để hỏi) thì feasible=false.\n\n"
            + _block("A (cũ)", old)
            + "\n"
            + _block("B (mới)", new)
        )

    drafts = [None] * len(cases) if dry else await asyncio.gather(*(drafter.ask(user(c), Temporal) for c in cases))
    rows: list[Row] = []
    for (old, new, before, after), draft in zip(cases, drafts, strict=True):
        if len(rows) >= TEMPORAL_PAIRS * 2:
            break
        if draft is not None and not (draft.feasible and draft.query_old and draft.query_new):
            continue
        for era, chunk, as_of, query in (
            ("cũ", old, before, draft.query_old if draft else "(dry-run)"),
            ("mới", new, after, draft.query_new if draft else "(dry-run)"),
        ):
            rows.append(
                Row(
                    "temporal_validity",
                    query,
                    _tax_types_of(chunk),
                    as_of.isoformat(),
                    chunk.number,
                    chunk.path,
                    secondary_docs=[new.number if era == "cũ" else old.number],
                    reference_answer=(draft.answer_old if era == "cũ" else draft.answer_new) if draft else "",
                    source_excerpt=_excerpt(chunk),
                    source_chunk_ids=[chunk.chunk_id],
                    note=f"cặp thời gian: {old.number} (đến {old.effective_to}) → {new.number}; đây là bản {era}",
                )
            )
    return rows


async def build_ambiguous(session, drafter: Drafter, seed: int, dry: bool) -> list[Row]:
    rows: list[Row] = []
    used: set[str] = set()
    for tax_type, quota in AMBIGUOUS_QUOTA.items():
        picks = await sample_by_tax_type(session, tax_type, int(quota * OVERSAMPLE) + 1, seed + 1000, used)
        used |= {c.chunk_id for c in picks}

        def user(c: Chunk) -> str:
            return (
                "Đoạn luật dưới đây có điều kiện làm thay đổi kết quả (mức thuế, đối tượng, ngưỡng...). Viết MỘT câu hỏi thực tế "
                "cố tình BỎ QUA biến số quyết định đó nên không thể trả lời chắc chắn nếu không hỏi lại người dùng. "
                "missing_info liệt kê thông tin còn thiếu (ngắn gọn). reference_answer là câu hỏi làm rõ nên đặt lại.\n\n"
                + _block("ĐOẠN", c)
            )

        drafts = [None] * len(picks) if dry else await asyncio.gather(*(drafter.ask(user(c), Ambiguous) for c in picks))
        made = 0
        for chunk, draft in zip(picks, drafts, strict=True):
            if made >= quota:
                break
            if draft is not None and not (draft.feasible and draft.query):
                continue
            rows.append(
                Row(
                    "ambiguous",
                    draft.query if draft else "(dry-run)",
                    _tax_types_of(chunk, tax_type),
                    TODAY.isoformat(),
                    chunk.number,
                    chunk.path,
                    needs_clarification=True,
                    reference_answer=draft.reference_answer if draft else "",
                    source_excerpt=_excerpt(chunk),
                    source_chunk_ids=[chunk.chunk_id],
                    note=f"thiếu: {draft.missing_info}" if draft else "",
                )
            )
            made += 1
    return rows


async def build_out_of_scope(drafter: Drafter, dry: bool) -> list[Row]:
    async def one(kind: str, topic: str) -> Row:
        if dry:
            query = "(dry-run)"
        else:
            hard = kind == "out_of_scope_hard"
            prompt = f"Viết MỘT câu hỏi thực tế của chủ doanh nghiệp nhỏ về chủ đề: {topic}. " + (
                "Dùng đúng thuật ngữ pháp lý/doanh nghiệp Việt Nam nhưng đây là lĩnh vực NGOÀI thuế, hóa đơn, kế toán; "
                "đừng nhắc đến thuế."
                if hard
                else "Câu hỏi đời thường, hoàn toàn không liên quan đến thuế hay pháp luật."
            )
            query = (await drafter.ask(prompt, OutOfScope)).query
        return Row(
            kind,
            query,
            [],
            TODAY.isoformat(),
            None,
            None,
            must_refuse=True,
            reference_answer="Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.",
            note=f"chủ đề gợi ý: {topic}",
        )

    jobs = [one("out_of_scope_easy", t) for t in EASY_TOPICS] + [one("out_of_scope_hard", t) for t in HARD_TOPICS]
    return list(await asyncio.gather(*jobs))


def write_outputs(rows: list[Row], model: str) -> None:
    records = [{"id": f"gqa_{number:03d}", **row.__dict__} for number, row in enumerate(rows, 1)]
    (HERE / "golden_candidates.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8"
    )
    titles = {
        "single_clause": "Nhóm 1 — Tra cứu một điều khoản (sinh {n}, chọn 20)",
        "multi_hop": "Nhóm 2 — Nhiều văn bản / nhiều điều (sinh {n}, chọn 8)",
        "temporal_validity": "Nhóm 3 — Phụ thuộc ngày hiệu lực (sinh {n}, chọn 8)",
        "out_of_scope_easy": "Nhóm 4a — Ngoài phạm vi, dễ (chọn 4)",
        "out_of_scope_hard": "Nhóm 4b — Ngoài phạm vi, khó / hard negatives (chọn 4)",
        "ambiguous": "Nhóm 5 — Mơ hồ, cần hỏi lại (sinh {n}, chọn 6)",
    }
    lines = [
        "# Câu hỏi vàng ứng viên — cần duyệt tay",
        "",
        f"Sinh bởi `{model}` ngày {TODAY}. Đây là bản nháp: kiểm tra từng câu với đoạn nguồn, sửa hoặc loại, "
        "rồi chốt đúng 50 câu vào `golden_qa.jsonl`. Cột *Duyệt* để bạn đánh dấu (✔ giữ, ✎ sửa, ✘ bỏ).",
        "",
    ]
    for category, title in titles.items():
        group = [(f"gqa_{i:03d}", r) for i, r in enumerate(rows, 1) if r.category == category]
        lines += [f"## {title.format(n=len(group))}", ""]
        for row_id, r in group:
            lines += [
                f"### {row_id}  ·  Duyệt: ☐",
                f"- **Câu hỏi:** {r.query}",
                f"- **Loại thuế:** {', '.join(r.tax_types) or '—'}  ·  **Mốc ngày:** {r.as_of_date}",
                f"- **expected_doc:** {r.expected_doc or '—'}  ·  **expected_path:** {r.expected_path or '—'}",
            ]
            if r.secondary_docs:
                lines.append(f"- **secondary_docs:** {', '.join(r.secondary_docs)}")
            lines.append(f"- **must_refuse:** {r.must_refuse}  ·  **needs_clarification:** {r.needs_clarification}")
            lines.append(f"- **Đáp án tham chiếu:** {r.reference_answer}")
            if r.note:
                lines.append(f"- **Ghi chú:** {r.note}")
            if r.source_excerpt:
                lines += ["- **Trích nguồn:**", "", *[f"  > {line}" for line in r.source_excerpt.splitlines()]]
            lines.append("")
    (HERE / "GOLDEN_CANDIDATES_REVIEW.md").write_text("\n".join(lines), encoding="utf-8")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default="anthropic/claude-sonnet-4.5", help="generator model (not the answering model)")
    parser.add_argument("--fallback", default="openai/gpt-4o")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--dry-run", action="store_true", help="sample only, no LLM calls")
    args = parser.parse_args()

    drafter = Drafter(args.model, args.fallback)
    async with get_session_factory()() as session:
        rows: list[Row] = []
        rows += await build_single(session, drafter, args.seed, args.dry_run)
        rows += await build_multi_hop(session, drafter, args.seed, args.dry_run)
        rows += await build_temporal(session, drafter, args.seed, args.dry_run)
        rows += await build_out_of_scope(drafter, args.dry_run)
        rows += await build_ambiguous(session, drafter, args.seed, args.dry_run)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.category] = counts.get(row.category, 0) + 1
    print("Số câu ứng viên:", json.dumps(counts, ensure_ascii=False), "tổng", len(rows))
    write_outputs(rows, args.model)
    print("Đã ghi golden_candidates.jsonl và GOLDEN_CANDIDATES_REVIEW.md")


if __name__ == "__main__":
    asyncio.run(main())
