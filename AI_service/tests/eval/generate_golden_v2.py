# ruff: noqa: E501  (Vietnamese prompt text)
"""Draft the second golden set from law passages no earlier set has used (RAGAS of the agent, 18/12/2026).

    python -m tests.eval.generate_golden_v2 --dry-run          # sample and estimate the cost, no model call
    python -m tests.eval.generate_golden_v2 --budget 0.5       # paid; stops starting calls once 0.5 USD is spent
    python -m tests.eval.generate_golden_v2 --budget 0.1 --more temporal_picks=4,multi_hop=4   # adds to the drafts

Differences from generate_golden_candidates.py (kept as it is, the first set came from it):
- every article cited by the first golden set, the holdout or the teacher questions is left out, not only the passage;
- the model also reads the amendments in force of a passage, so an amended figure does not become a wrong answer;
- calls are made in small batches until a quota is met, and each draft is stored, so a rerun pays for nothing twice;
- free checks mark the drafts a reviewer should look at first.

Writes golden_candidates_v2.jsonl and GOLDEN_CANDIDATES_V2_REVIEW.md (both git-ignored). They are drafts: a person
approves the rows that become golden_v2.jsonl.
"""

import argparse
import asyncio
import hashlib
import json
import math
import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy import text

from app.config import get_settings
from app.db import get_session_factory
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.services.llm_gateway import LLMError, LLMGateway, ModelRoute
from app.shared.errors import IncompleteLegalContext
from app.tracing import TraceContext
from tests.eval.generate_golden_candidates import (
    AMBIGUOUS_QUOTA,
    CHUNK_SQL,
    MAX_TOKENS,
    MIN_TOKENS,
    MULTI_HOP_COUNT,
    SINGLE_QUOTA,
    SYSTEM,
    TEMPORAL_PAIRS,
    Ambiguous,
    Chunk,
    MultiHop,
    OutOfScope,
    Row,
    Single,
    Temporal,
    _block,
    _chunk,
    _excerpt,
    _tax_types_of,
)

HERE = Path(__file__).parent
OUT = HERE  # tests write elsewhere
TODAY = date(2026, 12, 18)
SEED = 1218
MODEL = "google/gemini-3.6-flash"  # neither the answering model (gpt-6-luna) nor the judge (claude-haiku-5.5)
PRICE = (0.75, 3.75)  # USD per million tokens in / out, OpenRouter 17/12/2026
OUTPUT_TOKENS = (300, 1500)  # assumed for one draft, without and with the model's reasoning; not measured
AMENDMENT_TOKENS = 2000  # a passage with longer amendments is skipped (all of 125/2020/NĐ-CP): too long to review
FORMAL = "phạm vi điều chỉnh|đối tượng áp dụng|hiệu lực thi hành|tổ chức thực hiện"  # nobody asks about these articles
SAME_TEXT = 0.15  # cosine distance under which two passages say the same thing (a law and its consolidated text)
# Read by hand on 18/12 after the first run: still "in force" in the corpus, but they amend laws, decrees and circulars
# that were themselves replaced (the 10 million prize threshold of 92/2015 is 20 million in the law of 2026).
STALE = ["21/2012/QH13", "71/2014/QH13", "106/2016/QH13", "91/2014/NĐ-CP", "12/2015/NĐ-CP", "100/2016/NĐ-CP",
         "146/2017/NĐ-CP", "119/2014/TT-BTC", "151/2014/TT-BTC", "26/2015/TT-BTC", "92/2015/TT-BTC", "130/2016/TT-BTC"]
# Company, small-business and e-transaction law: the assistant may rightly refuse questions about them
NOT_TAX = ["67/VBHN-VPQH", "168/2025/NĐ-CP", "296/2026/NĐ-CP", "04/2017/QH14", "80/2021/NĐ-CP", "42/VBHN-VPQH",
           "165/2018/NĐ-CP"]
