"""Case plan (spec 2026-10-30-case-planning §3): per request unit, the cases the sources treat differently.

A branch either points to a supplied [Q#] (its rule, kept verbatim by code) or carries a search for a related case
that has no source yet. `case` is model wording: it steers the answer and the checker, never reaches the user."""

from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.tax_qa.application.ports import rewrite_logic
from app.modules.tax_qa.domain.citations import source_quote_blocks, source_quote_blocks_v2, split_claims
from app.modules.tax_qa.workflows.per_part import plan_violations
from app.modules.tax_qa.workflows.statement_answer import retain_statement_evidence
from app.tax_codes import ALL_CODES

# Caps are applied by code when the plan is stored: an over-long plan is not a wrong plan, and rejecting it cost a
# schema-repair call on half the questions of measurement step 1 (30/10).
MAX_BRANCHES_PER_UNIT = 4
MAX_BRANCHES = 6
MAX_RELATED = 2  # related consequences of the whole plan, kept apart so the asked cases cannot crowd them out
# Vietnamese case names run long; a long name is not a wrong plan, so it is accepted and cut when stored.
MAX_CASE_CHARS = 300
STORED_CASE_CHARS = 120
TaxCode = Literal[ALL_CODES]


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: str
    quote_index: int


class BranchSearch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=8, max_length=200)
    tax_type: TaxCode | None = None


class Branch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^B\d{1,2}$")
    case: str = Field(min_length=2, max_length=MAX_CASE_CHARS)
    relation: Literal["asked", "related"]
    source: SourceRef | None = None
    search: BranchSearch | None = None


class RelatedCheck(BaseModel):
    """One other tax the same transaction may touch. A required list, so the model must weigh each one.

    An applying consequence always carries a search: the context was retrieved for the asked part, so a sentence of
    that other tax present by chance does not mean its main provision is (008 in step 1, run 3). A source, when the
    context has one, stays the case's rule."""
    model_config = ConfigDict(extra="forbid", strict=True)
    tax_type: TaxCode
    applies: bool
    case: str | None = Field(default=None, max_length=MAX_CASE_CHARS)
    source: SourceRef | None = None
    search: BranchSearch | None = None


class UnitPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    unit_id: str
    branches: list[Branch]
    related: list[RelatedCheck]


class CasePlanResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    provider_compact_schema: ClassVar[bool] = True  # like the rewrite schema: Gemini rejects bounded strict schemas
    units: list[UnitPlan] = Field(max_length=8)


def _check_source(where: str, source: SourceRef | None, search: BranchSearch | None, choices: dict) -> None:
    if (source is None) == (search is None):
        raise ValueError(f"{where}: give exactly one of source or search")
    if source and not 1 <= source.quote_index <= len(choices.get(source.label, [])):
        raise ValueError(f"{where}: source must be a real [Q#] of a supplied [C#]")


def quote_contexts(contexts: list[dict], rewrite_version: str) -> list[dict]:
    """The [Q#] numbering generation uses for the same rewrite version, so a planned rule is the answer's [Q#]."""
    factory = source_quote_blocks_v2 if rewrite_logic(rewrite_version) == "v19" else source_quote_blocks
    return [{**c, "quote_choices": factory(c["content"])} for c in contexts]


def bound_case_plan(state: dict, contexts: list[dict]) -> type[CasePlanResult]:
    units = {u["unit_id"] for u in state.get("request_units", [])}
    choices = {c["label"]: c["quote_choices"] for c in contexts}

    class BoundCasePlan(CasePlanResult):
        @model_validator(mode="after")
        def valid_plan(self):
            ids = set()
            if len({u.unit_id for u in self.units}) != len(self.units):
                raise ValueError("one entry per unit_id")
            for unit in self.units:
                if unit.unit_id not in units:
                    raise ValueError(f"unit_id must be one of {sorted(units)}")
                names = set()
                for b in unit.branches:
                    if b.id in ids:
                        raise ValueError(f"{b.id}: branch ids must be unique")
                    ids.add(b.id)
                    _check_source(b.id, b.source, b.search, choices)
                    name = " ".join(b.case.lower().split())
                    if name in names:
                        raise ValueError(f"{b.id}: case names must differ within a unit")
                    names.add(name)
                for n, r in enumerate(unit.related, 1):
                    if not r.applies:
                        continue  # what a ruled-out tax carries is never used
                    where = f"{unit.unit_id} related {n}"
                    if not r.case or len(r.case.strip()) < 2:
                        raise ValueError(f"{where}: an applying consequence needs a case")
                    if r.search is None:
                        raise ValueError(f"{where}: an applying consequence needs a search")
                    if r.source:
                        _check_source(where, r.source, None, choices)
            return self

    return BoundCasePlan


