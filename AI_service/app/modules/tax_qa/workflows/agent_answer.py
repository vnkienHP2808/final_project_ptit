"""Agent answer (spec 2026-10-31-agent-answer): one model researches and answers from numbered source sentences; a
checker only gives feedback; code checks every citation and amount. Pure code: no import from the nodes package."""

import re
import time
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.tax_qa.domain.citations import joinable_in_source, source_quote_blocks_v2
from app.modules.tax_qa.domain.clarification import QUESTIONS, MissingField
from app.modules.tax_qa.domain.shown_calculations import (
    assumed_amounts,
    computed_amounts,
    spelled_out,
    table_amounts,
    without_zero_terms,
)
from app.modules.tax_qa.domain.source_integrity import exclude_reviewed_rows
from app.modules.tax_qa.workflows.per_part import known_amounts
from app.tax_codes import ALL_CODES

MAX_ROUNDS = 2  # search rounds; the turn after the last one must answer
MAX_SEARCHES = 2  # per round
MAX_NEW_PER_ROUND = 3  # new seed passages per round
MIN_OPTIONS = 2
MAX_OPTIONS = 4
# The field names the model may file a question under, with their meaning (one table, never copied by hand).
FIELD_GUIDE = "\n".join(f"- {name}: {question}" for name, question in QUESTIONS.items())


# A source label as the context prints it: C<n> for a passage, W<n> for a web result (dropped by code, §4.3). 23/11
# retail_013 wrote "C" alone in every reference, so code dropped every statement; the pattern goes to the provider in
# the strict schema, and a reply that still breaks it gets the gateway's one repair call instead of an empty answer.
# C<n> a passage, W<n> a web result (dropped by code, §4.3), F<n> a file the user attached (spec 2026-11-30 §4.3)
LABEL_PATTERN = r"^[CWFcwf][0-9]+$"  # "w1" too: the web check reads labels case-blind


