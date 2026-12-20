from datetime import date
from typing import Any, TypedDict


class TaxQAState(TypedDict, total=False):
    """State of the tax Q&A graph (spec Phụ lục A.3). Nodes return partial updates."""

    session_id: str
    current_turn_id: str
    conversation_memory: dict
    conversation_resolution: dict
    memory_chunk_ids: list[str]
    source_integrity_warnings: list[dict]
    question: str
    history: list[dict[str, str]]  # [{role, content}], oldest first
    company_context: dict[str, str | None]
    selected_products: list[dict]
    user_id: int | None  # spec 2026-11-21-agent-confirmed-actions: who may confirm the turn's proposals
    user_roles: list[str]  # the asker's role codes (JWT), spec 2026-11-15 §5: who may see the company's revenue
    # Per-account memory and expert cases for this turn (research 2026-11-17): address, notes, cases
    user_memory: dict
    cit_calculation: dict | None  # plan 2026-11-12: the calculator's result as plain data (domain/cit_calculation)
    period_tax: dict | None  # spec 2026-11-16: VAT/PIT of the period asked, computed from the ERP (domain/period_tax)
    business_data: dict | None  # spec 2026-12-08: what a figures answer was about, for a follow-up
    vat_rules: dict | None  # spec 2026-11-02: labels of the pinned VAT rules, or {"status": "unavailable"}
    product_candidates: list[dict]  # partial name matches: hints only, shown as a picker if a product is needed
    attached_files: list[dict]  # spec 2026-11-30-chat-file-attachments: [{label F#, id, name, kind, content}]
    support_checker_failed: bool  # the support checker could not run twice; the answer is not the fault
    product_resolution: dict
    on_date: date
    date_supplied: bool
    date_asked: date  # set when a day or period in the question moved on_date away from the date of the turn

    intent: str
    tax_type: str | None
    source_type: str  # legal | user_guide

    rewritten_query: str
    keywords: list[str]
    search_queries: list[str]  # at most2 focused searches for facets explicitly requested by the user
    answer_requirements: list[str]
    request_types: list[str]  # presentation intent, independent of tax_type and retrieval scope
    request_classification_status: str  # resolved/uncertain vs schema/provider/reference failure
    requested_outputs: list[dict]
    request_parts: list[str]
    request_units: list[dict]
    unit_retrieval: list[dict]
    retrieval_repair_units: list[str]
    retrieval_repair_count: int
    retrieval_repair_claims: list[str]  # unsupported claim texts searched for once before the answer retry

    candidates: list[Any]  # RetrievedChunk, reranked
    retrieval_relevance: dict[str, Any]  # code-made decision using cosine or JEV's own score scale
    context_chunks: list[dict[str, Any]]  # labelled C1..Cn, sent to the answer model
    case_plan: dict | None  # spec case-planning §3.3, code-checked; None = run as without the step
    # spec agent-answer §3.4: the agent's numbered context, its turns, what code kept and what the checker said
    agent_chunks: list[dict[str, Any]]
    agent_turns: list[dict]
    agent_turn: dict
    agent_kept: list[dict]
    agent_dropped: list[dict]
    agent_review: dict | None
    agent_searches: list[dict]
    agent_actions: list[dict]  # same spec: the proposals stored this turn (rows), shown as cards if answered
    agent_web: list[dict]  # spec 2026-11-20-web-search: the web results of the turn, never sources
    graph_started_at: float  # time.perf_counter() when the graph started; budget checks inside the graph

    answer: dict[str, Any] | None
    validation_error: str | None
    caveats_removed: bool  # caveats the model wrote that no passage backs
    conditional_retry_pending: bool  # a detected decisive condition must be resolved by a complete successful retry
    jev_verification_pending: bool
    jev_route: dict[str, Any]
    conversation_screen: dict[str, Any]
    omitted_exceptions: list[str]  # source conditions or exceptions the answer left out (verbatim, code-verified)
    missing_check_error: bool  # the missing-fact detector was unavailable; the answer step ran unguarded
    support_unchecked: bool  # the citation-support checker was unavailable
    support_certificate: dict
    support_check_pending: bool
    failed_labels: list[str]  # citations rejected by the quote or support check
    failed_claims: list[int]
    citation_check: dict[str, Any] | None
    retry_count: int
    needs_expert: bool
    clarification: str | None

    trace_id: str
    response: dict[str, Any]  # final payload returned to the API