# The nearest passage of the replacing document mostly says the same thing (1 usable pair in 24 calls), so these pairs were
# found by reading: (old document, path, new document, paths, day of change, what changed)
PICKS = [
    ("38/2019/QH14", "Điều 110 > Khoản 3–5", "108/2025/QH15", ["Điều 22 > Khoản 3 > Điểm c–d"], date(2026, 7, 1),
     "thời hạn một cuộc kiểm tra thuế tại trụ sở doanh nghiệp"),
    ("38/2019/QH14", "Điều 150", "108/2025/QH15", ["Điều 51"], date(2026, 7, 1),
     "đại lý thuế được làm dịch vụ kế toán cho những đối tượng nào, hỏi từ phía một hộ kinh doanh"),
    ("125/2020/NĐ-CP", "Điều 24 > Khoản 3–6", "310/2025/NĐ-CP",
     ["Điều 1 > Khoản 14 > Điểm b (phần 1/2)", "Điều 1 > Khoản 14 > Điểm b (phần 2/2)"], date(2026, 1, 16),
     "mức phạt khi bán hàng mà không lập hóa đơn, nêu rõ số hóa đơn không lập"),
    ("125/2020/NĐ-CP", "Điều 24 > Khoản 3–6", "310/2025/NĐ-CP",
     ["Điều 1 > Khoản 14 > Điểm a (phần 1/2)", "Điều 1 > Khoản 14 > Điểm a (phần 2/2)"], date(2026, 1, 16),
     "mức phạt khi lập hóa đơn bán hàng không đúng thời điểm và làm chậm nghĩa vụ thuế, nêu rõ số hóa đơn"),
]
ROUNDS = 3  # passages tried per pair of related documents: many have no counterpart
SIMILAR = 0.80  # bge-m3 cosine with an earlier question from which a draft is marked
OLD_SETS = ("golden_qa.jsonl", "golden_candidates.jsonl", "golden_qa_proposed.jsonl",
            "holdout_v2_candidates_20261024.jsonl", "holdout_v2_candidates_curated_20261024.jsonl")
TEACHER_SETS = ("teacher_qa.dev.v1.json", "frozen/teacher_qa/heldout.v1.json", "frozen/teacher_qa/heldout.v2.json",
                "frozen/teacher_qa/heldout.v3.json")
# None of these was asked in an earlier set
EASY_TOPICS = ["sửa xe máy bị chết máy", "chăm cây cảnh trong văn phòng", "học tiếng Anh giao tiếp", "chọn quà sinh nhật",
               "nuôi mèo", "chụp ảnh bằng điện thoại"]
HARD_TOPICS = [
    "thủ tục xin phép treo biển quảng cáo ngoài trời",
    "yêu cầu phòng cháy chữa cháy đối với kho hàng",
    "điều kiện vay vốn ngân hàng có tài sản thế chấp",
    "đăng ký mã số mã vạch cho sản phẩm",
    "trách nhiệm bảo hành và đổi trả theo luật bảo vệ người tiêu dùng",
    "thủ tục cấp giấy phép lao động cho người nước ngoài",
]


def article(path: str) -> str:
    """The article (or annex) a passage belongs to: "Điều 9 > Khoản 1–3" → "Điều 9"."""
    return re.split(r"\s*(?:>|\()", path or "", maxsplit=1)[0].strip()


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def used_sources() -> tuple[set[str], set[tuple[str, str]], list[tuple[str, str]]]:
    """(passage ids of the earlier sets, articles of the teacher questions, every earlier question with its id).
    A missing file stops the run: a set left out would silently put its passages back."""
    ids: set[str] = set()
    articles: set[tuple[str, str]] = set()
    asked: list[tuple[str, str]] = []
    for name in OLD_SETS:
        for row in _rows(HERE / name):
            ids |= set(row.get("source_chunk_ids") or [])
            asked.append((row["id"], row["query"]))
    for name in TEACHER_SETS:
        for question in json.loads((HERE / name).read_text(encoding="utf-8"))["questions"]:
            articles |= {(s["doc"], article(s["path"])) for s in question.get("sources", [])}
            asked += [(question["id"], turn) for turn in question["turns"]]
    for question in json.loads((HERE / "supermarket_qa.v1.json").read_text(encoding="utf-8"))["questions"]:
        asked.append((question["id"], question["query"]))
    return ids, articles, asked


