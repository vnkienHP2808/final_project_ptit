"""Generation steps of the tax Q&A workflow."""

import hashlib
import json
import time
from datetime import date
from typing import Any

from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.domain.answer_requirements import format_requirements
from app.modules.tax_qa.domain.citations import (
    resolve_quote_selections,
    source_quote_blocks,
    source_quote_blocks_v2,
    source_quote_choices,
)
from app.modules.tax_qa.domain.clarification import CASE_ANSWER_STYLE, CASE_FIELD_GUIDE
from app.modules.tax_qa.domain.evidence import evidence_cards
from app.modules.tax_qa.domain.request_profiles import PROFILE_VERSION, normalize_request_types, request_contract
from app.modules.tax_qa.workflows.case_resolution import (
    CASE_INSTRUCTIONS,
    bound_case_answer,
    case_context,
    resolved_assessments,
)
from app.modules.tax_qa.workflows.cit_rate_answer import CITRateAnswerResult, is_cit_rate_question, render_cit_rate
from app.modules.tax_qa.workflows.nodes.common import (
    GENERATION_FAILED_ANSWER,
    conversation_context,
    format_context,
    format_history,
    format_request_company,
    response,
)
from app.modules.tax_qa.workflows.schemas import AnswerResult
from app.modules.tax_qa.workflows.state import TaxQAState
from app.modules.tax_qa.workflows.statement_answer import StatementAnswerResult, render_statement_answer
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError, LLMOutputError
from app.shared.tracing import TraceContext


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    gateway, settings = deps.gateway, deps.settings
    versions = deps.prompts or PromptVersions()

    async def generate(state: TaxQAState) -> dict[str, Any]:
        structured_rate = versions.answer == "v11" and is_cit_rate_question(state)
        answer_version = versions.answer if structured_rate or versions.answer != "v11" else "v7"
        if versions.answer in {"v12", "v13", "v14", "v15", "v16", "v17"}:
            if state.get("source_type") == "user_guide" or state.get("intent") == "system_action":
                answer_version = "v7"
            if trace is not None:
                trace.record(
                    "answer_profile",
                    time.perf_counter(),
                    prompt_version=PROFILE_VERSION,
                    output_excerpt=json.dumps(
                        {
                            "configured_answer": versions.answer,
                            "actual_answer": answer_version,
                            "request_types": normalize_request_types(state.get("request_types")),
                            "schema": ("StatementAnswerResult" if answer_version in {"v15", "v16", "v17"}
                                       else "AnswerResult"),
                            "attempt": state.get("retry_count", 0),
                            "question_sha256": hashlib.sha256(state["question"].encode("utf-8")).hexdigest(),
                        }
                    ),
                )
        feedback = ""
        if state.get("validation_error"):
            feedback = (
                f"\nCâu trả lời trước không hợp lệ: {state['validation_error']}. "
                "Hãy trả lời lại, chỉ dùng các nhãn đoạn có trong danh sách và chọn câu nguồn "
                "hỗ trợ trực tiếp kết luận theo hướng dẫn trích dẫn."
            )
            draft = state.get("answer") or {}
            previous = draft.get("cit_rate_draft") if structured_rate else None
            previous = previous or {key: draft.get(key) for key in ("answer", "citations", "caveats")}
            feedback += (
                "\nBẢN NHÁP CẦN SỬA (dữ liệu chưa được xác minh, không phải nguồn luật):\n"
                + json.dumps(previous, ensure_ascii=False)
                + "\nSửa đúng lỗi được nêu; giữ các ý còn phù hợp và phần giải thích đã có. "
                "Không coi phần không bị nêu lỗi là đã được chứng minh. "
                "Trả lại toàn bộ phản hồi đúng schema để hệ thống kiểm tra lại mọi nhận định."
            )
        contexts = state.get("context_chunks", [])
        if versions.rewrite in {"v17", "v18", "v19"}:
            quote_factory = source_quote_blocks_v2 if versions.rewrite == "v19" else source_quote_blocks
            contexts = [{**c, "quote_choices": quote_factory(c["content"])} for c in contexts]
        rendered_contexts = contexts
        if answer_version in {"v6", "v7", "v8", "v9", "v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17"}:
            rendered_contexts = [
                {**c, "content": "\n".join(f"[Q{i}] {s}" for i, s in enumerate(
                    c.get("quote_choices", source_quote_choices(c["content"])), 1))}
                for c in contexts
            ]
        system, user = render_prompt(
            "answer_with_citation",
            answer_version,
            company_context=format_request_company(state),
            context=format_context(rendered_contexts),
            question=state["question"],
            rewritten_query=state.get("rewritten_query") or state["question"],
            history=format_history(state.get("history", []), settings.history_max_turns),
            on_date=(state.get("on_date") or date.today()).isoformat(),
            feedback=feedback,
            answer_requirements=format_requirements(state.get("answer_requirements", [])),
            request_contract=request_contract(state.get("request_types")),
        )
        case_state = {**state, "context_chunks": contexts}
        if answer_version in {"v16", "v17"}:
            system += "\n" + (CASE_INSTRUCTIONS.replace("CASE_UNITS", "request_units trong ngữ cảnh")
                               if answer_version == "v17" else CASE_INSTRUCTIONS) + CASE_FIELD_GUIDE + CASE_ANSWER_STYLE
            user += case_context(case_state, include_units=answer_version != "v17")
        try:
            integrity_note = (
                "\nMột dòng công thức đã bị loại vì bản trích xuất mất dấu ngoặc nhóm phép tính. "
                "Không khôi phục dòng đó từ kiến thức/lịch sử; chỉ dùng phần nguồn còn được cung cấp. "
                "Trả lời phần phương pháp và dữ liệu đầu vào còn có căn cứ."
                if state.get("source_integrity_warnings") else ""
            )
            result = await gateway.structured_completion(
                "answer",
                system,
                user + conversation_context(state, compact=answer_version == "v17") + integrity_note,
                CITRateAnswerResult if structured_rate else (
                    bound_case_answer(case_state) if answer_version in {"v16", "v17"} else
                    StatementAnswerResult if answer_version == "v15" else AnswerResult
                ),
                trace=trace,
                node_name="generate_with_citation",
                prompt_version=answer_version,
            )
        except LLMOutputError:
            return {"answer": None, "response": response(state,
                answer="Chưa thể hoàn tất vì phản hồi của mô hình chưa đúng cấu trúc yêu cầu. "
                       "Hệ thống đã ghi nhận lỗi để kiểm tra.", status="error", error_code="answer_contract_invalid")}
        except LLMError:
            return {
                "answer": None,
                "response": response(
                    state, answer=GENERATION_FAILED_ANSWER, status="error", error_code="answer_unavailable"
                ),
            }
        if answer_version in {"v16", "v17"} and result.needs_clarification:
            # The source-grounded decision owns this state. Provisional prose
            # cannot escape alongside a question or trigger another paid repair.
            result = result.model_copy(update={"statements": [], "caveats": []})
        answer = (
            render_cit_rate(result, contexts)
            if structured_rate
            else (render_statement_answer(result, contexts) if answer_version in {"v15", "v16", "v17"}
                  else resolve_quote_selections(result.model_dump(), contexts))
        )
        if answer_version in {"v16", "v17"}:
            answer["case_assessments"] = [c.model_dump() for c in resolved_assessments(
                result.case_assessments, case_state)]
            if trace is not None:
                for check in answer["case_assessments"]:
                    trace.record("case_generation", time.perf_counter(), prompt_version="v1",
                                 output_excerpt=json.dumps(check, ensure_ascii=False))
        if trace is not None and state.get("conversation_resolution"):
            trace.record("conversation_answer_contract", time.perf_counter(), output_excerpt=json.dumps({
                "attempt": state.get("retry_count", 0), "needs_clarification": answer.get("needs_clarification"),
                "missing_field": answer.get("missing_field"),
                "insufficient_context": answer.get("insufficient_context"),
                "citations": len(answer.get("citations", [])), "request_types": state.get("request_types"),
            }))
        if trace is not None and "evidence_bindings" in answer:
            # The provider excerpt is truncated at 500 characters. Preserve each
            # item and its exact quote identities separately for offline replay.
            for card in evidence_cards(answer):
                trace.record("answer_evidence_binding", time.perf_counter(), output_excerpt=json.dumps({
                    "attempt": state.get("retry_count", 0), "surface": card["surface"],
                    "item_id": card["item_id"], "text": card["text"],
                    "citations": [{"citation_index": c["citation_index"], "label": c["label"],
                                   "quote_sha256": hashlib.sha256(c.get("quote", "").encode()).hexdigest()}
                                  for c in card["selected_quotes"]]}, ensure_ascii=False))
        if structured_rate and trace is not None:
            for part, statements in answer["cit_rate_sections"].items():
                trace.record(
                    "cit_rate_section",
                    time.perf_counter(),
                    prompt_version=answer_version,
                    output_excerpt=json.dumps(
                        {
                            "attempt": state.get("retry_count", 0),
                            "section": part,
                            "statements": len(statements),
                            "sha256": hashlib.sha256("\n".join(statements).encode("utf-8")).hexdigest(),
                        }
                    ),
                )
        return {"answer": answer}

    async def prepare_retry(state: TaxQAState) -> dict[str, Any]:
        pending = list(state.get("retrieval_repair_units", []))
        if state.get("request_units") and (
            (state.get("answer") or {}).get("insufficient_context")
            or not state.get("retrieval_relevance", {}).get("passed", True)
        ):
            pending = [u["unit_id"] for u in state["request_units"]]
        if trace is not None:
            trace.record("retry_strategy", time.perf_counter(), output_excerpt=json.dumps({
                "attempt": state.get("retry_count", 0) + 1,
                "strategy": "supplement_evidence" if pending and not state.get("retrieval_repair_count", 0)
                else "repair_answer", "unit_ids": pending}))
        return {"retry_count": state.get("retry_count", 0) + 1, "retrieval_repair_units": pending}

    return {"generate_with_citation": generate, "prepare_retry": prepare_retry}
