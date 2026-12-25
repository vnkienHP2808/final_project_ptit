"""Understanding steps of the tax Q&A workflow."""

import json
import time
from datetime import date
from typing import Any

from app import tax_codes
from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps, rewrite_logic
from app.modules.tax_qa.domain.applicability import business_type
from app.modules.tax_qa.domain.attachments import INTENT_FILE_RULE, attachment_preview
from app.modules.tax_qa.domain.clarification import (
    FACT_FIELD_GUIDE,
    asked_field,
    asking,
    clarification_answer,
    justified_field,
)
from app.modules.tax_qa.domain.conversation_memory import cancellation_answer, prompt_memory, resolve_conversation
from app.modules.tax_qa.domain.legal_query import LEGAL_QUERY_RULE, LEGAL_QUERY_VERSION
from app.modules.tax_qa.domain.query import (
    clean_rewrite,
    focused_request,
    introduces_entity,
    is_clarification_reply,
    pending_question,
    request_sources,
)
from app.modules.tax_qa.domain.request_profiles import (
    PROFILE_VERSION,
    normalize_request_types,
    select_referenced_outputs,
    select_request_outputs,
)
from app.modules.tax_qa.domain.task_context import TASK_CONTEXT_INSTRUCTIONS
from app.modules.tax_qa.domain.temporal import ISO_DAY, LOCAL_DAY, resolve_question_date
from app.modules.tax_qa.workflows.conversation_rewrite import bound_conversation_schema
from app.modules.tax_qa.workflows.nodes.common import (
    INSUFFICIENT_CONFIDENCE_CAP,
    NO_BASIS_ANSWER,
    OUT_OF_SCOPE_ANSWER,
    UNLISTED_TAX_ANSWER,
    format_context,
    format_history,
    format_request_company,
    response,
)
from app.modules.tax_qa.workflows.nodes.software import asks_about_software, software_reply
from app.modules.tax_qa.workflows.request_units import bound_unit_schema, resolved_units, unit_sources
from app.modules.tax_qa.workflows.schemas import (
    ClarificationResult,
    ExplanationRewriteResult,
    GoalAwareRewriteResult,
    IntentResult,
    MissingInfoResult,
    ReferencedRewriteResult,
    RequestAwareRewriteResult,
    RewriteResult,
)
from app.modules.tax_qa.workflows.state import TaxQAState
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError, LLMOutputError
from app.shared.tracing import TraceContext