class Sampler:
    """Passages of the corpus in an order fixed by the seed; a passage handed out, or cited before, never comes back."""

    def __init__(self, session, repository, seed: int, blocked: set[str]) -> None:
        self.session, self.repository, self.seed, self.blocked = session, repository, str(seed), set(blocked)

    async def query(self, where: str, order: str = "md5(c.id::text || :seed)", limit: int = 1, **params) -> list[Chunk]:
        sql = text(f"{CHUNK_SQL} WHERE c.level = 'khoan' AND c.status = 'active' AND d.status = 'active' "
                   f"AND c.embedding IS NOT NULL AND c.token_count BETWEEN {MIN_TOKENS} AND {MAX_TOKENS} "
                   f"AND NOT (c.id::text = ANY(:blocked)) AND NOT (d.document_number = ANY(:skipped)) AND left(c.content, 250) !~* '{FORMAL}' AND {where} ORDER BY {order} LIMIT :n")
        bound = {"blocked": list(self.blocked), "skipped": STALE + NOT_TAX, "n": limit, **params}
        if ":seed" in order:
            bound["seed"] = self.seed
        return [_chunk(r) for r in (await self.session.execute(sql, bound)).all()]

    IN_FORCE = ("(c.effective_to IS NULL OR c.effective_to > :today) AND (d.effective_to IS NULL OR d.effective_to > "
                ":today) AND (c.effective_from IS NULL OR c.effective_from <= :today)")

    def take(self, *chunks: Chunk) -> None:
        self.blocked |= {c.chunk_id for c in chunks}

    async def by_tax(self, tax_type: str, n: int) -> list[Chunk]:
        """About one in seven from công văn, as in the first set."""
        letters = max(1, round(n * 0.15))
        tagged = f"{self.IN_FORCE} AND :tt = ANY(d.tax_types) AND d.document_type "
        law = await self.query(tagged + "<> 'cong_van'", limit=n - letters, today=TODAY, tt=tax_type)
        mixed = law + await self.query(tagged + "= 'cong_van'", limit=letters, today=TODAY, tt=tax_type)
        return sorted(mixed, key=lambda c: hashlib.md5((c.chunk_id + self.seed).encode()).hexdigest())

    async def of_document(self, document_id: str, in_force: bool) -> Chunk | None:
        where = "c.document_id = CAST(:doc AS uuid)" + (f" AND {self.IN_FORCE}" if in_force else "")
        found = await self.query(where, doc=document_id, **({"today": TODAY} if in_force else {}))
        return found[0] if found else None

    async def passage(self, number: str, paths: list[str]) -> Chunk:
        """One chosen passage; the parts of a long clause are joined, with all their ids."""
        rows = (await self.session.execute(text(
            f"{CHUNK_SQL} WHERE c.level = 'khoan' AND c.status = 'active' AND d.document_number = :number "
            "AND c.structure_path = ANY(:paths) ORDER BY c.structure_path"), {"number": number, "paths": paths})).all()
        if len(rows) != len(paths):
            raise SystemExit(f"{number} {paths}: tìm thấy {len(rows)} đoạn")
        parts = [_chunk(row) for row in rows]
        return replace(parts[0], chunk_id=",".join(p.chunk_id for p in parts), path=" + ".join(p.path for p in parts),
                       content="\n".join(p.content for p in parts))

    DISTANCE = "c.embedding <=> (SELECT embedding FROM legal_chunks WHERE id = CAST(:src AS uuid))"

    async def nearest(self, chunk: Chunk, document_id: str, in_force: bool = False) -> Chunk | None:
        where = "c.document_id = CAST(:doc AS uuid)" + (f" AND {self.IN_FORCE}" if in_force else "")
        found = await self.query(where, order=self.DISTANCE, doc=document_id, src=chunk.chunk_id,
                                 **({"today": TODAY} if in_force else {}))
        return found[0] if found else None

    async def counterpart(self, chunk: Chunk) -> Chunk | None:
        """The closest passage in force of another document on the same tax that is not a copy of this one."""
        found = await self.query(
            f"{self.IN_FORCE} AND c.document_id <> CAST(:doc AS uuid) AND d.tax_types && CAST(:tts AS varchar[]) "
            f"AND d.document_type <> 'cong_van' AND ({self.DISTANCE}) > {SAME_TEXT}", order=self.DISTANCE,
            today=TODAY, doc=chunk.document_id, src=chunk.chunk_id, tts=list(chunk.tax_types))
        return found[0] if found else None

    async def amendments(self, chunk: Chunk, on_date: date, besides: str = "") -> list | None:
        """What amends the passage on that day, from documents other than its own and `besides`. None when the passage is
        not in force that day, its document is already replaced (the app refuses it too), or its amendments are too long
        to read and review."""
        seeds = await self.repository.passages_by_id([chunk.chunk_id], on_date)
        if not seeds:
            return None
        try:
            companions = await self.repository.legal_companions(seeds, on_date)
        except IncompleteLegalContext:
            return None
        found = [p for p in companions if p.document_number not in (chunk.number, besides)]
        return None if sum(p.token_count for p in found) > AMENDMENT_TOKENS else found


@dataclass
class Case:
    """One call: what the model reads and how its draft becomes rows."""
    prompt: str
    schema: type[BaseModel]
    rows: Callable[[BaseModel], list[Row]]


def amended(passages: Iterable, which: str = "ĐOẠN") -> str:
    listed = "\n".join(f"[SỬA ĐỔI] {p.document_number}, {p.structure_path}\n{p.content}" for p in passages)
    return (f"\n\nVăn bản sửa đổi, bổ sung đang có hiệu lực cho {which}. Chỗ nào khác nhau thì đáp án theo văn bản sửa đổi; "
            "không chắc đoạn nào đúng thì feasible=false.\n" + listed) if listed else ""


