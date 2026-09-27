from datetime import date
from typing import Any, TypedDict


class TaxQAState(TypedDict, total=False):
    """State of the tax Q&A graph (spec Phụ lục A.3). Nodes return partial updates."""

    session_id: str
    question: str
    history: list[dict[str, str]]  # [{role, content}], oldest first
    company_context: dict[str, str | None]
    on_date: date

    intent: str
    tax_type: str | None
    source_type: str  # legal | user_guide

    rewritten_query: str
    keywords: list[str]

    candidates: list[Any]  # RetrievedChunk, reranked
    context_chunks: list[dict[str, Any]]  # labelled C1..Cn, sent to the answer model

    answer: dict[str, Any] | None
    validation_error: str | None
    retry_count: int
    needs_expert: bool
    clarification: str | None

    trace_id: str
    response: dict[str, Any]  # final payload returned to the API
