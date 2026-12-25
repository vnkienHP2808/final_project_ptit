"""Decision steps of the tax Q&A workflow."""

import json
import time
from typing import Any

from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.domain.answer_requirements import REQUIREMENT_LABELS
from app.modules.tax_qa.domain.applicability import business_type
from app.modules.tax_qa.domain.clarification import CLARIFICATION_ANSWER, asking, clarification_answer
from app.modules.tax_qa.domain.query import answered_product_field
from app.modules.tax_qa.workflows.case_resolution import grounded_clarification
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
from app.modules.tax_qa.workflows.nodes.software import asks_about_software, software_reply
from app.modules.tax_qa.workflows.per_part import no_source_caveats, unit_outcomes
from app.modules.tax_qa.workflows.request_coverage import answer_fingerprint
from app.modules.tax_qa.workflows.state import TaxQAState
from app.shared.tracing import TraceContext


def written_clarification(view: dict, context_chunks: list[dict]) -> tuple[str, dict]:
    """The why line and one line per option. An option's legal content is only its source sentence (and a rate
    taken from that sentence), so a question that reaches the user without the support checker states nothing
    unverified."""
    if not view["options"]:
        return CLARIFICATION_ANSWER, {}
    lines = [view["why"]] if view["why"] else []
    # Cases stated by one sentence share one line: live 30/10 a second line "xem câu trên" read as a cross-reference
    # to the previous answer, not to the line above it.
    by_source: dict[tuple[str, str], list[dict]] = {}
    for option in view["options"]:
        by_source.setdefault((option["label"], option["quote"]), []).append(option)
    for (label, quote), options in by_source.items():
        # The rate is read from the shared sentence, so it is the same for every case on the line.
        head = " / ".join(o["choice"] for o in options) + (f" → {options[0]['rate']}" if options[0]["rate"] else "")
        lines.append(f"- {head}: \"{quote}\" [{label}]")
    citations = resolve_citations({"citations": [{"label": o["label"], "quote": o["quote"]} for o in view["options"]]},
                                  context_chunks)  # resolve_citations drops the repeated source
    return "\n".join(lines), {"citations": citations, "clarification_options": [
        {"choice": o["choice"], "rate": o["rate"], "label": o["label"]} for o in view["options"]]}