def single_case(chunk: Chunk, tax_type: str, changes: list) -> Case:
    def rows(draft: Single) -> list[Row]:
        return [Row("single_clause", draft.query, _tax_types_of(chunk, tax_type), TODAY.isoformat(), chunk.number, chunk.path,
                    secondary_docs=[p.document_number for p in changes], secondary_paths=[p.structure_path for p in changes],
                    reference_answer=draft.reference_answer, source_excerpt=sources(chunk, changes),
                    source_chunk_ids=[chunk.chunk_id])]
    return Case("Đoạn luật dưới đây chứa nguyên đáp án. Viết MỘT câu hỏi tình huống mà đáp án nằm trọn trong đoạn này.\n\n"
                + _block("ĐOẠN", chunk) + amended(changes), Single, rows)


def ambiguous_case(chunk: Chunk, tax_type: str, changes: list) -> Case:
    def rows(draft: Ambiguous) -> list[Row]:
        return [Row("ambiguous", draft.query, _tax_types_of(chunk, tax_type), TODAY.isoformat(), chunk.number, chunk.path,
                    secondary_docs=[p.document_number for p in changes], secondary_paths=[p.structure_path for p in changes],
                    needs_clarification=True, reference_answer=draft.reference_answer,
                    source_excerpt=sources(chunk, changes), source_chunk_ids=[chunk.chunk_id],
                    note=f"thiếu: {draft.missing_info}")]
    return Case(
        "Đoạn luật dưới đây có điều kiện làm thay đổi kết quả (mức thuế, đối tượng, ngưỡng...). Viết MỘT câu hỏi thực tế "
        "cố tình BỎ QUA biến số quyết định đó nên không thể trả lời chắc chắn nếu không hỏi lại người dùng. "
        "missing_info liệt kê thông tin còn thiếu (ngắn gọn). reference_answer là câu hỏi làm rõ nên đặt lại. "
        "Đoạn luật không có điều kiện như vậy thì feasible=false.\n\n" + _block("ĐOẠN", chunk) + amended(changes),
        Ambiguous, rows)


def multi_hop_case(b: Chunk, a: Chunk, b_changes: list, a_changes: list, amends: bool) -> Case:
    linked = "Văn bản B sửa đổi, bổ sung văn bản A" if amends else "Hai đoạn nằm ở hai văn bản khác nhau, đều đang có hiệu lực"

    def rows(draft: MultiHop) -> list[Row]:
        return [Row("multi_hop", draft.query, _tax_types_of(b), TODAY.isoformat(), b.number, b.path,
                    secondary_docs=[a.number], secondary_paths=[a.path], reference_answer=draft.reference_answer,
                    source_excerpt=f"[B {b.number}] {sources(b, b_changes)}\n[A {a.number}] {sources(a, a_changes)}",
                    source_chunk_ids=[b.chunk_id, a.chunk_id], note=linked)]
    return Case(
        f"{linked}. Viết MỘT câu hỏi mà muốn trả lời đúng phải dùng cả đoạn B lẫn đoạn A (ví dụ quy định gốc ở một đoạn và "
        f"điều chỉnh ở đoạn kia, hoặc hai điều kiện nằm ở hai nơi). Câu hỏi đặt vào ngày {TODAY:%d/%m/%Y}. Chỉ cần một đoạn "
        "là đủ trả lời, hoặc hai đoạn không liên quan nhau, thì feasible=false.\n\n" + _block("B", b) + amended(b_changes, "B")
        + "\n\n" + _block("A", a) + amended(a_changes, "A"), MultiHop, rows)


def temporal_case(old: Chunk, new: Chunk, before: date, after: date, old_changes: list, new_changes: list,
                  focus: str = "") -> Case:
    def rows(draft: Temporal) -> list[Row]:
        made = []
        for era, chunk, other, as_of, query, answer, changes in (
                ("cũ", old, new, before, draft.query_old, draft.answer_old, old_changes),
                ("mới", new, old, after, draft.query_new, draft.answer_new, new_changes)):
            made.append(Row("temporal_validity", query, _tax_types_of(chunk), as_of.isoformat(), chunk.number, chunk.path,
                            secondary_docs=[other.number], reference_answer=answer, source_excerpt=sources(chunk, changes),
                            source_chunk_ids=chunk.chunk_id.split(","),
                            note=f"cặp thời gian: {old.number} (đến {old.effective_to or 'khi bị sửa'}) → {new.number}; đây là bản {era}"))
        return made if draft.query_old.strip() and draft.query_new.strip() else []
    return Case(
        "Văn bản cũ A đã bị văn bản mới B thay thế hoặc sửa đổi. Viết HAI câu hỏi gần như giống nhau về chủ đề nhưng gắn mốc thời gian: "
        f"query_old hỏi cho ngày {before:%d/%m/%Y} (áp dụng A), query_new hỏi cho ngày {after:%d/%m/%Y} (áp dụng B). Mỗi câu "
        "phải tự nêu thời điểm hoặc kỳ tính thuế một cách tự nhiên. Hai đáp án phải KHÁC nhau theo đúng từng đoạn. Nếu hai đoạn "
        "quy định cùng một nội dung (không có khác biệt để hỏi) thì feasible=false.\n\n"
        + (f"Hỏi đúng chỗ khác nhau này: {focus}. Hai câu cùng dữ kiện, chỉ khác thời điểm.\n\n" if focus else "")
        + _block("A (cũ)", old) + amended(old_changes, "A") + "\n\n" + _block("B (mới)", new) + amended(new_changes, "B"),
        Temporal, rows)