def rewrite_prompt(state: dict, settings, version: str) -> tuple[str, str, dict]:
    """Use the same active request and source IDs in runtime and classifier evaluation."""
    logic = rewrite_logic(version)  # v20 follows v19's code paths
    focus = (
        focused_request(state, segment=logic in {"v13", "v14", "v15", "v16", "v17", "v18", "v19"})
        if logic in {"v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19"}
        else {
            "question": state["question"],
            "sources": request_sources(state) if logic == "v11" else [],
            "context_mode": "current_request",
            "clarification_field": None,
            "preserve_pending_query": False,
        }
    )
    system, user = render_prompt(
        "query_rewrite",
        version,
        tax_type=state.get("tax_type") or "(chưa xác định)",
        company_context=format_request_company(state),
        history=format_history(state.get("history", []), settings.history_max_turns),
        question=focus["question"],
        latest_question=state["question"],
        context_mode=focus["context_mode"],
        clarification_field=focus["clarification_field"] or "(không có)",
        request_sources=json.dumps(focus["sources"], ensure_ascii=False),
        current_turn_id=state.get("current_turn_id", "current"),
        conversation_memory=json.dumps(prompt_memory(state), ensure_ascii=False),
        unit_sources=json.dumps(unit_sources(state), ensure_ascii=False) if logic in {"v17", "v18", "v19"} else "[]",
    )
    if logic in {"v16", "v17", "v18", "v19"}:
        system += "\n" + TASK_CONTEXT_INSTRUCTIONS + FACT_FIELD_GUIDE
    return system, user, focus


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    gateway, settings = deps.gateway, deps.settings
    versions = deps.prompts or PromptVersions()
    rewrite_v = rewrite_logic(versions.rewrite)  # v20 follows v19's code paths

    async def classify_intent(state: TaxQAState) -> dict[str, Any]:
        system, user = render_prompt(
            "intent_classify",
            versions.intent,
            history=format_history(state.get("history", []), settings.history_max_turns),
            question=state["question"],
        )
        if state.get("attached_files"):  # spec 2026-11-30-chat-file-attachments §4.1
            system += INTENT_FILE_RULE
            user += attachment_preview(state)
        try:
            result: IntentResult = await gateway.structured_completion(
                "intent",
                system,
                user,
                IntentResult,
                trace=trace,
                node_name="classify_intent",
                prompt_version=versions.intent,
            )
            intent, tax_type = result.intent, result.tax_type
        except LLMError:
            return {
                "response": response(
                    state,
                    answer="Hiện mình chưa xác định được yêu cầu do dịch vụ phân luồng gặp sự cố. Bạn thử lại sau nhé.",
                    status="error",
                    error_code="router_unavailable",
                )
            }
        if intent in {"tax_question", "accounting_question"} and tax_type is None:
            # A question about one tax keeps that tax's filter even when it was labelled accounting.
            guessed = tax_codes.question_code(tax_codes.guess_codes(state["question"].lower()))
            tax_type = guessed if guessed in tax_codes.TAXES else None
        return {
            "intent": intent,
            "tax_type": tax_type if intent in {"tax_question", "accounting_question"} else None,
            "source_type": "user_guide" if intent == "system_action" else "legal",
        }

    async def out_of_scope(state: TaxQAState) -> dict[str, Any]:
        answer = UNLISTED_TAX_ANSWER if state.get("tax_type") == "OTHER" else OUT_OF_SCOPE_ANSWER
        return {"response": response(state, answer=answer, confidence=1.0, status="out_of_scope")}

    async def resolve_date(state: TaxQAState) -> dict[str, Any]:
        if state.get("source_type") == "user_guide":
            return {}
        asked = state.get("on_date") if state.get("date_supplied") else date.today()
        on_date, confirm = resolve_question_date(
            state["question"], state.get("on_date") if state.get("date_supplied") else None, date.today()
        )
        if confirm:
            return {
                "on_date": on_date,
                "response": response(
                    state,
                    answer="Cần xác nhận ngày áp dụng để tra cứu đúng căn cứ pháp lý.",
                    **asking("application_date"),
                    status="needs_clarification",
                ),
            }
        moved = on_date != asked
        return {"on_date": on_date, "date_supplied": bool(state.get("date_supplied") or moved or
                ISO_DAY.search(state["question"]) or LOCAL_DAY.search(state["question"])),
                **({"date_asked": asked} if moved else {})}

    async def rewrite_query(state: TaxQAState) -> dict[str, Any]:
        system, user, focus = rewrite_prompt(state, settings, versions.rewrite)
        legal_query = settings.tax_qa_rewrite_legal_query and rewrite_v == "v19"
        if legal_query:
            system += LEGAL_QUERY_RULE
        user += attachment_preview(state)  # empty without files: the prompt of a turn without files is unchanged
        sources = focus["sources"]

        def selection(result=None, failure=None):
            if rewrite_v not in {"v9", "v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19"}:
                return {}
            details = {}
            if rewrite_v in {"v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19"}:
                details = select_referenced_outputs(
                    [item.model_dump() for item in getattr(result, "requested_outputs", [])], sources
                )
                if failure:
                    details["classification_status"] = failure
                if rewrite_v in {"v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19"}:
                    details.update(context_mode=focus["context_mode"], clarification_field=focus["clarification_field"])
                types = details["request_types"]
            elif rewrite_v == "v10":
                details = select_request_outputs(
                    [item.model_dump() for item in getattr(result, "requested_outputs", [])], pending_question(state)
                )
                types = details["request_types"]
            else:
                types = normalize_request_types(getattr(result, "request_types", None))
            if state.get("source_type") == "user_guide":
                types = ["general"]
                if details:
                    details["request_types"] = types
                    if rewrite_v in {"v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19"}:
                        details["classification_status"] = "bypassed"
            if trace is not None:
                trace.record(
                    "request_profile_selection",
                    time.perf_counter(),
                    prompt_version=PROFILE_VERSION,
                    output_excerpt=json.dumps(
                        {
                            "request_types": types,
                            "selected_by": "rewrite" if result is not None else "fallback",
                            "rewrite_version": versions.rewrite,
                            **details,
                        }
                    ),
                )
            return {
                "request_types": types,
                "requested_outputs": details.get("requested_outputs", []),
                **(
                    {"request_classification_status": details["classification_status"]}
                    if rewrite_v in {"v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19"}
                    else {}
                ),
            }

        try:
            result: RewriteResult = await gateway.structured_completion(
                "rewrite",
                system,
                user,
                bound_unit_schema(state, case_resolution=rewrite_v in {"v18", "v19"},
                                  normalize_search_metadata=rewrite_v == "v19", legal_query=legal_query)
                if rewrite_v in {"v17", "v18", "v19"} else
                bound_conversation_schema(state) if rewrite_v == "v16" else ReferencedRewriteResult
                if rewrite_v in {"v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19"}
                else (
                    GoalAwareRewriteResult
                    if rewrite_v == "v10"
                    else (
                        RequestAwareRewriteResult
                        if rewrite_v == "v9"
                        else (ExplanationRewriteResult if rewrite_v == "v8" else RewriteResult)
                    )
                ),
                trace=trace,
                node_name="rewrite_query",
                prompt_version=f"{versions.rewrite}+{LEGAL_QUERY_VERSION}" if legal_query else versions.rewrite,
            )
            selected = selection(result)
            if trace is not None:
                for adjustment in getattr(result, "_keyword_adjustments", []):
                    trace.record("rewrite_keyword_normalization", time.perf_counter(), prompt_version="v1",
                                 output_excerpt=json.dumps(adjustment))
            if rewrite_v in {"v16", "v17", "v18", "v19"}:
                resolved = resolve_conversation(state, result.conversation.model_dump())
                units = resolved_units(result, state) if rewrite_v in {"v17", "v18", "v19"} else []
                if rewrite_v in {"v18", "v19"}:
                    outputs = selected.get("requested_outputs", [])
                    for unit in units:
                        unit["requested_kinds"] = list(dict.fromkeys(o["kind"] for o in outputs
                            if len(units) == 1 or o.get("evidence", "") == unit["request_quote"]))
                selected.update(conversation_resolution=resolved, memory_chunk_ids=resolved["memory_chunk_ids"],
                                tax_type=resolved["tax_type"], request_parts=(
                                    [u["request_quote"] for u in units] if units else result.request_parts))
                if units:
                    selected["request_units"] = units
                    if trace is not None:
                        for unit in units:
                            trace.record("request_unit", time.perf_counter(),
                                         output_excerpt=json.dumps(unit, ensure_ascii=False))
                if resolved["inherited_date"] and not state.get("date_supplied"):
                    selected["on_date"] = date.fromisoformat(resolved["inherited_date"])
                if trace is not None:
                    trace.record("conversation_resolution", time.perf_counter(), output_excerpt=json.dumps({
                        "mode": resolved["mode"], "related_turn_ids": resolved["related_turn_ids"],
                        "facts_selected": len(resolved["active_facts"]),
                        "evidence_candidates": len(resolved["memory_chunk_ids"]),
                        "tax_type": resolved["tax_type"], "inherited_date": resolved["inherited_date"],
                        "ignored_fact_ids": resolved.get("ignored_fact_ids", []),
                        "ignored_facts": resolved.get("ignored_facts", []),
                        "ignored_date_from": resolved.get("ignored_date_from"),
                    }))
                    for fact in resolved["active_facts"]:
                        trace.record("conversation_fact", time.perf_counter(), output_excerpt=json.dumps({
                            "id": fact["fact_id"], "source_turn_id": fact["source_turn_id"], "field": fact["field"],
                            "period": fact["period"], "assertion": fact["assertion"], "quote": fact["quote"][:140],
                        }, ensure_ascii=False))
                if resolved["mode"] == "cancel":
                    # Nothing to look up: confirm what was dropped and stop, as a cancel pattern does.
                    return {**selected, "response": response(state, confidence=1.0,
                        answer=cancellation_answer(state, resolved["cancelled_turn_ids"]),
                        citation_check={"mode": "cancel", "cancelled_turn_ids": resolved["cancelled_turn_ids"]})}
                if resolved["mode"] == "ambiguous":
                    if asks_about_software(state):  # live 25/12: "Xóa bớt bản ghi được không" was asked back
                        return {**selected, **await software_reply(deps, trace, state)}
                    return {**selected, "response": response(state, status="needs_clarification",
                        answer="Mình cần xác nhận nội dung anh/chị muốn hỏi tiếp.",
                        clarification="Anh/chị đang muốn hỏi tiếp về vấn đề nào trong cuộc trao đổi?")}
            if rewrite_v in {
                "v3",
                "v4",
                "v5",
                "v6",
                "v7",
                "v8",
                "v9",
                "v10",
                "v11",
                "v12",
                "v13",
                "v14", "v15", "v16", "v17", "v18", "v19",
            } and introduces_entity(state, result.query, result.keywords):
                return {**selected, "rewritten_query": pending_question(state), "keywords": []}
            if rewrite_v in {
                "v3", "v4", "v5", "v6", "v7", "v8", "v9", "v10", "v11", "v12", "v13", "v14",
                "v15", "v16", "v17", "v18", "v19"
            }:
                query, keywords = clean_rewrite(result.query, result.keywords)
                if (rewrite_v in {"v16", "v17", "v18", "v19"}
                        and selected["conversation_resolution"]["mode"] != "new_topic"):
                    names = {"CIT": "thuế thu nhập doanh nghiệp", "VAT": "thuế giá trị gia tăng",
                             "PIT": "thuế thu nhập cá nhân", "INVOICE": "hóa đơn"}
                    code = selected.get("tax_type")
                    if code in names and code not in tax_codes.guess_codes(query.lower()):
                        query = f"{names[code]}: {query}"
                if focus["preserve_pending_query"]:
                    query, _ = clean_rewrite(focus["question"], [])
                update = {
                    **selected,
                    "rewritten_query": query.strip() or pending_question(state),
                    "keywords": keywords[:5],
                }
                if rewrite_v == "v8" and result.answer_requirements:
                    update["answer_requirements"] = list(dict.fromkeys(result.answer_requirements))
                if rewrite_v in {"v5", "v6", "v7", "v8", "v9", "v10", "v11", "v12", "v13", "v14",
                                        "v15", "v16", "v17", "v18", "v19"}:
                    additional = []
                    for candidate in result.search_queries:
                        if introduces_entity(state, candidate, []):
                            continue
                        candidate, _ = clean_rewrite(candidate[:1000], [])
                        if candidate and candidate != update["rewritten_query"] and candidate not in additional:
                            additional.append(candidate)
                    if additional:
                        update["search_queries"] = additional[:2]
                return update
            return {"rewritten_query": result.query.strip() or pending_question(state), "keywords": result.keywords[:5]}
        except LLMError as exc:
            failure = "schema_error" if isinstance(exc, LLMOutputError) else "provider_error"
            if rewrite_v in {"v16", "v17", "v18", "v19"}:
                return {**selection(failure=failure), "response": response(state, status="error",
                    error_code="context_resolution_unavailable",
                    answer="Hiện chưa thể xác định đầy đủ ngữ cảnh câu hỏi. Anh/chị vui lòng thử lại sau.")}
            return {**selection(failure=failure), "rewritten_query": pending_question(state), "keywords": []}

    async def clarify(state: TaxQAState) -> dict[str, Any]:
        if asks_about_software(state):  # a missing business fact is not what a software question lacks
            return await software_reply(deps, trace, state)
        snippets = "\n".join(
            f"- {c.document_number} {c.structure_path}: {c.content[:150]}" for c in state.get("candidates", [])[:3]
        )
        system, user = render_prompt(
            "clarify_question", versions.clarify, question=state["question"], snippets=snippets or "(không có)"
        )
        try:
            result: ClarificationResult = await gateway.structured_completion(
                "clarify",
                system,
                user,
                ClarificationResult,
                trace=trace,
                node_name="ask_clarification",
                prompt_version=versions.clarify,
            )
            field = result.missing_field
            already_known = (field == "business_type" and business_type(state) is not None) or (
                field == "industry" and bool((state.get("company_context") or {}).get("industry"))
            )
            asked = {} if field == "details" or already_known else asking(field)
        except LLMError:
            asked = {}
        return {
            "clarification": asked.get("clarification"),
            "response": response(state, answer=NO_BASIS_ANSWER, **asked, status="insufficient_evidence"),
        }

    async def check_missing(state: TaxQAState) -> dict[str, Any]:
        """Before answering: does a fact the user has not given change the conclusion? Then ask, do not guess."""
        if versions.answer in {"v16", "v17", "v18", "v19"}:
            return {}  # The generation case contract checks decisive facts against their sources.
        if is_clarification_reply(state):
            # A second independent precheck must not replace a pending field
            # with another question. Generation/verification still check all facts.
            return {}
        if (
            not settings.detect_missing_info
            or state.get("source_type", "legal") != "legal"
            or state.get("intent") not in {"tax_question", "accounting_question"}
        ):
            return {}
        system, user = render_prompt(
            "missing_info",
            versions.missing_info,
            on_date=(state.get("on_date") or date.today()).isoformat(),
            company_context=format_request_company(state),
            history=format_history(state.get("history", []), settings.history_max_turns),
            context=format_context(state.get("context_chunks", [])),
            question=state["question"],
        )
        try:
            result: MissingInfoResult = await gateway.structured_completion(
                "missing_info",
                system,
                user,
                MissingInfoResult,
                trace=trace,
                node_name="check_missing",
                prompt_version=versions.missing_info,
            )
        except LLMError:
            return {"missing_check_error": True}  # fail open: the answer step still runs all its own checks
        labels = {c["label"] for c in state.get("context_chunks", [])}
        field = justified_field(
            result.needs_clarification,
            result.missing_field,
            result.label,
            result.branches,
            labels,
            result.conclusion_changes,
        )
        if field is None:
            return {}
        if field == "business_type" and business_type(state) is not None:
            return {}
        if any(asked_field(m) == field for m in state.get("history", [])[-4:] if m.get("role") == "assistant"):
            # Do not repeat the precheck. The grounded generator and verification
            # still decide whether the reply resolves the source condition.
            return {}
        asked = asking(field)
        return {
            "needs_expert": False,
            "clarification": asked["clarification"],
            "response": response(
                state,
                answer=clarification_answer(field),
                confidence=INSUFFICIENT_CONFIDENCE_CAP,
                **asked,
                status="needs_clarification",
            ),
        }

    return {
        "classify_intent": classify_intent,
        "out_of_scope": out_of_scope,
        "resolve_date": resolve_date,
        "rewrite_query": rewrite_query,
        "ask_clarification": clarify,
        "check_missing": check_missing,
    }
