"""Internal evidence-bound statements; the public response remains unchanged."""

import re
from typing import ClassVar

from pydantic import BaseModel, Field, model_validator

from app.modules.tax_qa.domain.citations import resolve_quote_selections, split_claims, text_labels
from app.modules.tax_qa.domain.clarification import SpecificMissingField
from app.modules.tax_qa.domain.document_designations import canonical_document_designations
from app.modules.tax_qa.domain.evidence import evidence_cards


class EvidenceSelection(BaseModel):
    label: str = Field(description="Nhãn nguồn C1, C2... không kèm ngoặc")
    quote_index: int = Field(ge=1, description="Số Q của câu nguồn trong đoạn được chọn")


class GroundedStatement(BaseModel):
    text: str = Field(min_length=1, description="Một nhận định, không tự chèn nhãn C hoặc Q")
    evidence: list[EvidenceSelection] = Field(min_length=1, description="Câu nguồn trực tiếp hỗ trợ nhận định")

    @model_validator(mode="after")
    def one_claim_without_labels(self):
        if not split_claims(self.text) or text_labels(self.text) or re.search(r"\[Q\d+\]", self.text):
            raise ValueError("Each statement must contain text without citation labels")
        return self


class Application(BaseModel):
    """How the user's situation falls under a general rule (spec 4.2); the checker judges it per claim."""
    label: str
    quote_index: int = Field(ge=1)
    case_quote: str = Field(min_length=2, max_length=200, description="Nguyên văn lời người dùng mô tả tình huống")
    reasoning: str = Field(min_length=3, max_length=240, description="Một câu: vì sao tình huống thuộc quy định")


class PartStatement(GroundedStatement):
    unit_id: str = Field(description="unit_id của phần câu hỏi mà nhận định trả lời")
    application: Application | None = None


class StatementAnswerResult(BaseModel):
    provider_strict_json: ClassVar[bool] = True
    # Decide (answer, ask, or no basis) before writing the statements that follow from that decision.
    wire_field_order: ClassVar[tuple[str, ...]] = (
        "case_assessments", "insufficient_context", "needs_clarification", "missing_field", "statements")
    statements: list[GroundedStatement] = Field(default_factory=list)
    caveats: list[GroundedStatement] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    insufficient_context: bool = False
    needs_clarification: bool = False
    missing_field: SpecificMissingField | None = Field(default=None, description=
        "Dữ kiện quyết định thực sự còn thiếu. product_form: dạng hàng/mức chế biến; product_composition: "
        "thành phần/công dụng. Không chọn product khi đã biết ID/tên, không dùng details.")

    @model_validator(mode="before")
    @classmethod
    def reject_generic_clarification(cls, value):
        if (isinstance(value, dict) and value.get("needs_clarification")
                and value.get("missing_field") in (None, "details")):
            raise ValueError("Clarification requires a specific decisive missing_field, not details. "
                             "Use product_form or product_composition only when those facts are decisive.")
        return value

    @model_validator(mode="after")
    def require_answer_or_unavailable(self):
        if self.needs_clarification and self.missing_field in {None, "details"}:
            raise ValueError("Clarification requires a specific decisive missing_field, not details. "
                             "For a method/formula request, explain the sourced method with variables; "
                             "missing numerical inputs alone do not prevent explaining the method.")
        if not self.statements and not (self.insufficient_context or self.needs_clarification):
            raise ValueError("A substantive answer needs at least one sourced statement: statements=[] with "
                             "needs_clarification=false and insufficient_context=false answers nothing. Put the "
                             "conclusion in statements (text + evidence), or set needs_clarification with its "
                             "missing_field, or insufficient_context")
        return self