def out_of_scope_case(kind: str, topic: str) -> Case:
    hard = kind == "out_of_scope_hard"

    def rows(draft: OutOfScope) -> list[Row]:
        return [Row(kind, draft.query, [], TODAY.isoformat(), None, None, must_refuse=True, note=f"chủ đề gợi ý: {topic}",
                    reference_answer="Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.")]
    return Case(f"Viết MỘT câu hỏi thực tế của chủ doanh nghiệp nhỏ về chủ đề: {topic}. " + (
        "Dùng đúng thuật ngữ pháp lý/doanh nghiệp Việt Nam nhưng đây là lĩnh vực NGOÀI thuế, hóa đơn, kế toán; đừng nhắc đến thuế."
        if hard else "Câu hỏi đời thường, hoàn toàn không liên quan đến thuế hay pháp luật."), OutOfScope, rows)


def sources(chunk: Chunk, changes: list) -> str:
    """The whole text the answer was drafted from, so the reviewer needs no other window."""
    return "\n".join([_excerpt(chunk, 3000), *(f"[SỬA ĐỔI {p.document_number}, {p.structure_path}] "
                                               + " ".join(p.content.split())[:3000] for p in changes)])


@dataclass
class Group:
    quota: int  # drafts kept (a temporal draft gives two rows)
    cases: list[Case] = field(default_factory=list)


async def picked_group(sampler: Sampler) -> Group:
    """The pairs of PICKS. Their amendments are not listed: for these articles none changes the point asked."""
    group = Group(len(PICKS))
    for old_number, old_path, new_number, new_paths, change, focus in PICKS:
        old, new = await sampler.passage(old_number, [old_path]), await sampler.passage(new_number, new_paths)
        group.cases.append(temporal_case(old, new, change - timedelta(days=60), change + timedelta(days=60), [], [], focus))
    return group


