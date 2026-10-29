"""Decision steps of the tax Q&A workflow."""

from typing import Any

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.answer_requirements import REQUIREMENT_LABELS
from app.modules.tax_qa.domain.applicability import business_type
from app.modules.tax_qa.domain.clarification import clarification_answer, clarification_for
from app.modules.tax_qa.domain.query import answered_product_field
from app.modules.tax_qa.workflows.cit_rate_answer import PART_LABELS, section_coverage
from app.modules.tax_qa.workflows.nodes.common import (
    CAVEATS_DROPPED_CAVEAT,
    INSUFFICIENT_CONFIDENCE_CAP,
    NO_BASIS_ANSWER,
    OMITTED_EXCEPTION_CAVEAT,
    SUPPORT_UNCHECKED_CAVEAT,
    is_risky,
    resolve_citations,
    response,
    without_basis,
)
from app.modules.tax_qa.workflows.request_coverage import answer_fingerprint
from app.modules.tax_qa.workflows.state import TaxQAState
from app.shared.tracing import TraceContext


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings

    async def escalation_check(state: TaxQAState) -> dict[str, Any]:
        answer = state.get("answer") or {}
        if answer.get("needs_clarification") and (
            answer.get("missing_field") == "details"
            or answered_product_field(state, answer.get("missing_field"))
            or (answer.get("missing_field") == "business_type" and business_type(state) is not None)
        ):
            answer = without_basis(answer)
        confidence = float(answer.get("confidence", 0.0))
        question = clarification_for(answer.get("missing_field"))
        system_caveats = list(answer.get("system_caveats", []))
        if answer.get("needs_clarification"):
            return {
                "needs_expert": False,
                "clarification": question,
                "response": response(
                    state,
                    answer=clarification_answer(answer.get("missing_field")),
                    confidence=min(confidence, INSUFFICIENT_CONFIDENCE_CAP),
                    clarification=question,
                    caveats=system_caveats,
                    status="needs_clarification",
                ),
            }
        insufficient = bool(answer.get("insufficient_context"))
        if insufficient and (state.get("citation_check") or {}).get("support_contract_error"):
            return {
                "needs_expert": False,
                "response": response(
                    state,
                    answer="Chưa thể hoàn tất do bước kiểm chứng phản hồi gặp lỗi kỹ thuật. Vui lòng thử lại sau.",
                    status="error",
                    error_code="verification_unavailable",
                ),
            }
        below_bar = settings.escalation_confidence - 0.01
        if insufficient:
            # Code-made statement only: the model's text and caveats are not verified and are not shown.
            text = answer["answer"] if answer.get("force_expert") else NO_BASIS_ANSWER
            caveats = system_caveats
            confidence = min(confidence, INSUFFICIENT_CONFIDENCE_CAP)
            needs_expert = bool(answer.get("force_expert"))
        else:
            text = answer.get("answer", "")
            caveats = [*answer.get("caveats", []), *system_caveats]
            report = state.get("citation_check") or {}
            if (state.get("request_units") and report.get("request_coverage_answer_sha256")
                    != answer_fingerprint(answer)):
                report = {**report, "request_coverage_checked": False, "request_coverage_stale": True}
                state = {**state, "citation_check": report}
            if state.get("request_parts") and (
                not report.get("request_coverage_checked") or report.get("claims_failed", 0)
            ):
                caveats.append("Chưa xác minh đầy đủ các phần yêu cầu sau khi kiểm tra nguồn: "
                               + "; ".join(state["request_parts"]) + ".")
                confidence = min(confidence, below_bar)
            for key, prefix in (
                ("missing_requests", "Phần trả lời còn thiếu"),
                ("unavailable_requests", "Chưa đủ nguồn để trả lời phần"),
            ):
                if parts := report.get(key):
                    caveats.append(f"{prefix}: {'; '.join(parts)}.")
                    confidence = min(confidence, below_bar)
            coverage = section_coverage(answer)
            if coverage:
                # Completeness is separate from legal support. Do not turn a
                # missing explanatory section into a missing-corpus verdict.
                report = {**report, **coverage}
                state = {**state, "citation_check": report}
                if coverage["missing_sections"]:
                    detail = "; ".join(PART_LABELS[p] for p in coverage["missing_sections"])
                    caveats.append(f"Phần trả lời chưa trình bày đủ: {detail}.")
            missing_parts = report.get("missing_answer_parts", [])
            unavailable_parts = report.get("unavailable_answer_parts", [])
            if missing_parts or unavailable_parts:
                parts = list(dict.fromkeys([*missing_parts, *unavailable_parts]))
                detail = "; ".join(REQUIREMENT_LABELS[p] for p in parts)
                caveats.append(f"Phần giải thích còn thiếu hoặc chưa đủ nguồn để xác minh: {detail}")
                confidence = min(confidence, below_bar)
            elif state.get("answer_requirements") and not report.get("completeness_checked"):
                caveats.append("Chưa kiểm tra được độ đầy đủ của các ý cần giải thích trong câu trả lời.")
                confidence = min(confidence, below_bar)
            if state.get("support_unchecked"):
                caveats.append(SUPPORT_UNCHECKED_CAVEAT)
                confidence = min(confidence, below_bar)  # below the bar: an expert looks
            if state.get("caveats_removed"):
                caveats.append(CAVEATS_DROPPED_CAVEAT)
                confidence = min(confidence, below_bar)
            for omitted in state.get("omitted_exceptions", []):
                caveats.append(OMITTED_EXCEPTION_CAVEAT.format(text=omitted))
                confidence = min(confidence, below_bar)
            if state.get("intent") == "system_action":
                needs_expert = False
            else:
                needs_expert = confidence < settings.escalation_confidence or is_risky(state["question"])
        citations = [] if insufficient else resolve_citations(answer, state.get("context_chunks", []))
        return {
            "needs_expert": needs_expert,
            "response": response(
                state,
                answer=text,
                citations=citations,
                confidence=confidence,
                needs_expert=needs_expert,
                caveats=caveats,
                status="insufficient_evidence" if insufficient else "answered",
            ),
        }

    return {"escalation_check": escalation_check}
