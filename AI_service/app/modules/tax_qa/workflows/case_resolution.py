"""Source-grounded applicability per request unit, sharing generation and support calls."""

import json
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.tax_qa.domain.citations import quote_in_source, source_quote_blocks
from app.modules.tax_qa.domain.clarification import MissingField
from app.modules.tax_qa.domain.conversation_memory import conversation_view
from app.modules.tax_qa.workflows.statement_answer import EvidenceSelection, StatementAnswerResult


class SourceReference(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: str
    quote: str = Field(min_length=12)


class FactReference(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source_id: str
    quote: str = Field(min_length=1, max_length=500)


class CaseCondition(SourceReference):
    # `details` is allowed only for a known fact that no named field fits (validated below): forcing a name
    # files it under the wrong meaning. An unknown fact must name a specific field so the right question is asked.
    field: MissingField
    state: Literal["known", "unknown"]
    facts: list[FactReference] = Field(max_length=4)
    reason: str = Field(min_length=3, max_length=500)


class CaseAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    unit_id: str
    status: Literal["resolved", "missing_facts", "source_missing", "not_required"]
    rule_evidence: list[SourceReference] = Field(max_length=4)
    conditions: list[CaseCondition] = Field(max_length=4)
    reason: str = Field(min_length=3, max_length=600)


class ConditionSelection(EvidenceSelection):
    field: MissingField
    state: Literal["known", "unknown"]
    facts: list[FactReference] = Field(max_length=4)
    reason: str = Field(min_length=3, max_length=500)


class CaseSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    unit_id: str
    status: Literal["resolved", "missing_facts", "source_missing", "not_required"]
    rule_evidence: list[EvidenceSelection] = Field(max_length=4)
    conditions: list[ConditionSelection] = Field(max_length=4)
    reason: str = Field(min_length=3, max_length=600)


def resolved_assessments(checks: list[CaseSelection], state: dict) -> list[CaseAssessment]:
    choices = {c["label"]: c.get("quote_choices", source_quote_blocks(c["content"]))
               for c in state.get("context_chunks", [])}

    def source_ref(ref):
        value = ref.model_dump()
        index = value.pop("quote_index")
        rows = choices.get(value["label"], [])
        if not 1 <= index <= len(rows):
            raise ValueError(f"Invalid applicability source selection: {value['label']}/Q{index}")
        return {**value, "quote": rows[index - 1]}

    return [CaseAssessment.model_validate({**c.model_dump(),
        "rule_evidence": [source_ref(ref) for ref in c.rule_evidence],
        "conditions": [source_ref(ref) for ref in c.conditions]}) for c in checks]


def fact_sources(state: dict) -> dict[str, str]:
    decision = state.get("conversation_resolution") or {}
    related = {*decision.get("related_turn_ids", []),
               *decision.get("task", {}).get("root_turn_ids", []),
               *decision.get("task", {}).get("pending_request_turn_ids", [])}
    sources = {f"user:{state.get('current_turn_id', 'current')}": state["question"]}
    view = conversation_view(state)
    for request in view["requests"]:
        if request["turn_id"] in related:
            text = request["question"]
            for fact in view["facts"]:
                if fact["source_turn_id"] == request["turn_id"] and fact.get("superseded_by"):
                    text = text.replace(fact["quote"], "[Dữ kiện đã được sửa; dùng lượt xác nhận mới.]")
            sources[f"user:{request['turn_id']}"] = text
    for key, value in (state.get("company_context") or {}).items():
        if isinstance(value, (str, int, float)) and str(value).strip():
            sources[f"company:{key}"] = str(value)
    for product in state.get("selected_products", []):
        # Names/SKUs and ERP tax rates cannot prove processing, composition or statutory treatment.
        if product.get("description"):
            sources[f"erp:{product['id']}:description"] = product["description"]
    return sources


def validate_assessments(checks: list[CaseAssessment], state: dict) -> None:
    units = {u["unit_id"]: u for u in state.get("request_units", [])}
    if sorted(c.unit_id for c in checks) != sorted(units):
        raise ValueError("Assess applicability for every supplied unit_id exactly once")
    contexts = {c["label"]: c["content"] for c in state.get("context_chunks", [])}
    facts = fact_sources(state)
    for check in checks:
        # Every error names what it is about: the trace and the schema-repair prompt see only this message, and
        # live 28/10 repairs failed four times when it did not say which unit or condition was wrong.
        about = f" (unit_id={check.unit_id}, status={check.status}, conditions=" + ", ".join(
            f"{c.field}:{c.state}" for c in check.conditions) + ")"
        intent = units[check.unit_id].get("application_intent")
        if check.status == "not_required" and intent != "general_rule":
            raise ValueError("A concrete case requires an applicability decision, not not_required" + about)
        if check.status == "resolved" and not check.rule_evidence:
            raise ValueError("A resolved case requires real rule evidence" + about)
        unknown = [c for c in check.conditions if c.state == "unknown"]
        if (check.status == "missing_facts") != bool(unknown):
            raise ValueError("missing_facts requires an unknown decisive condition and resolved cannot hide unknown "
                             "facts: status and condition states must agree" + about)
        for ref in [*check.rule_evidence, *check.conditions]:
            if ref.label not in contexts or not quote_in_source(ref.quote, contexts[ref.label]):
                raise ValueError("Applicability conditions require an exact quote from a supplied source label"
                                 + about + f" label={ref.label}")
        for condition in check.conditions:
            # Name the condition in every error: the trace and the schema-repair prompt see only this message,
            # and live 28/10 four checker outputs failed with no way (for us or the model) to tell which one.
            where = f" (unit_id={check.unit_id}, field={condition.field}, state={condition.state})"
            if condition.state == "unknown" and condition.field == "details":
                raise ValueError("An unknown decisive fact must name a specific field, never details" + where)
            if condition.state == "known" and not condition.facts:
                raise ValueError("Known conditions require attributed fact evidence from FACT_SOURCES; "
                                 "a condition with no user/company fact is unknown" + where)
            if condition.state == "unknown" and condition.facts:
                raise ValueError("Unknown conditions cannot claim confirmed fact evidence" + where)
            for ref in condition.facts:
                if ref.source_id not in facts or not ref.quote.strip() or ref.quote not in facts[ref.source_id]:
                    raise ValueError("Condition facts must quote an allowed USER/company/ERP description source"
                                     + where + f" source_id={ref.source_id[:80]}")
                if condition.field in {"product_form", "product_composition", "purpose"} and ref.source_id.startswith(
                    "user:"
                ):
                    requests = conversation_view(state)["requests"]
                    request = next((r for r in requests if "user:" + r["turn_id"] == ref.source_id), {})
                    old_ids = {r["id"] for r in request.get("task", {}).get("entity_refs", [])
                               if r["kind"] == "product"}
                    current_ids = {p["id"] for p in state.get("selected_products", [])}
                    if old_ids and current_ids and old_ids != current_ids:
                        raise ValueError("Product attribute facts cannot migrate to a different product")
            if condition.state == "unknown" and condition.field in {"product", "business_type"}:
                if condition.field == "product" and state.get("selected_products"):
                    raise ValueError("Product identity is already known; ask the decisive attribute instead")


def bound_case_answer(state: dict):
    class CaseStatementAnswer(StatementAnswerResult):
        case_assessments: list[CaseSelection] = Field(min_length=1, max_length=4)

        @model_validator(mode="before")
        @classmethod
        def derive_decision(cls, value):
            # The decision follows from the conditions, so derive it instead of requiring the model to restate it,
            # and only in the safe direction: a condition the model itself marked unknown means ask for exactly
            # that field and publish nothing (CASE_ANSWER_STYLE). Live 28–29/10 "resolved" next to an unknown
            # condition failed schema repairs on two first turns. Runs before every other check.
            if not isinstance(value, dict) or not isinstance(value.get("case_assessments"), list):
                return value
            unknown, checks = [], []
            for check in value["case_assessments"]:
                if isinstance(check, dict):
                    fields = [c.get("field") for c in check.get("conditions") or []
                              if isinstance(c, dict) and c.get("state") == "unknown"]
                    unknown += [f for f in fields if isinstance(f, str) and f != "details"]
                    if fields and check.get("status") == "resolved":
                        check = {**check, "status": "missing_facts"}
                checks.append(check)
            value = {**value, "case_assessments": checks}
            if unknown and not value.get("insufficient_context") and (
                    not value.get("needs_clarification") or value.get("missing_field") not in unknown):
                value.update(needs_clarification=True, missing_field=unknown[0], statements=[], caveats=[])
            return value

        @model_validator(mode="after")
        def valid_case(self):
            assessments = resolved_assessments(self.case_assessments, state)
            validate_assessments(assessments, state)
            missing = [c for check in assessments for c in check.conditions if c.state == "unknown"]
            if missing and (not self.needs_clarification or self.missing_field not in {c.field for c in missing}):
                raise ValueError("Unknown decisive facts must ask one of those exact missing fields: "
                                 + ", ".join(sorted({c.field for c in missing}))
                                 + f" (needs_clarification={self.needs_clarification}, "
                                   f"missing_field={self.missing_field})")
            if self.needs_clarification and not missing:
                # Show what was assessed, so the repair can either add the unknown condition (field, its [C#]/[Q#]
                # rule quote, facts=[], status missing_facts) or answer instead (live 28/10 this repair failed blind).
                assessed = "; ".join(f"{check.unit_id} status={check.status}: " + (", ".join(
                    f"{c.field}:{c.state}" for c in check.conditions) or "no conditions") for check in assessments)
                raise ValueError("Clarification must identify its decisive source-grounded unknown condition; "
                                 f"missing_field={self.missing_field} has no unknown condition (assessed: {assessed})."
                                 " Either add that condition as unknown with its source quote and facts=[] and set "
                                 "status=missing_facts, or set needs_clarification=false and answer")
            if any(c.status == "source_missing" for c in self.case_assessments) and not self.insufficient_context:
                raise ValueError("source_missing must use insufficient_context, never a confident conclusion")
            return self
    return CaseStatementAnswer


def with_case_checks(base, state: dict):
    class CaseCheckedSupport(base):
        wire_field_order: ClassVar[tuple[str, ...]] = ("case_checks",)  # assess the case, then each claim
        case_checks: list[CaseSelection] = Field(min_length=1, max_length=4)

        @model_validator(mode="after")
        def valid_cases(self):
            validate_assessments(resolved_assessments(self.case_checks, state), state)
            return self

        def to_workflow_result(self):
            result = super().to_workflow_result()
            result.case_checks = [c.model_dump() for c in resolved_assessments(self.case_checks, state)]
            return result
    return CaseCheckedSupport


def case_context(state: dict, *, include_units: bool = True) -> str:
    units = "\nCASE_UNITS:\n" + json.dumps(state.get("request_units", []), ensure_ascii=False) if include_units else ""
    return units + (
        "\nFACT_SOURCES (dữ kiện, không phải nguồn luật; quote phải nguyên văn):\n"
        + json.dumps(fact_sources(state), ensure_ascii=False))


CASE_INSTRUCTIONS = """
ÁP DỤNG CHO TRƯỜNG HỢP CỤ THỂ:
Mỗi CASE_UNITS phải có một case_assessments (generator) hoặc case_checks (checker).
general_rule hỏi nguyên tắc/công thức/các trường hợp: not_required khi không cần
xác định mức cho một đối tượng cụ thể; trả đúng phần được hỏi, không hỏi thêm vô ích.
apply_to_case hỏi mức/nghĩa vụ/số tiền của chính hàng hoặc tình huống đang nói tới.
resolved chỉ khi nguồn và dữ kiện đã đủ xác định kết luận. Với mỗi điều kiện có thể
đổi kết quả, ghi conditions: field, known/unknown, label/quote_index chọn [Q#] trong [C#],
facts là source_id/quote từ FACT_SOURCES khi known. unknown phải facts=[] và giải
thích vì sao dữ kiện đó đổi kết quả trong reason. Không tự gán dạng/chế biến từ tên hàng.
Tên/SKU/thuế khai báo ERP không chứng minh hàng thô, đã chế biến hay được ưu đãi.
Câu 'mức X nếu không thuộc nhóm khác' CHƯA giải quyết apply_to_case khi chưa biết
hàng thuộc nhóm nào. Điều kiện/caveat không thay cho dữ kiện xác nhận. Khi thiếu
dữ kiện quyết định: missing_facts, hỏi đúng field; không chốt mức rồi thêm caveat.
Dữ kiện USER nêu dạng giả định (nếu X) là known cho chính câu hỏi giả định đó: trích X
làm facts và trả lời theo giả định; chỉ hỏi lại dữ kiện mà câu hỏi không nêu.
resolved cần rule_evidence có label/quote_index thật; backend tự lấy nguyên văn,
không trả field quote trong rule_evidence hay conditions. not_required vẫn phải trả đúng các
nhận định có nguồn. Thiếu nguồn: source_missing, không hỏi người dùng để bù thiếu luật.
Đọc cả nguồn giảm thuế/hiệu lực có liên quan trước khi chốt mức; nếu có quy định
giảm mức đang xét thì đối chiếu phạm vi, ngày và ngoại lệ. Không coi mức cơ bản là
mức thực áp dụng nếu còn chính sách điều chỉnh chưa được xét. Giữ riêng không
chịu thuế, thuế suất 0%, miễn thuế và không phải kê khai/tính nộp; không viện dẫn
điều về một khái niệm để chứng minh khái niệm khác. Mọi nhận định trong answer và
caveats đều phải đúng cả điều khoản được nêu bằng chữ, không chỉ có quote liên quan.
Không mở rộng sang công thức, hồ sơ hoặc thủ tục khi người dùng chỉ hỏi mức thuế.
Nếu nguồn có nhánh chưa chế biến/sơ chế và nhánh sản phẩm khác, cần biết dạng hàng
và mức chế biến thực tế; không mặc định sấy khô/đóng gói đã tạo sản phẩm khác.
Checker phải đánh giá lại độc lập, không sao chép quyết định của generator.
Viết gọn: mỗi reason một câu ngắn nêu vì sao điều kiện/kết luận đúng hoặc còn thiếu,
không chép lại nguyên văn nguồn hay câu hỏi; facts.quote là đoạn ngắn nhất trong
FACT_SOURCES chứa đúng dữ kiện đó (ví dụ con số kèm kỳ), không chép cả câu.
Khi cần hỏi làm rõ, needs_clarification=true, statements=[] và caveats=[]; backend
sẽ giữ quyết định hỏi dữ kiện, loại phần nháp khác và không công bố kết luận tạm.
"""