def short_case(case: str) -> str:
    """The stored case name: guidance for the answer and the checker only, so cutting at a word is safe."""
    case = " ".join(case.split())
    if len(case) <= STORED_CASE_CHARS:
        return case
    cut = case[:STORED_CASE_CHARS - 1]
    return (cut.rsplit(" ", 1)[0] if " " in cut else cut) + "…"


def plan_dict(result: CasePlanResult, contexts: list[dict]) -> dict | None:
    """The checked plan as state data; a fixed source keeps its chunk_id, since [C#] labels are renumbered later.

    Caps apply in order: at most MAX_BRANCHES_PER_UNIT cases per unit and MAX_BRANCHES in the plan, plus up to
    MAX_RELATED applying related consequences, which get the next free ids. A related consequence on a rule an
    asked case already quotes adds nothing and is skipped."""
    by_label = {c["label"]: c for c in contexts}

    def item(bid, case, relation, source, search):
        out = {"id": bid, "case": short_case(case), "relation": relation, "source": None, "search": None}
        if source:
            chunk = by_label[source.label]
            out["source"] = {"chunk_id": chunk["chunk_id"], "label": source.label,
                             "quote_index": source.quote_index,
                             "quote": chunk["quote_choices"][source.quote_index - 1]}
            if search:
                out["probe"] = search.model_dump()  # searched too, but the case keeps its rule if nothing is found
        else:
            out["search"] = search.model_dump()
        return out

    next_id = 1 + max((int(b.id[1:]) for u in result.units for b in u.branches), default=0)
    total, related, units = 0, 0, []
    for unit in result.units:
        branches = []
        for b in unit.branches[:MAX_BRANCHES_PER_UNIT]:
            if total < MAX_BRANCHES:
                branches.append(item(b.id, b.case, b.relation, b.source, b.search))
                total += 1
        quoted = {(b["source"]["label"], b["source"]["quote_index"]) for b in branches if b["source"]}
        for r in unit.related:
            if not r.applies or related >= MAX_RELATED or next_id > 99:
                continue
            if r.source and (r.source.label, r.source.quote_index) in quoted:
                continue
            branches.append(item(f"B{next_id}", r.case, "related", r.source, r.search))
            next_id, related = next_id + 1, related + 1
        if branches:
            units.append({"unit_id": unit.unit_id, "branches": branches})
    return {"version": 1, "units": units} if units else None


def _kept(plan: dict | None, keep) -> dict | None:
    if not plan:
        return None
    units = []
    for unit in plan["units"]:
        branches = [b2 for b in unit["branches"] if (b2 := keep(b)) is not None]
        if branches:
            units.append({**unit, "branches": branches})
    return {**plan, "units": units} if units else None


def without_search(plan: dict | None) -> dict | None:
    """The plan when no supplementary search ran or it failed: a case without a source is dropped (§4)."""
    return _kept(plan, lambda b: None if b["search"] else b)


def settle_plan(plan: dict | None, contexts: list[dict]) -> dict | None:
    """Re-attach the plan to the context after [C#] labels were renumbered (supplementary search, repair)."""
    labels = {c["chunk_id"]: c["label"] for c in contexts}

    def keep(b):
        found = [c["label"] for c in contexts if b["id"] in c.get("branch_ids", [])]
        if b["source"]:
            label = labels.get(b["source"]["chunk_id"])
            if not label:
                return None
            return {**b, "source": {**b["source"], "label": label}, **({"found_labels": found} if found else {})}
        return {**b, "found_labels": found} if found else None
    return _kept(plan, keep)


CASE_PLAN_ANSWER_RULES = """
CASE_PLAN (trong USER) liệt kê các trường hợp mà nguồn xử lý khác nhau; đó là chỉ dẫn, không phải nguồn luật.
- Mỗi trường hợp có nguồn [C#][Q#]: ít nhất một statement của đúng unit_id đó trích chính [Q#] ấy. Chưa biết tình
  huống thuộc trường hợp nào: viết "Nếu/Trường hợp … thì …", application=null; dữ kiện đã cho thấy tình huống thuộc
  trường hợp nào: kết luận cho trường hợp đó kèm application.
- Không gộp hai trường hợp có quy định khác nhau vào cùng một statement.
- Trường hợp có "nguồn bổ sung": viết statement riêng nếu đoạn đó đủ căn cứ, nếu không thì bỏ qua.
- Khi hỏi lại, options của clarification ưu tiên đúng các trường hợp trong CASE_PLAN.
"""
CASE_PLAN_CHECK_RULE = (
    "\nMột ý gộp nhiều đối tượng dưới cùng một quy tắc thì quy tắc đó phải đúng cho từng đối tượng; nếu nguồn hoặc "
    "CASE_PLAN xếp một đối tượng vào trường hợp có quy định khác thì supported=false.")
