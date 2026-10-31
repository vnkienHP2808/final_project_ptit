"""Optional source-backed presentation for CIT rate questions, not a tax engine.

The public AnswerResult and the support checker contract remain unchanged.
Presence of a section is structural coverage, never a semantic verdict.
"""

import re

from pydantic import BaseModel, Field

from app.modules.tax_qa.domain.citations import resolve_quote_selections, text_labels
from app.modules.tax_qa.domain.clarification import MissingField
from app.modules.tax_qa.workflows.schemas import AnswerResult, CitationOut

PART_LABELS = {
    "conclusion": "kết luận về thuế suất",
    "rate_basis": "ngưỡng và kỳ doanh thu xét thuế suất",
    "eligibility": "điều kiện và ngoại lệ áp dụng",
    "tax_base": "phân biệt doanh thu xét ngưỡng với căn cứ tính tiền thuế",
}


class CitedStatement(BaseModel):
    text: str = Field(description="Một nhận định ngắn, không gộp nhiều quy định hoặc danh sách phủ định")
    citations: list[CitationOut] = Field(default_factory=list)


class SourceSentence(BaseModel):
    label: str
    quote_index: int = Field(ge=1)


class CITRateAnswerResult(BaseModel):
    conclusion: list[CitedStatement] = Field(default_factory=list, max_length=3)
    rate_basis: list[CitedStatement] = Field(default_factory=list, max_length=4)
    eligibility: list[CitedStatement] = Field(default_factory=list, max_length=4)
    tax_base: list[CitedStatement] = Field(default_factory=list, max_length=3)
    revenue_definition: list[SourceSentence] = Field(
        default_factory=list,
        max_length=2,
        description="Chọn câu nguồn Q định nghĩa các thành phần doanh thu; hệ thống trích nguyên văn, không diễn giải",
    )
    confidence: float = Field(ge=0, le=1)
    insufficient_context: bool = False
    needs_clarification: bool = False
    missing_field: MissingField | None = None


def is_cit_rate_question(state: dict) -> bool:
    question = state.get("question", "").lower()
    # The input wording is explicit legal scope. Do not let a nullable/tentative
    # classifier tax_type silently disable the requested CIT presentation.
    if not re.search(r"\b(?:tndn|thu nhập doanh nghiệp)\b", question):
        return False
    # Use only the actual user question, not a rewrite that may invent intent.
    if re.search(r"số (?:tiền )?thuế|bao nhiêu tiền|ước (?:tính|lượng)|công thức", question):
        return False
    return bool(re.search(r"thuế suất|bao nhiêu\s*(?:%|phần trăm)", question))


def render_cit_rate(result: CITRateAnswerResult, contexts: list[dict]) -> dict:
    sections, citations = {}, []
    for part in PART_LABELS:
        statements = []
        for statement in getattr(result, part):
            if not statement.text.strip():
                continue
            labels = list(dict.fromkeys(c.label for c in statement.citations))
            suffix = " ".join(f"[{label}]" for label in labels if label not in text_labels(statement.text))
            statements.append((statement.text.strip().rstrip(".") + " " + suffix).strip() + ".")
            citations.extend(c.model_dump() for c in statement.citations)
        sections[part] = statements
    definition = resolve_quote_selections({"citations": [c.model_dump() for c in result.revenue_definition]}, contexts)[
        "citations"
    ]
    # Source text is copied by code; a model cannot broaden a parenthetical
    # exclusion while paraphrasing this definition. Invalid indices still fail
    # quote validation, rather than silently disappearing.
    quoted = [f"{c['quote'].rstrip('.')} [{c['label']}]." for c in definition if c.get("quote")]
    text = "\n".join(
        [
            *sections["conclusion"],
            *sections["rate_basis"],
            *quoted,
            *sections["eligibility"],
            *sections["tax_base"],
        ]
    )
    answer = AnswerResult(
        answer=text,
        citations=[*citations, *definition],
        confidence=result.confidence,
        insufficient_context=result.insufficient_context,
        needs_clarification=result.needs_clarification,
        missing_field=result.missing_field,
    ).model_dump()
    answer = resolve_quote_selections(answer, contexts)
    answer["cit_rate_sections"] = sections
    answer["cit_rate_draft"] = result.model_dump()
    return answer


def section_coverage(answer: dict) -> dict:
    sections = answer.get("cit_rate_sections")
    if sections is None or answer.get("needs_clarification") or answer.get("insufficient_context"):
        return {}
    # Recompute after pruning: stale generation metadata must not claim that a
    # removed section is still present. No extra LLM call is needed.
    current = answer.get("answer", "")
    missing = [key for key in PART_LABELS if not any(s in current for s in sections.get(key, []))]
    return {"section_coverage_checked": True, "missing_sections": missing}