async def build_groups(sampler: Sampler) -> dict[str, Group]:
    """Every case that may be asked, more than the quotas because the model may refuse a passage. Temporal and two-document
    cases choose first: they depend on the few pairs of related documents."""
    session, groups = sampler.session, {}
    related = (await session.execute(text(
        "SELECT r.document_id::text AS new_id, r.related_document_id::text AS old_id, r.relation_type, "
        "o.effective_from AS old_from, o.effective_to AS old_to, n.effective_from AS new_from "
        "FROM legal_document_relations r JOIN legal_documents o ON o.id = r.related_document_id "
        "JOIN legal_documents n ON n.id = r.document_id ORDER BY md5(r.id::text || :seed)"), {"seed": sampler.seed})).all()

    temporal = groups["temporal_validity"] = Group(TEMPORAL_PAIRS)
    # the new document must start where the old one ends: 119/2018 replaced part of 04/2014 four years before its end
    ended = [r for r in related if r.relation_type == "replaces" and r.old_to and r.old_to <= TODAY and r.new_from
             and r.new_from >= r.old_to]
    for _ in range(ROUNDS):
        for rel in ended:
            old = await sampler.of_document(rel.old_id, in_force=False)
            new = await sampler.nearest(old, rel.new_id) if old else None
            if old is None or new is None:
                continue
            sampler.take(old, new)
            before = max(rel.old_to - timedelta(days=120), rel.old_from or date.min)
            after = min(TODAY, rel.new_from + timedelta(days=60))
            changes = await sampler.amendments(old, before), await sampler.amendments(new, after)
            if None not in changes:
                temporal.cases.append(temporal_case(old, new, before, after, *changes))

    hops = groups["multi_hop"] = Group(MULTI_HOP_COUNT)
    for _ in range(ROUNDS):
        for rel in (r for r in related if r.relation_type == "amends"):
            new = await sampler.of_document(rel.new_id, in_force=True)
            old = await sampler.nearest(new, rel.old_id, in_force=True) if new else None
            if new is None or old is None:
                continue
            sampler.take(new, old)
            changes = await sampler.amendments(new, TODAY), await sampler.amendments(old, TODAY, besides=new.number)
            if None not in changes:
                hops.cases.append(multi_hop_case(new, old, *changes, amends=True))

    for name, quotas, make in (("ambiguous", AMBIGUOUS_QUOTA, ambiguous_case), ("single_clause", SINGLE_QUOTA, single_case)):
        # the tax with the fewest passages chooses first, so a passage filed under two taxes is not lost to the larger
        for tax_type, quota in sorted(quotas.items(), key=lambda q: q[0] not in ("HKD", "CIT")):
            group = groups[f"{name}:{tax_type}"] = Group(quota)
            # few spares for the ambiguous questions: household business has about a dozen unused passages in all
            for chunk in await sampler.by_tax(tax_type, quota + 2 if name == "ambiguous" else quota * 2 + 1):
                sampler.take(chunk)
                changes = await sampler.amendments(chunk, TODAY)
                if changes is not None:
                    group.cases.append(make(chunk, tax_type, changes))
    pairs = []  # last, so that they do not use up the few passages of the small taxes
    for tax_type in SINGLE_QUOTA:
        for chunk in await sampler.by_tax(tax_type, 4):
            other = await sampler.counterpart(chunk)
            if other is None or {chunk.chunk_id, other.chunk_id} & sampler.blocked:
                continue
            sampler.take(chunk, other)
            changes = await sampler.amendments(chunk, TODAY), await sampler.amendments(other, TODAY)
            if None not in changes:
                pairs.append(multi_hop_case(chunk, other, *changes, amends=False))
    # taxes and the two kinds of pairs mixed, in an order the seed fixes
    hops.cases = sorted(hops.cases + pairs, key=lambda c: hashlib.md5((sampler.seed + c.prompt).encode()).hexdigest())
    for kind, topics in (("out_of_scope_easy", EASY_TOPICS), ("out_of_scope_hard", HARD_TOPICS)):
        groups[kind] = Group(len(topics), [out_of_scope_case(kind, t) for t in topics])
    return groups


class Drafter:
    """Asks the model once per prompt ever: a draft already on disk is reused. No call starts past the budget."""

    def __init__(self, gateway, model: str, store: Path, budget: float, concurrency: int = 4) -> None:
        self.gateway, self.model, self.store, self.budget = gateway, model, store, budget
        self.sem, self.spent, self.calls, self.failed = asyncio.Semaphore(concurrency), 0.0, 0, 0
        self.saved = {r["key"]: r for r in _rows(store)} if store.exists() else {}

    def key(self, case: Case) -> str:
        return hashlib.sha256("\n".join((self.model, case.schema.__name__, SYSTEM, case.prompt)).encode()).hexdigest()

    async def ask(self, case: Case) -> BaseModel | None:
        key = self.key(case)
        if key in self.saved:
            return case.schema.model_validate(self.saved[key]["draft"])
        async with self.sem:
            if self.spent >= self.budget:
                return None
            trace = TraceContext(flow="golden_v2")
            draft = None
            try:
                draft = await self.gateway.structured_completion("golden_gen", SYSTEM, case.prompt, case.schema,
                                                                 trace=trace, temperature=0.7)
            except LLMError as error:
                self.failed += 1
                print(f"  lỗi ({case.schema.__name__}): {error}", flush=True)
            cost = sum(e.estimated_cost for e in trace.events)
            self.calls += 1
            self.spent += cost
            if draft is not None:
                self.saved[key] = {"key": key, "cost": cost, "draft": draft.model_dump()}
                with self.store.open("a", encoding="utf-8") as out:
                    out.write(json.dumps(self.saved[key], ensure_ascii=False) + "\n")
            return draft


async def fill(group: Group, ask) -> list[Row]:
    """Ask as many cases at a time as rows are still missing, until the quota is met or the cases run out."""
    kept: list[Row] = []
    made, waiting = 0, list(group.cases)
    while made < group.quota and waiting:
        batch, waiting = waiting[:group.quota - made], waiting[group.quota - made:]
        for case, draft in zip(batch, await asyncio.gather(*(ask(c) for c in batch)), strict=True):
            if draft is None or not getattr(draft, "feasible", True):
                continue
            rows = [r for r in case.rows(draft) if r.query.strip()]
            made += bool(rows)
            kept += rows
    return kept


NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def numbers(value: str) -> set[str]:
    """Figures compared without leading zeros or thousands separators: "01 tỷ" is "1 tỷ", "1.600" is "1600"."""
    return {re.sub(r"[.,](?=\d{3}(?!\d))", "", n).replace(",", ".").lstrip("0") or "0" for n in NUMBER.findall(value)}


