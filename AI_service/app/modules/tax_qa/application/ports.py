"""Interfaces implemented by workflow, persistence and AI adapters."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol, Self

from app.config import Settings
from app.modules.tax_qa.domain.chat import ChatFileRecord, LegalBasis, MessageRecord, SessionRecord
from app.modules.tax_qa.domain.forms import FormLookup
from app.shared.calculation import CitCalculatorPort, PeriodTaxCalculatorPort
from app.shared.tracing import TraceContext


class Gateway(Protocol):
    async def structured_completion(self, task: str, system: str, user: str, schema: type, **kwargs) -> Any: ...
    async def stream_text(self, task: str, system: str, user: str, on_delta: Any, **kwargs) -> str: ...


class JevDecisionGuard(Protocol):
    async def jev_route_and_guard(self, state: dict, trace: TraceContext | None = None) -> dict: ...
    async def jev_rerank_chunks(
        self, query: str, candidates: list, top_k: int = 5, trace: TraceContext | None = None
    ) -> list: ...
    async def jev_verify_citations(self, state: dict, answer: dict, trace: TraceContext | None = None) -> set[int]: ...


class Retrieval(Protocol):
    async def hybrid_search(
        self,
        query,
        keywords,
        tax_types=None,
        on_date=None,
        source_type="legal",
        top_k=None,
        alt_query=None,
        additional_queries=None,
        memory_chunk_ids=None,
    ): ...
    async def rerank(self, query, candidates, top_k=None): ...
    async def expand_context(self, chunks, max_tokens=None, on_date=None): ...


@dataclass(frozen=True)
class PromptVersions:
    answer: str = "v7"
    support: str = "v7"
    intent: str = "v4"
    rewrite: str = "v6"
    clarify: str = "v4"
    missing_info: str = "v1"
    conversation: str = "v3"
    conversation_reply: str = "v3"


# v20 is v19 without the examples written from test questions (Báo cáo 9.123): same schema and code paths
REWRITE_SAME_AS = {"v20": "v19"}


def rewrite_logic(version: str) -> str:
    """The rewrite version whose code paths a rewrite prompt version follows."""
    return REWRITE_SAME_AS.get(version, version)


@dataclass
class TaxQADeps:
    gateway: Gateway
    retrieval: Retrieval
    settings: Settings
    prompts: PromptVersions | None = None
    jev: JevDecisionGuard | None = None
    product_reader: "ProductReader | None" = None
    cit_calculator: CitCalculatorPort | None = None  # plan 2026-11-12: wired by app.bootstrap
    conversation_screen: "ConversationScreener | None" = None  # plan 2026-11-13-conversation-fast-path
    revenue_reader: "RevenueReader | None" = None  # spec 2026-11-15-cit-revenue-from-invoices
    period_reader: "TaxPeriodReader | None" = None  # spec 2026-11-16-period-tax-calculation
    period_calculator: PeriodTaxCalculatorPort | None = None  # same spec: wired by app.bootstrap
    figures_reader: "FiguresReader | None" = None  # spec 2026-12-08-store-figures-design: the ERP, read only
    business_screen: "BusinessScreener | None" = None  # same spec: wired with the reader
    web_search: "WebSearch | None" = None  # spec 2026-11-20-web-search: None without a key or a domain list
    corpus_suggestions: "CorpusSuggestions | None" = None  # same spec: documents to add, for TAX_REVIEWER
    action_reader: "ActionReader | None" = None  # spec 2026-11-21-agent-confirmed-actions: the ERP, read only
    agent_actions: "AgentActions | None" = None  # same spec: proposals Java applies on confirm


@dataclass(frozen=True)
class WebHit:
    """One web search result as the provider gave it, before any filtering."""
    title: str
    url: str
    snippet: str


class WebSearch(Protocol):
    async def search(self, query: str, domains: list[str], limit: int, timeout_s: float) -> list[WebHit]:
        """Results inside `domains` as the provider understands them; raises WebSearchError. Callers filter again."""


class CorpusSuggestions(Protocol):
    async def record(self, entries: list[dict[str, Any]]) -> None:
        """Documents the web named and the corpus lacks (document_number, title, url, domain, kind)."""


class ActionReader(Protocol):
    async def products(self, scope: dict[str, object]) -> list[dict[str, Any]]: ...
    async def tax_categories(self) -> list[dict]: ...
    async def tax_profile(self) -> dict: ...


class AgentActions(Protocol):
    async def propose(self, draft: dict[str, Any]) -> dict[str, Any]: ...


class QAWorkflow(Protocol):
    async def __call__(self, request: dict[str, Any], trace: TraceContext) -> dict[str, Any]: ...


class ConversationScreener(Protocol):
    async def screen(self, question: str) -> dict[str, Any]: ...


class ProductReader(Protocol):
    async def products(self, scope: dict[str, object]) -> list[dict[str, Any]]: ...


class CompanyReader(Protocol):
    async def company_context(self) -> dict[str, Any]:
        """The ERP company_info tax profile: business_type, tax_method (vat_method) and industry codes; UNKNOWN or
        empty fields left out."""


class RevenueReader(Protocol):
    async def annual_revenue(self, year: int) -> dict[str, Any]:
        """amount (VAT excluded, returns subtracted), sale_count, return_count, first_at, last_at of the year."""

    async def revenue_between(self, year: int, first_month: int, last_month: int) -> dict[str, Any]:
        """The same for the months [first_month, last_month] of the year."""


class TaxPeriodReader(Protocol):
    async def period_figures(self, year: int, first_month: int, last_month: int) -> dict[str, Any]:
        """Monthly sales, purchases, cost of goods sold and payroll totals of the months (ERPDataTool)."""

    async def annual_revenue(self, year: int) -> dict[str, Any]:
        """As RevenueReader.annual_revenue: the prior year's sales decide quarterly VAT filing."""