class Ref(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: str = Field(pattern=LABEL_PATTERN)
    quote_index: int


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    case: str
    source: Ref | None


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str
    tax_type: Literal[ALL_CODES] | None


class Statement(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str
    evidence: list[Ref]


class Option(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    choice: str
    evidence: Ref


class AgentTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    cases: list[Case]
    searches: list[Search]
    statements: list[Statement]
    clarification: str | None
    clarification_field: MissingField | None  # new vs spike 2: lets the next turn read a short reply
    clarification_options: list[Option]  # new vs spike 2
    missing: list[str]


class AgentAnswer(BaseModel):
    """The final turn of the tool-calling agent (prompt v5, spec 2026-11-18-agent-tools): an AgentTurn without
    `searches`, since searching is a tool call. Downstream nodes keep reading it as an AgentTurn."""
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    cases: list[Case]
    statements: list[Statement]
    clarification: str | None
    clarification_field: MissingField | None
    clarification_options: list[Option]
    missing: list[str]

    def as_turn(self) -> AgentTurn:
        return AgentTurn.model_validate({**self.model_dump(), "searches": []})


class AgentTurnV10(AgentTurn):
    """Prompt v10 (Kế hoạch sửa lỗi sau RAGAS 18-12, việc 4): `missing` holds only what the user asked; what they did
    not ask but need goes to `missing_related`, so a gap beside the question no longer marks a full answer for an expert
    (18/12: 31/42 answers at confidence 0.3, many for filing or settlement steps nobody asked about)."""
    missing_related: list[str]


class AgentAnswerV10(AgentAnswer):
    missing_related: list[str]

    def as_turn(self) -> AgentTurnV10:
        return AgentTurnV10.model_validate({**self.model_dump(), "searches": []})


# What the answer must not say about a proposal or the ERP (prompt v7 leaves the card to code, ACTION_CARD_LINE), a
# closed list: 22/11 act_03 still opened with "Em không thể đề xuất…" and the action check then proposed nothing.
ACTION_TALK = re.compile(
    r"(?:không|chưa)\s+(?:thể\s+)?(?:tạo\s+|đưa ra\s+|thực hiện\s+)?đề xuất"
    r"|(?:tạo|thao tác tạo)\s+đề xuất"
    r"|đề xuất\s+(?:cập nhật|đổi|thay đổi|chuyển)"
    r"|(?:không|chưa)\s+thể\s+(?:tự\s+)?(?:cập nhật|thay đổi|sửa|đổi)\s+(?:dữ liệu|thuế suất|loại thuế|sản phẩm|hồ sơ)"
    r"|(?:cập nhật|thay đổi|sửa|đổi)[^.;:]{0,60}trong\s+(?:ERP|dữ liệu ERP|hệ thống)"
    r"|(?:xác nhận|khẳng định)\s+(?:là\s+)?đã\s+(?:tạo|cập nhật|đổi)",
    re.IGNORECASE)
CLAUSE = re.compile(r"(?<=[.;:])\s+")


def without_action_talk(turn: AgentTurn) -> AgentTurn:
    """The clauses about proposing or changing data, out of the statements (a statement left empty goes) and the
    missing lines that only say that. Law content stays; the card line is code's."""
    statements = []
    for statement in turn.statements:
        kept = " ".join(c for c in CLAUSE.split(statement.text) if not ACTION_TALK.search(c)).strip()
        if kept:
            statements.append(statement.model_copy(update={"text": kept}))
    missing = [m for m in turn.missing if not ACTION_TALK.search(m)]
    return turn.model_copy(update={"statements": statements, "missing": missing})


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    statement: int
    supported: bool
    problem: str


class CheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    verdicts: list[Verdict]


# A list item ending the list with a clause every item shares (", hồ sơ gồm: …", ", thì …"): live 31/10 the
# documents of all seller groups sat in the last item's [Q#] and were read as that group's only (031, 043).
# Only the two shapes of a clause every item shares; ", gồm: tên…" or ", được quy định tại…" inside one item
# are not (a corpus scan 31/10 merged 205 passages with the wider list, tables and item details among them).
SHARED_TAIL = re.compile(r",\s*(?:hồ sơ\s+(?:bao\s+)?gồm\s*:|thì\s)", re.IGNORECASE)


def is_list_item(quotes: list[str], i: int) -> bool:
    return i > 0 and quotes[i - 1].rstrip().endswith(";") and quotes[i][:1].islower()


# The marker that opens a point or clause of its own ("b) Phạt tiền…", "đ) …", "3. …"): not the rest of the one before.
POINT_START = re.compile(r"^[“\"]?(?:[a-zđ]\)|\d+[a-zđ]?[.)])\s")


def point_lead(quotes: list[str], i: int) -> int | None:
    """The quote that opens the point `quotes[i]` continues, when it is a ';'-split item of that point: "b) Phạt tiền
    từ 1.000.000 đồng đến 2.000.000 đồng trong trường hợp …;" "…;" "… 01 số hóa đơn;". The amount sits in the opening
    quote and the user's case in the last, so an answer citing only the last lost its amount to the code check
    (g2_034, 18/12: the right fine dropped twice, a side sentence answered alone)."""
    j = i
    while j > 0 and is_list_item(quotes, j) and not POINT_START.match(quotes[j]):
        j -= 1
    return j if j != i else None


def quote_blocks(content: str) -> list[str]:
    """source_quote_blocks_v2, except that a ';'-split list whose last item carries the shared clause stays one
    quote with its lead-in, so the model reads the clause as applying to every item. Other lists keep their items."""
    quotes = source_quote_blocks_v2(content)
    out, i = [], 0
    while i < len(quotes):
        end = i
        while end + 1 < len(quotes) and is_list_item(quotes, end + 1):
            end += 1
        # The parts listed after the shared clause ("…hồ sơ gồm: chứng từ…; bảng kê…") stay their own quotes.
        tail = next((j for j in range(end, i, -1) if SHARED_TAIL.search(quotes[j])), None)
        if tail is not None:
            joined = " ".join(quotes[i:tail + 1])
            if joinable_in_source(joined, content):
                out.append(joined)
                i = tail + 1
                continue
        out.append(quotes[i])
        i += 1
    return out


def quoted_chunks(context_chunks: list[dict]) -> list[dict]:
    """The context with its source sentences split once; the model cites them as [C#][Q#]."""
    return [{**c, "quotes": quote_blocks(c["content"])} for c in context_chunks]


def numbered(chunks: list[dict]) -> list[dict]:
    return [{**c, "content": "\n".join(f"[Q{i}] {s}" for i, s in enumerate(c["quotes"], 1))} for c in chunks]


def passage_entry(label: str, chunk: Any) -> dict:
    """A searched passage (RetrievedChunk) as a context entry, same fields as spike 2."""
    content, _ = exclude_reviewed_rows(chunk.content)
    return {"label": label, "chunk_id": chunk.chunk_id, "document_number": chunk.document_number,
            "document_title": chunk.document_title, "structure_path": chunk.structure_path, "content": content,
            "context_role": chunk.context_role, "amends_document_number": chunk.amends_document_number,
            "token_count": chunk.token_count, "quotes": quote_blocks(content)}


def remaining_seconds(state: dict, deadline_s: float) -> float | None:
    started = state.get("graph_started_at")
    return None if started is None else deadline_s - (time.perf_counter() - started)


def has_time(state: dict, deadline_s: float, need_s: float) -> bool:
    """Cut a step only when it would certainly cross the deadline (spec §6.1): a question that met it in the spike
    keeps every step."""
    left = remaining_seconds(state, deadline_s)
    return left is None or left >= need_s


def given_amounts(*texts: str) -> set:
    """The amounts of the question, the code's figures and the cited quotes, read line by line: read as one text, a
    question ending in an amount ran into the next line ("… 88 triệu" + "5.569.771.050 đồng" read as one malformed
    amount), the scan refused the whole text and every statement was dropped (live 16/11)."""
    return {a for text in texts for line in text.splitlines() for a in known_amounts(line)}


def with_point_leads(refs: list, by_label: dict) -> list:
    """Each cited item that carries no amount of its own, preceded by the opening quote of its point when that one
    states the amounts: the amount check, the checker and the citation then read the point whole. Only that point's own
    amounts come in; an amount of another point is still refused."""
    out = []
    for ref in refs:
        quotes = by_label[ref.label]["quotes"]
        lead = point_lead(quotes, ref.quote_index - 1)
        if (lead is not None and given_amounts(quotes[lead]) and not given_amounts(quotes[ref.quote_index - 1])
                and not any(r.label == ref.label and r.quote_index == lead + 1 for r in [*refs, *out])):
            out.append(Ref(label=ref.label, quote_index=lead + 1))
        out.append(ref)
    return out


def verify_statements(turn: AgentTurn, chunks: list[dict], question: str, known: str = "",
                      earlier: AgentTurn | None = None) -> tuple[list[dict], list[dict]]:
    """The statements that pass the code check, and the rest with the reason. `earlier`: the draft being revised; a
    result code already recomputed there may be repeated without its calculation."""
    computed: set = set()
    if earlier is not None:
        _verify(earlier, chunks, question, known, computed)
    return _verify(turn, chunks, question, known, computed)


def _verify(turn: AgentTurn, chunks: list[dict], question: str, known: str,
            computed: set) -> tuple[list[dict], list[dict]]:
    """Spike-2 code check: every [C#][Q#] must exist, and every amount must be in the question, in `known` (what
    names the selected products), in a cited quote, or the result of a calculation the statement shows and code finds
    right (Báo cáo 9.133). The quote is copied from the source by code, never by the model."""
    by_label = {c["label"]: c for c in chunks}
    question = spelled_out(question)
    outcome: dict[int, dict] = {}
    waiting = []
    for position, s in enumerate(turn.statements):
        if any(r.label.strip().upper().startswith("W") for r in s.evidence):
            # a web result is never a source (spec 2026-11-20-web-search §4.3)
            outcome[position] = {"text": s.text, "reason": "web_evidence"}
            continue
        refs = [r for r in s.evidence
                if r.label in by_label and 1 <= r.quote_index <= len(by_label[r.label]["quotes"])]
        if not refs or len(refs) != len(s.evidence):
            outcome[position] = {"text": s.text, "reason": "citation_not_in_sources"}
            continue
        refs = with_point_leads(refs, by_label)
        quotes = [by_label[r.label]["quotes"][r.quote_index - 1] for r in refs]
        given = given_amounts(question, known, *quotes) | set().union(*map(table_amounts, quotes))
        stated = re.sub(r"(=\s*)-(?=\s*\d)", r"\1−", s.text)  # "= -7 triệu" would read as no amount at all
        waiting.append((position, s.text, refs, quotes, given, without_zero_terms(stated)))
    # The conclusion comes first and its calculation after it, so a statement may use the results of any other one that
    # is kept: go round until nothing more passes. `computed` grows only from kept statements.
    progress = True
    while waiting and progress:
        progress, left = False, []
        for item in waiting:
            position, text, refs, quotes, given, stated = item
            shown = computed_amounts(stated, given | computed, "\n".join([question, known, *quotes]))
            lacking = known_amounts(stated) - given - computed - shown - assumed_amounts(stated)
            if lacking:
                left.append(item)
                outcome[position] = {"text": text, "reason": "amount_not_in_quotes",
                                     "amounts": sorted(int(a) for a in lacking)}
                continue
            progress = True
            computed |= shown
            outcome[position] = {"text": text, "refs": [[r.label, r.quote_index] for r in refs], "quotes": quotes,
                                 # what code worked out again, for the checker that reads one statement at a time
                                 "recomputed": sorted(int(a) for a in known_amounts(stated) & computed - given)}
        waiting = left
    ordered = [outcome[position] for position in sorted(outcome)]
    return [o for o in ordered if "reason" not in o], [o for o in ordered if "reason" in o]


AMOUNT_LOST_NOTE = ("Chưa có kết luận về số tiền anh/chị hỏi: câu nêu số tiền không đối chiếu được với câu nguồn đã "
                    "trích nên hệ thống đã bỏ; cần đối chiếu văn bản gốc trước khi áp dụng.")


def amount_lost(requested_outputs: list[dict], dropped: list[dict], kept_texts: list[str]) -> bool:
    """The user asked for an amount, code removed a statement for an amount it could not find in the quotes, and no
    statement left states one: the answer would otherwise pass for complete on its side sentences (g2_034, 18/12: the
    fine dropped, "buộc lập hóa đơn" answered alone at confidence 0.8)."""
    return (any(o.get("kind") == "monetary_amount" for o in requested_outputs or [])
            and any(d.get("reason") == "amount_not_in_quotes" for d in dropped or [])
            and not any(known_amounts(line) for text in kept_texts for line in text.splitlines()))


def checked_options(turn: AgentTurn, chunks: list[dict]) -> list[dict]:
    """The question's choices whose source sentence exists; fewer than two is no choice at all."""
    by_label = {c["label"]: c for c in chunks}
    options = []
    for option in turn.clarification_options:
        ref, source = option.evidence, by_label.get(option.evidence.label)
        if source is None or not 1 <= ref.quote_index <= len(source["quotes"]):
            continue
        options.append({"choice": option.choice, "label": ref.label, "quote": source["quotes"][ref.quote_index - 1]})
    options = options[:MAX_OPTIONS]
    return options if len(options) >= MIN_OPTIONS else []


# The labels of the context as a sentence may carry them: "[C7][Q2] [C7][Q9]", "C11[Q2–Q5]", "[F1]".
_BRACKETED = r"\[[CWFQ]\d+(?:\s*[,–-]\s*[CWFQ]?\d+)*\]"
SENTENCE_LABELS = re.compile(rf"(?P<lead> *(?<!\w)(?i:tại|ở|theo|trong) +| *)"
                             rf"(?P<labels>(?:\b[CWF]\d+)?{_BRACKETED}(?: *{_BRACKETED})*)")


def source_names(chunks: list[dict]) -> dict[str, str]:
    return {c["label"]: f"file {c['structure_path']}" if c.get("kind") == "file" else
            ", ".join(filter(None, [c.get("structure_path"), c.get("document_number")])) for c in chunks}


def readable(text: str, names: dict[str, str]) -> str:
    """The text without the labels of the context (4 of 43 answers with a file printed them, CHAT_FILES_20261130; the
    evidence marks follow each statement anyway). Where a label stands for its source ("nêu tại C11[Q4]") the source's
    name takes its place. Plain [C1] markers stay: the client draws them as links."""
    def replace(match: re.Match) -> str:
        lead, labels = match["lead"], match["labels"]
        if not re.search(r"[QF]\d", labels):
            return match[0]
        if not lead.strip() and labels.startswith("["):
            return ""
        found = [names[n] for n in dict.fromkeys(re.findall(r"[CWF]\d+", labels)) if names.get(n)]
        return lead + "; ".join(found) if found else ""

    return SENTENCE_LABELS.sub(replace, text)


RELATED_MISSING_HEADING = "Việc liên quan chưa có trong văn bản em tra được: "


def render_answer(kept: list[dict], missing: list[str], files: dict[str, str] | None = None,
                  related: list[str] = ()) -> str:
    """Spike-2 render without the "Hỏi thêm" line (the question travels in `clarification`) and without the
    "Nguồn" line (the client lists `citations`). A file the user attached is named, never a citation marker."""
    files = files or {}

    def marks(statement: dict) -> str:
        labels = list(dict.fromkeys(label for label, _ in statement["refs"]))
        legal = "".join(f"[{label}]" for label in labels if label not in files)
        named = list(dict.fromkeys(files[label] for label in labels if label in files))
        return " ".join(filter(None, [legal, f"(theo file {', '.join(named)})" if named else ""]))

    lines = [s["text"] + " " + marks(s) for s in kept]
    if missing:
        lines.append("Nguồn trong kho chưa có: " + "; ".join(missing))
    if related:
        lines.append(RELATED_MISSING_HEADING + "; ".join(related))
    return "\n\n".join(lines)