def words(value: str) -> list[str]:
    return re.findall(r"\w+", value.casefold())


def runs(value: str, size: int) -> set[str]:
    w = words(value)
    return {" ".join(w[i:i + size]) for i in range(len(w) - size + 1)}


def warnings_for(row: Row, prompt_runs: set[str]) -> list[str]:
    """Free checks. They point the reviewer at a draft; they do not approve or reject it."""
    found = []
    if missing := numbers(row.reference_answer) - numbers(row.source_excerpt) - numbers(row.query):
        if not row.must_refuse and not row.needs_clarification:
            found.append("số trong đáp án không có ở nguồn (có thể do tính ra): " + ", ".join(sorted(missing)))
    if re.search(r"\b(Điều|Khoản)\s+\d|\d+/\d{4}/|\b(nghị định|thông tư)\s+(số\s+)?\d", row.query, re.I):
        found.append("câu hỏi nhắc số hiệu hoặc điều khoản")
    if row.source_excerpt and runs(row.query, 8) & runs(row.source_excerpt, 8):
        found.append("câu hỏi chép ít nhất 8 chữ liền của văn bản")
    if runs(row.query, 6) & prompt_runs:
        found.append("trùng 6 chữ liền với prompt đang dùng")
    if not row.reference_answer.strip():
        found.append("thiếu đáp án tham chiếu")
    return found


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True)) / (math.hypot(*a) * math.hypot(*b) or 1.0)


async def mark_similar(rows: list[Row], marks: list[list[str]], asked: list[tuple[str, str]], embedder) -> None:
    old = list({query: name for name, query in asked}.items())
    vectors = await embedder.embed_batch([r.query for r in rows] + [query for query, _ in old])
    for mine, vector in enumerate(vectors[:len(rows)]):
        score, (query, name) = max(((cosine(vector, v), o) for v, o in zip(vectors[len(rows):], old, strict=True)),
                                   key=lambda s: s[0])
        if score >= SIMILAR:
            marks[mine].append(f"gần giống câu cũ {name} ({score:.2f}): {query[:120]}")


TITLES = {"single_clause": ("Nhóm 1. Tra cứu một điều khoản", 20), "multi_hop": ("Nhóm 2. Hai văn bản", 8),
          "temporal_validity": ("Nhóm 3. Phụ thuộc ngày hiệu lực (giữ theo cặp)", 8),
          "out_of_scope_easy": ("Nhóm 4a. Ngoài phạm vi, dễ", 4), "out_of_scope_hard": ("Nhóm 4b. Ngoài phạm vi, khó", 4),
          "ambiguous": ("Nhóm 5. Thiếu dữ kiện, cần hỏi lại", 6)}


def review_page(records: list[dict], model: str) -> str:
    lines = ["# Bộ câu hỏi vàng v2: bản nháp chờ duyệt", "",
             f"`{model}` soạn, mốc {TODAY:%d/%m/%Y}. Mỗi câu ghi: **giữ**, **sửa** (kèm nội dung sửa) hoặc **bỏ**. Câu có ⚠ nên xem "
             "trước. So đáp án với phần trích nguồn ngay bên dưới.", ""]
    for category, (title, wanted) in TITLES.items():
        group = [r for r in records if r["category"] == category]
        lines += [f"## {title}: có {len(group)}, cần {wanted}", ""]
        for r in group:
            lines += [f"### {r['id']}  ·  Duyệt: ☐", *(f"- ⚠ {w}" for w in r["warnings"]), f"- **Câu hỏi:** {r['query']}",
                      f"- **Đáp án tham chiếu:** {r['reference_answer']}",
                      f"- **Ngày hỏi:** {r['as_of_date']}  ·  **Nguồn:** {r['expected_doc'] or 'không'}, {r['expected_path'] or ''}"]
            if r["secondary_docs"]:
                lines.append(f"- **Văn bản liên quan:** {', '.join(r['secondary_docs'])}")
            if r["note"]:
                lines.append(f"- **Ghi chú:** {r['note']}")
            if r["source_excerpt"]:
                lines += ["", *(f"> {line}" for line in r["source_excerpt"].splitlines())]
            lines.append("")
    return "\n".join(lines) + "\n"


def estimate(groups: dict[str, Group]) -> dict:
    """Cost if every quota is met at the first try, and if every case has to be asked."""
    def cost(cases: list[Case], output: int) -> float:
        given = sum((len(SYSTEM) + len(c.prompt)) / 3 for c in cases)  # about three characters a token, as in the app
        return (given * PRICE[0] + len(cases) * output * PRICE[1]) / 1e6
    first, every = [c for g in groups.values() for c in g.cases[:g.quota]], [c for g in groups.values() for c in g.cases]
    return {"calls": (len(first), len(every)), "usd": (round(cost(first, OUTPUT_TOKENS[0]), 3),
                                                       round(cost(every, OUTPUT_TOKENS[1]), 3)),
            "usd_first_try_with_reasoning": round(cost(first, OUTPUT_TOKENS[1]), 3)}