RELATION_WORDS = {"asked": "hỏi", "related": "liên quan"}


def format_case_plan(plan: dict) -> str:
    lines = ["CASE_PLAN (các trường hợp nguồn xử lý khác nhau; không phải nguồn luật):"]
    for unit in plan["units"]:
        for b in unit["branches"]:
            extra = "".join(f"[{label}]" for label in b.get("found_labels", []))
            where = (f"nguồn [{b['source']['label']}][Q{b['source']['quote_index']}]" if b["source"]
                     else "nguồn bổ sung " + extra)
            if b["source"] and extra:
                where += "; nguồn bổ sung " + extra
            lines.append(f"{unit['unit_id']} {b['id']} «{b['case']}» ({RELATION_WORDS[b['relation']]}) → {where}")
    return "\n".join(lines)


# Opens with a conditional opener (per_part.CONDITIONAL_OPENERS): if the checker marks this very rule as an unknown
# condition, the per-part layer keeps the caveat instead of dropping it as a picked branch.
PLAN_GAP_CAVEAT = "Trường hợp khác, nguồn quy định riêng tại [{label}]: \"{quote}\""


def describe_violations(violations: list[dict], plan: dict) -> str:
    names = {b["id"]: b["case"] for unit in plan["units"] for b in unit["branches"]}
    parts = []
    for v in violations:
        if v["kind"] == "missing_branch":
            parts.append(f"Trường hợp {v['branch_id']} «{names.get(v['branch_id'], '')}» [{v['label']}]"
                         f"[Q{v['quote_index']}] của {v['unit_id']} chưa có statement nào nêu; thêm một statement "
                         "trích đúng [Q#] đó")
        else:
            parts.append(f"Statement {v['statement']} gộp các trường hợp {', '.join(v['branch_ids'])} có quy định "
                         "khác nhau; tách thành từng statement, mỗi statement trích câu của đúng một trường hợp")
    return "Câu trả lời chưa theo CASE_PLAN: " + "; ".join(parts) + "."


def enforce_plan(answer: dict, violations: list[dict], checks: list[dict], plan: dict) -> dict:
    """After the one retry (§5.4): drop statements that merge cases, unless nothing would remain, and quote each
    missing case's rule verbatim as a code-written caveat. A case that only a dropped statement cited is missing
    too, so the violations are computed again on the pruned answer. When every statement merges cases nothing can
    be dropped; they stay and each case they merge gets its own caveat. No model wording reaches the user here."""
    claims = split_claims(answer.get("answer", ""))
    merged = {n for v in violations if v["kind"] == "merged_branches" for n in v["claims"]}
    keep = [n for n in range(1, len(claims) + 1) if n not in merged]
    out = answer
    if merged and keep:
        out = retain_statement_evidence(answer, keep, list(range(1, len(answer.get("caveats", [])) + 1)))
        violations = [*violations, *plan_violations(out, checks, plan)]
    elif merged:
        rules = {b["id"]: b["source"] for unit in plan["units"] for b in unit["branches"] if b["source"]}
        violations = [*violations, *({"kind": "missing_branch", "unit_id": v["unit_id"], "branch_id": bid,
                                      "label": rules[bid]["label"], "quote": rules[bid]["quote"]}
                                     for v in violations if v["kind"] == "merged_branches"
                                     for bid in v["branch_ids"] if bid in rules)]
    bindings = {k: list(v) for k, v in (out.get("evidence_bindings") or {}).items()}
    citations, caveats = list(out.get("citations", [])), list(out.get("caveats", []))
    for v in violations:
        if v["kind"] != "missing_branch":
            continue
        citation = {"label": v["label"], "quote": v["quote"]}
        caveat = PLAN_GAP_CAVEAT.format(label=v["label"], quote=v["quote"])
        if caveat in caveats:
            continue  # two cases on one rule, or a case missing before and after the pruning: one caveat
        if citation not in citations:
            citations.append(citation)
        caveats.append(caveat)
        bindings.setdefault("caveats", []).append([citations.index(citation) + 1])
        if "caveat_units" in bindings:
            bindings["caveat_units"].append(v["unit_id"])
    return {**out, "citations": citations, "caveats": caveats, "evidence_bindings": bindings}