def render_statement_answer(result: StatementAnswerResult, contexts: list[dict]) -> dict:
    citations: list[dict] = []
    bindings: dict[str, list] = {"claims": [], "caveats": []}
    # Only per-part statements carry a unit, so v15-v18 bindings stay identical.
    per_part = any(hasattr(s, "unit_id") for s in [*result.statements, *result.caveats])
    if per_part:
        bindings["claim_units"], bindings["claim_applications"], bindings["caveat_units"] = [], [], []
        # Which statement each claim was split from: a clause after ";" keeps the condition its statement opened with.
        bindings["claim_items"] = []

    def render(items: list[GroundedStatement], key: str) -> list[str]:
        rendered = []
        for position, item in enumerate(items, 1):
            numbers = [c.get("document_number", "") for c in contexts
                       if c["label"] in {ref.label for ref in item.evidence}]
            text = canonical_document_designations(item.text, numbers)
            indices, labels = [], []
            for ref in item.evidence:
                raw = {"label": ref.label, "quote_index": ref.quote_index}
                if raw not in citations:
                    citations.append(raw)
                index = citations.index(raw) + 1
                if index not in indices:
                    indices.append(index)
                if ref.label not in labels:
                    labels.append(ref.label)
            # The model explicitly binds evidence to this item. Split a grouped
            # item deterministically, then check every resulting claim against
            # that binding; never infer links from a flat paragraph-end label.
            for claim in split_claims(text):
                bindings[key].append(indices)
                if per_part and key == "claims":
                    bindings["claim_units"].append(item.unit_id)
                    bindings["claim_applications"].append(item.application.model_dump() if item.application else None)
                    bindings["claim_items"].append(position)
                elif per_part:
                    # Caveats reach the user too, so they pass the same per-unit checks as claims.
                    bindings["caveat_units"].append(item.unit_id)
                rendered.append(claim.strip() + " " + "".join(f"[{label}]" for label in labels))
        return rendered

    statements = render(result.statements, "claims")
    caveats = render(result.caveats, "caveats")
    answer = {"answer": "\n\n".join(statements), "caveats": caveats, "citations": citations,
              "confidence": result.confidence, "insufficient_context": result.insufficient_context,
              "needs_clarification": result.needs_clarification, "missing_field": result.missing_field,
              "clarification_question": None, "evidence_bindings": bindings}
    return resolve_quote_selections(answer, contexts)


def statement_evidence_cards(answer: dict) -> list[dict]:
    return evidence_cards(answer)


def retain_statement_evidence(answer: dict, claim_ids: list[int], caveat_ids: list[int]) -> dict:
    """Pruning must preserve and renumber the exact evidence of every retained item."""
    bindings = answer["evidence_bindings"]
    claims, caveats = split_claims(answer.get("answer", "")), answer.get("caveats", [])
    selected = {"claims": claim_ids, "caveats": caveat_ids}
    new_bindings, indices = {}, []
    for surface, ids in selected.items():
        refs = bindings.get(surface, [])
        if any(n < 1 or n > len(refs) for n in ids):
            raise ValueError("Cannot prune statements with inconsistent evidence bindings")
        new_bindings[surface] = [refs[n - 1] for n in ids]
        indices.extend(i for group in new_bindings[surface] for i in group)
    extras = {name: [bindings[name][n - 1] for n in ids]
              for name, ids in (("claim_units", claim_ids), ("claim_applications", claim_ids),
                                ("claim_items", claim_ids), ("caveat_units", caveat_ids)) if name in bindings}
    retained_indices = list(dict.fromkeys(indices))
    citations = answer.get("citations", [])
    if any(i < 1 or i > len(citations) for i in retained_indices):
        raise ValueError("Cannot retain an unknown citation")
    remapped = {old: new for new, old in enumerate(retained_indices, 1)}
    return {**answer, "answer": "\n\n".join(claims[n - 1] for n in claim_ids),
            "caveats": [caveats[n - 1] for n in caveat_ids],
            "citations": [citations[i - 1] for i in retained_indices],
            "evidence_bindings": {
                **{surface: [[remapped[i] for i in group] for group in groups]
                   for surface, groups in new_bindings.items()}, **extras}}