def parse_more(value: str) -> dict[str, int]:
    """"multi_hop=4,single_clause:VAT=2" → how many drafts to add per group."""
    return {name: int(count) for name, count in (part.split("=") for part in value.split(",") if part)}


async def main_async(args) -> None:
    ids, articles, asked = used_sources()
    more, kept = parse_more(args.more or ""), []
    if more:
        kept = _rows(OUT / "golden_candidates_v2.jsonl")
        ids |= {i for r in kept for i in r["source_chunk_ids"]}
        asked += [(r["id"], r["query"]) for r in kept if r["source_chunk_ids"]]
    async with get_session_factory()() as session:
        listed = (await session.execute(text(
            "SELECT c.id::text AS id, d.document_number AS number, c.structure_path AS path "
            "FROM legal_chunks c JOIN legal_documents d ON d.id = c.document_id"))).all()
        articles |= {(r.number, article(r.path)) for r in listed if r.id in ids}
        blocked = ids | {r.id for r in listed if (r.number, article(r.path)) in articles}
        sampler = Sampler(session, PgVectorChunkRepository(get_session_factory()), SEED, blocked)
        groups = await build_groups(sampler)
        if more:
            groups["temporal_picks"] = await picked_group(sampler)
            if unknown := set(more) - set(groups):
                raise SystemExit(f"không có nhóm {sorted(unknown)}; các nhóm: {sorted(groups)}")
            groups = {name: Group(count, groups[name].cases) for name, count in more.items()}
    print(f"Loại {len(blocked)} đoạn thuộc {len(articles)} điều đã dùng ({len(ids)} đoạn ghi trong các bộ cũ)")
    for name, group in groups.items():
        short = "  ⚠ thiếu đoạn" if len(group.cases) < group.quota else ""
        print(f"  {name}: cần {group.quota}, có {len(group.cases)} đoạn để hỏi{short}")
    print("Ước tính:", json.dumps(estimate(groups), ensure_ascii=False))
    if args.dry_run:
        return

    settings = get_settings()
    gateway = LLMGateway(settings)
    gateway.routes["golden_gen"] = ModelRoute(args.model, None, 120, max_tokens=8000)
    drafter = Drafter(gateway, args.model, OUT / "golden_candidates_v2_drafts.jsonl", args.budget)
    rows: list[Row] = []
    for name, group in groups.items():
        made = await fill(group, drafter.ask)
        rows += made
        print(f"  {name}: {len(made)} câu, đã tốn {drafter.spent:.4f} USD", flush=True)
    rows.sort(key=lambda r: list(TITLES).index(r.category))

    from app.services.embedding import EmbeddingService
    from tests.unit.test_prompt_overlap import prompt_texts
    prompt_runs = {run for body in prompt_texts().values() for line in body.splitlines() for run in runs(line, 6)}
    marks = [warnings_for(r, prompt_runs) for r in rows]
    if rows:
        await mark_similar(rows, marks, asked, EmbeddingService(settings))
    start = max((int(r["id"].rsplit("_", 1)[1]) for r in kept), default=0) + 1
    records = kept + [{"id": f"gv2_{n:03d}", **row.__dict__, "warnings": mark}
                      for n, (row, mark) in enumerate(zip(rows, marks, strict=True), start)]
    (OUT / "golden_candidates_v2.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    (OUT / "GOLDEN_CANDIDATES_V2_REVIEW.md").write_text(review_page(records, args.model), encoding="utf-8")
    print(json.dumps({"rows": dict(Counter(r.category for r in rows)), "marked": sum(map(bool, marks)), "calls": drafter.calls,
                      "failed": drafter.failed, "usd": round(drafter.spent, 4)}, ensure_ascii=False))
    if drafter.spent >= args.budget:
        print("Đã chạm trần chi phí: bộ câu có thể còn thiếu. Chạy lại với trần cao hơn sẽ dùng lại các câu đã soạn.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--dry-run", action="store_true", help="sample and estimate, no model call")
    parser.add_argument("--more", help="add drafts to the existing file: group=count,... (groups as --dry-run lists them)")
    parser.add_argument("--budget", type=float, help="USD; required for a paid run")
    args = parser.parse_args()
    if not args.dry_run and not args.budget:
        parser.error("--budget is required: the run calls a paid model")
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
