"""Compose node groups and snapshot prompt versions for each workflow run."""

from dataclasses import replace

from app.config import Settings, get_settings
from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.workflows import conversation
from app.modules.tax_qa.workflows.nodes import (
    agent,
    business_data,
    case_planning,
    cit_calculation,
    decision,
    generation,
    period_tax,
    retrieval,
    task_context,
    understanding,
    vat_rules,
    verification,
)
from app.modules.tax_qa.workflows.nodes.common import (
    ACCOUNTING_HINTS,
    ANSWER_PROMPT_VERSION,
    CAVEATS_DROPPED_CAVEAT,
    CLARIFY_PROMPT_VERSION,
    CONVERSATION_PROMPT_VERSION,
    DEFAULT_CLARIFICATION,
    GENERATION_FAILED_ANSWER,
    INSUFFICIENT_CONFIDENCE_CAP,
    INTENT_PROMPT_VERSION,
    LABEL_REF,
    MISSING_INFO_PROMPT_VERSION,
    NEED_INFO_ANSWER,
    NO_BASIS_ANSWER,
    NO_GUIDE_ANSWER,
    NO_VERIFIED_BASIS_ANSWER,
    OMITTED_EXCEPTION_CAVEAT,
    ONLY_VERIFIED_CAVEAT,
    OUT_OF_SCOPE_ANSWER,
    PROMPT_VERSION,
    RETRIEVAL_FAILED_ANSWER,
    REWRITE_PROMPT_VERSION,
    RISK_KEYWORDS,
    SUPPORT_PROMPT_VERSION,
    SUPPORT_UNCHECKED_CAVEAT,
    SYSTEM_ACTION_HINTS,
    TAX_HINTS,
    UNLISTED_TAX_ANSWER,
    UNVERIFIED_CAVEAT,
    format_company,
    format_context,
    format_history,
    heuristic_intent,
    is_risky,
    resolve_citations,
    response,
    without_basis,
)
from app.shared.errors import JevUnavailableError
from app.shared.tracing import TraceContext

__all__ = [
    "TaxQADeps",
    "make_nodes",
    "current_prompt_versions",
    "ACCOUNTING_HINTS",
    "ANSWER_PROMPT_VERSION",
    "CAVEATS_DROPPED_CAVEAT",
    "CLARIFY_PROMPT_VERSION",
    "CONVERSATION_PROMPT_VERSION",
    "DEFAULT_CLARIFICATION",
    "GENERATION_FAILED_ANSWER",
    "INSUFFICIENT_CONFIDENCE_CAP",
    "INTENT_PROMPT_VERSION",
    "LABEL_REF",
    "MISSING_INFO_PROMPT_VERSION",
    "NEED_INFO_ANSWER",
    "NO_BASIS_ANSWER",
    "NO_GUIDE_ANSWER",
    "NO_VERIFIED_BASIS_ANSWER",
    "OMITTED_EXCEPTION_CAVEAT",
    "ONLY_VERIFIED_CAVEAT",
    "OUT_OF_SCOPE_ANSWER",
    "UNLISTED_TAX_ANSWER",
    "PROMPT_VERSION",
    "RETRIEVAL_FAILED_ANSWER",
    "REWRITE_PROMPT_VERSION",
    "RISK_KEYWORDS",
    "SUPPORT_PROMPT_VERSION",
    "SUPPORT_UNCHECKED_CAVEAT",
    "SYSTEM_ACTION_HINTS",
    "TAX_HINTS",
    "UNVERIFIED_CAVEAT",
    "format_company",
    "format_context",
    "format_history",
    "heuristic_intent",
    "is_risky",
    "resolve_citations",
    "response",
    "without_basis",
]


def current_prompt_versions(settings: Settings | None = None) -> PromptVersions:
    """One source for runtime snapshots and evaluation provenance."""
    active = settings or get_settings()
    versions = flag_prompt_versions(active)
    if active.tax_qa_prompts_without_test_examples:  # Báo cáo 9.123: same prompts minus examples from test questions
        versions = replace(versions, intent="v5" if versions.intent == "v4" else versions.intent,
                           rewrite="v20" if versions.rewrite == "v19" else versions.rewrite)
    return versions


def flag_prompt_versions(settings: Settings | None = None) -> PromptVersions:
    """The versions the feature flags select."""
    versions = PromptVersions(
        answer=ANSWER_PROMPT_VERSION,
        support=SUPPORT_PROMPT_VERSION,
        intent=INTENT_PROMPT_VERSION,
        rewrite=REWRITE_PROMPT_VERSION,
        clarify=CLARIFY_PROMPT_VERSION,
        missing_info=MISSING_INFO_PROMPT_VERSION,
        conversation=CONVERSATION_PROMPT_VERSION,
    )
    active_settings = settings or get_settings()
    versions = replace(versions, conversation_reply=active_settings.tax_qa_conversation_reply_prompt_version)
    if active_settings.tax_qa_case_resolution_enabled:
        if active_settings.tax_qa_latency_optimization_enabled:
            if active_settings.tax_qa_per_part_decision_enabled:  # v19 includes v18 clarification
                return replace(versions, rewrite="v19", answer="v19", support="v18")
            answer = "v18" if active_settings.tax_qa_contextual_clarification_enabled else "v17"
            return replace(versions, rewrite="v19", answer=answer, support="v17")
        return replace(versions, rewrite="v18", answer="v16", support="v16")
    if active_settings.tax_qa_request_units_enabled:
        return replace(versions, rewrite="v17", answer="v15", support="v15")
    if active_settings.tax_qa_conversation_memory_enabled:
        return replace(versions, rewrite="v16", answer="v15", support="v14")
    if active_settings.tax_qa_statement_grounding_enabled:
        return replace(versions, rewrite="v15", answer="v15", support="v14")
    if active_settings.tax_qa_explanation_enabled:
        # One shared answer/checker flow for all request types. Historical
        # profiles remain available through an explicit deps.prompts snapshot.
        return replace(versions, rewrite="v14", answer="v14", support="v13")
    return versions


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    if deps.settings.enable_jev and deps.jev is None:
        raise JevUnavailableError("JEV guard is not configured")
    # Existing evaluation scripts set nodes.ANSWER_PROMPT_VERSION before constructing a graph.
    # Capture that override once; in-flight graphs keep their own immutable versions.
    if deps.prompts is None:
        deps = replace(deps, prompts=current_prompt_versions(deps.settings))
    if deps.settings.enable_jev and deps.jev is not None:
        from app.modules.tax_qa.workflows.nodes.jev import JevRetrieval

        deps = replace(deps, retrieval=JevRetrieval(deps.retrieval, deps.jev, deps.settings, trace))
    nodes = {}
    for group in (business_data, understanding, conversation, retrieval, case_planning, agent, vat_rules,
                  cit_calculation, period_tax, generation, verification, decision, task_context):
        nodes.update(group.make_nodes(deps, trace))
    if deps.settings.enable_jev and deps.jev is not None:
        from app.modules.tax_qa.workflows.nodes.jev import decorate

        nodes = decorate(nodes, deps, trace)
    return nodes