def grounded_question(ground: dict, context_chunks: list[dict]) -> tuple[str, str, dict]:
    """Question, answer text and citation of the source-grounded fallback (see grounded_clarification)."""
    question = (f"Với nội dung \"{ground['request']}\", trường hợp của anh/chị có thuộc điều kiện nêu ở"
                f" [{ground['label']}] dưới đây không?")
    text = f"Cách áp dụng phụ thuộc vào điều kiện sau: \"{ground['quote']}\" [{ground['label']}]"
    return question, text, {"citations": resolve_citations(
        {"citations": [{"label": ground["label"], "quote": ground["quote"]}]}, context_chunks)}


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings
    contextual = (deps.prompts or PromptVersions()).answer in {"v18", "v19"}
    per_part = (deps.prompts or PromptVersions()).answer == "v19"

    def follow_up_question(state: TaxQAState, answer: dict, caveats: list[str]) -> dict[str, Any]:
        """The turn's one question, for the first part still missing a fact (spec §3). It travels beside the
        answered parts; other parts missing a fact are told they are asked next. Appends to caveats."""
        field = answer["pending_field"]
        context = state.get("context_chunks", [])
        checks = answer.get("case_checks") or answer.get("case_assessments") or []
        asked, extra = asking(field), {}
        view = answer.get("clarification_view")
        if view and view["field"] == field:
            # Only the options' structure and sources: the why/option lines would read as a second answer.
            _, extra = written_clarification(view, context)
            asked = {**asked, "clarification": view["question"]}
        else:
            ground = grounded_clarification({**answer, "case_assessments": checks}, field, state)
            if ground:
                question, text, extra = grounded_question(ground, context)
                asked = {**asked, "clarification": question}
                caveats.append(text)  # the question points to this source sentence
            if trace is not None:
                trace.record("clarification_fallback_grounded" if ground else "clarification_fallback_template",
                             time.perf_counter(), output_excerpt=json.dumps({"field": field}))
        asks = [c for c in checks if c["status"] == "missing_facts"]

        def waits_for_this_field(check: dict) -> bool:
            return any(k.get("state") == "unknown" and k.get("field") == field for k in check.get("conditions", []))

        first = next((c for c in asks if waits_for_this_field(c)), asks[0] if asks else None)
        quotes = {u["unit_id"]: " ".join(u.get("request_quote", "").split()) for u in state.get("request_units", [])}
        for check in asks:
            # A part waiting for the very fact asked now is answered by this question, not "asked later" (live 30/10
            # 048: the asked form of the new store was announced as a later question for the part it decides).
            if check is not first and not waits_for_this_field(check):
                caveats.append(f"Phần \"{quotes.get(check['unit_id'], '')}\" cần thêm thông tin; em sẽ hỏi tiếp sau.")
        return {**extra, **asked}

    async def escalation_check(state: TaxQAState) -> dict[str, Any]:
        answer = state.get("answer") or {}
        if (per_part and answer.get("pending_field") and not answer.get("needs_clarification")
                and not answer.get("insufficient_context") and not str(answer.get("answer", "")).strip()):
            # Spec §3: no claim left while a part waits for a fact ⇒ that part's question, as in v18.
            answer = {**answer, "needs_clarification": True, "missing_field": answer["pending_field"],
                      "case_assessments": answer.get("case_checks") or answer.get("case_assessments") or [],
                      "citations": [], "caveats": []}
        if answer.get("needs_clarification") and (
            answer.get("missing_field") == "details"
            or answered_product_field(state, answer.get("missing_field"))
            or (answer.get("missing_field") == "business_type" and business_type(state) is not None)
        ):
            answer = without_basis(answer)
        confidence = float(answer.get("confidence", 0.0))
        system_caveats = list(answer.get("system_caveats", []))
        if answer.get("needs_clarification"):
            asked = asking(answer.get("missing_field") or "details")
            text, extra = clarification_answer(answer.get("missing_field")), {}
            view = answer.get("clarification_view")
            field = asked["clarification_field"]
            if view and view["field"] == field:
                text, extra = written_clarification(view, state.get("context_chunks", []))
                asked = {**asked, "clarification": view["question"]}
            elif contextual:
                # No question was written or it failed its checks. Ask about the unknown condition's own source
                # sentence; the field's template is the last resort (value fields, or no condition quote).
                # Both are counted in evaluation (spec 3.6).
                ground = grounded_clarification(answer, field, state)
                if ground:
                    question, text, extra = grounded_question(ground, state.get("context_chunks", []))
                    asked = {**asked, "clarification": question}
                if trace is not None:
                    trace.record("clarification_fallback_grounded" if ground else "clarification_fallback_template",
                                 time.perf_counter(), output_excerpt=json.dumps({"field": field}))
            return {
                "needs_expert": False,
                "clarification": asked["clarification"],
                "response": response(
                    state,
                    answer=text,
                    confidence=min(confidence, INSUFFICIENT_CONFIDENCE_CAP),
                    **asked,
                    **extra,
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
        if insufficient and asks_about_software(state) and not answer.get("force_expert"):
            return await software_reply(deps, trace, state)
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
            spoken_for = set()
            if per_part and state.get("request_units"):
                # A part that asks has the turn's question (or an "ask later" line); a part without a source has
                # its own no-source line. Listing them again as "missing" named parts already spoken for (30/10
                # 047, 048).
                outcomes = unit_outcomes(answer.get("case_checks") or answer.get("case_assessments") or [],
                                         (answer.get("evidence_bindings") or {}).get("claim_units"))
                spoken_for = {c["request_quote"] for c in report.get("request_checks", [])
                              if outcomes.get(c.get("unit_id")) in {"asks", "no_source", "partial"}}
            for key, prefix in (
                ("missing_requests", "Phần trả lời còn thiếu"),
                ("unavailable_requests", "Chưa đủ nguồn để trả lời phần"),
            ):
                if parts := [p for p in report.get(key, []) if p not in spoken_for]:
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
            if per_part and state.get("request_units"):
                checks = answer.get("case_checks") or answer.get("case_assessments") or []
                caveats.extend(c for c in no_source_caveats(answer, checks, state["request_units"])
                               if c not in caveats)
            if state.get("intent") == "system_action":
                needs_expert = False
            else:
                needs_expert = confidence < settings.escalation_confidence or is_risky(state["question"])
        citations = [] if insufficient else resolve_citations(answer, state.get("context_chunks", []))
        extra: dict[str, Any] = {}
        if per_part and not insufficient and answer.get("pending_field"):
            extra = follow_up_question(state, answer, caveats)
            citations = [*citations, *(c for c in extra.pop("citations", []) if c not in citations)]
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
                **extra,
            ),
        }

    return {"escalation_check": escalation_check}