class BusinessScreener(Protocol):
    async def screen(self, question: str) -> dict[str, Any]:
        """`figures`: the question may ask the shop's own figures."""


class FiguresReader(Protocol):
    """The shop's figures (app.infrastructure.erp.figures.StoreFiguresReader says what each row has)."""

    async def names(self, kind: str) -> list[dict[str, Any]]: ...
    async def data_days(self, source: str, first: date, last: date) -> dict[str, Any]: ...
    async def sales(self, first: date, last: date, by: str = "none", filters: dict | None = None,
                    payment: str | None = None) -> list[dict[str, Any]]: ...
    async def stock(self, by: str = "none", filters: dict | None = None, low: bool = False) -> list[dict[str, Any]]: ...
    async def debts(self, today: date, filters: dict | None = None) -> list[dict[str, Any]]: ...
    async def purchases(self, first: date, last: date, by: str = "none",
                        filters: dict | None = None) -> list[dict[str, Any]]: ...


class ChatRepository(Protocol):
    async def get_or_create_session(
        self, session_id: str, user_id: int | None, company_context: dict, first_question: str
    ) -> SessionRecord: ...
    async def get_session(self, session_id: str, *, lock: bool = False) -> SessionRecord | None: ...
    async def get_message(self, message_id: str, *, lock: bool = False) -> MessageRecord | None: ...
    async def has_reviewable_messages(self, session_id: str) -> bool: ...
    # spec 2026-11-30-chat-file-attachments §2: the text read from files attached to a session
    async def add_file(self, session_id: str, user_id: int | None, name: str, kind: str, pages: int | None,
                       content: str) -> ChatFileRecord: ...
    async def session_files(self, session_id: str, ids: list[str] | None = None) -> list[ChatFileRecord]: ...
    async def delete_file(self, session_id: str, file_id: str) -> bool: ...
    async def acquire_session_lock(self, session_id: str, until: datetime, now: datetime) -> bool: ...
    async def release_session_lock(self, session_id: str) -> None: ...
    async def recent_history(self, session_id: str, max_turns: int) -> list[dict[str, str]]: ...
    async def save_exchange(self, session_id: str, question: str, result: dict) -> str: ...
    async def messages_with_citations(self, session_id: str) -> list[dict]: ...
    async def citations_for(self, message_id: str) -> list[dict]: ...
    async def legal_basis(self, chunk_id: str | None) -> LegalBasis | None: ...
    async def set_session_status(self, session_id: str, status: str) -> None: ...
    async def record_review_decision(
        self, message_id: str, reviewer_id: int, approved: bool, reason: str | None, now: datetime
    ) -> None: ...
    async def add_expert_answer(
        self, session_id: str, message_id: str, content: str, reviewer_id: int, now: datetime, citations: list[dict]
    ) -> str: ...
    async def add_review(
        self, message_id: str, corrected_id: str | None, reviewer_id: int, approved: bool, reason: str | None
    ) -> None: ...
    async def pending_count(self, session_id: str) -> int: ...
    async def set_feedback(self, message_id: str, is_correct: bool, note: str | None) -> None: ...
    async def conversation_state(self, message_id: str) -> dict: ...
    async def update_conversation_state(self, message_id: str, values: dict) -> None: ...
    async def flag_for_review(self, message_id: str) -> bool: ...
    async def list_sessions(self, user_id: int | None, offset: int, limit: int) -> list[dict]: ...

    async def question_for(self, message_id: str) -> str | None:
        """The user's question an assistant answer replied to (latest user message before it)."""
        ...

    async def delete_session(self, session_id: str, now: datetime) -> bool:
        """Delete the session unless a turn holds its lock; False when it was locked."""
        ...
    async def review_queue(self, status: str, offset: int, limit: int) -> list[dict]: ...


class ChatUnitOfWork(Protocol):
    chat: ChatRepository

    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, exc_type, exc_value, traceback) -> None: ...
    async def commit(self) -> None: ...
    async def save_trace(self, trace: TraceContext) -> None: ...


UnitOfWorkFactory = Callable[[], ChatUnitOfWork]


class Embedder(Protocol):
    model_name: str

    async def embed_query(self, text: str) -> list[float]: ...


class Reranker(Protocol):
    async def score(self, query: str, texts: list[str]) -> list[float]: ...


class ChunkRepository(Protocol):
    async def explanation_passages(self, targets: set[tuple[str, str]], on_date: date) -> list: ...

    async def form_search(self, lookup: FormLookup, on_date: date, top_k: int = 4) -> list: ...
    async def search(
        self,
        query: str,
        keywords: list[str],
        query_vector: list[float],
        score_vector: list[float],
        tax_types: list[str] | None,
        on_date: date,
        source_type: str,
        embedding_model: str | None,
        top_k: int,
        rrf_k: int,
    ) -> list: ...
    async def parents(self, parent_ids: set[str], on_date: date) -> dict: ...
    async def article_preambles(self, parent_ids: set[str], on_date: date) -> dict: ...
    async def legal_companions(self, chunks: list, on_date: date) -> list: ...
