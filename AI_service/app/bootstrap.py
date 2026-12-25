"""Composition root: builds long-lived service objects once; FastAPI dependencies are overridable in tests."""

from datetime import timedelta
from functools import lru_cache, partial

from fastapi import Depends
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.infrastructure.erp.figures import StoreFiguresReader
from app.infrastructure.erp.reader import ERPDataTool
from app.infrastructure.llm.embedding import EmbeddingService
from app.infrastructure.llm.gateway import LLMGateway
from app.infrastructure.llm.reranker import get_reranker
from app.infrastructure.llm.typesafe import TypeSafeDecisionClient
from app.infrastructure.messaging.job_queue import RedisJobQueue
from app.infrastructure.messaging.legal_events import RedisLegalEventPublisher
from app.infrastructure.messaging.redis import get_redis, redis_dependency
from app.infrastructure.persistence.agent_action_repository import SqlAlchemyAgentActions
from app.infrastructure.persistence.calculator_rule_repository import (
    SqlAlchemyCalculatorRulesUnitOfWork,
    SqlAlchemyRuleSnapshotSource,
)
from app.infrastructure.persistence.chat_uow import SqlAlchemyChatUnitOfWork
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.corpus_suggestion_repository import SqlAlchemyCorpusSuggestions
from app.infrastructure.persistence.database import get_session, get_session_factory
from app.infrastructure.persistence.document_registry import SqlAlchemyDocumentRegistry
from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore
from app.infrastructure.persistence.ingestion_uow import SqlAlchemyIngestionUnitOfWork
from app.infrastructure.persistence.legal_admin_uow import SqlAlchemyLegalAdminUnitOfWork
from app.infrastructure.persistence.memory_repository import SqlAlchemyMemoryRepository
from app.infrastructure.storage.minio import MinioObjectStorage, download_object
from app.infrastructure.web_search.tavily import TavilySearch
from app.modules.calculators.application.rules_admin import CalculatorRulesService
from app.modules.calculators.application.service import CitCalculator, PeriodTaxCalculator
from app.modules.ingestion.admin_service import LegalAdminService
from app.modules.ingestion.pipeline import IngestionPipeline
from app.modules.ingestion.service import DocumentService
from app.modules.product_import.files import upload_text
from app.modules.product_import.images import prepare_image, scanned_pages
from app.modules.tax_qa.application.attachments import ChatFileService, Readers, files_enabled
from app.modules.tax_qa.application.business_screen import BusinessScreen
from app.modules.tax_qa.application.conversation_screen import ConversationScreen
from app.modules.tax_qa.application.jev_guard import JevGuard
from app.modules.tax_qa.application.memory import MemoryService
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.retrieval import RetrievalService
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import TaxQADeps
from app.modules.tax_qa.workflows.web_lookup import WebLookup
from app.shared.ports import JobQueue
from app.workers.corpus_events import CorpusChangedNotifier


@lru_cache
def get_gateway() -> LLMGateway:
    return LLMGateway(get_settings())


@lru_cache
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService(get_settings(), redis=get_redis())


@lru_cache
def get_retrieval_service() -> RetrievalService:
    repository = PgVectorChunkRepository(get_session_factory())
    return RetrievalService(repository, get_embedding_service(), get_reranker(), get_settings())


@lru_cache
def get_jev_guard() -> JevGuard | None:
    settings = get_settings()
    return JevGuard(TypeSafeDecisionClient(settings), settings) if settings.enable_jev else None


@lru_cache
def get_conversation_screen() -> ConversationScreen | None:
    settings = get_settings()
    if not settings.tax_qa_conversation_fast_path_enabled:
        return None
    return ConversationScreen(get_embedding_service(), settings)


@lru_cache
def get_business_screen() -> BusinessScreen | None:
    settings = get_settings()
    if not settings.tax_qa_business_data_enabled or not settings.erp_read_database_url:
        return None
    return BusinessScreen(get_embedding_service(), settings)


@lru_cache
def get_web_search() -> TavilySearch | None:
    """spec 2026-11-20-web-search: only with a key and a domain list; the agent offers search_web only then."""
    settings = get_settings()
    if not settings.tavily_api_key or not settings.web_search_domains:
        return None
    return TavilySearch(settings.tavily_api_key, settings.tavily_base_url)


def get_agent_actions() -> SqlAlchemyAgentActions:
    return SqlAlchemyAgentActions(get_session_factory(), get_settings())


def get_corpus_suggestions() -> SqlAlchemyCorpusSuggestions:
    return SqlAlchemyCorpusSuggestions(get_session_factory())


def get_chat_file_service() -> ChatFileService:
    settings = get_settings()
    # the product-import readers serve the chat too (spec 2026-11-30-chat-file-attachments §3)
    return ChatFileService(partial(SqlAlchemyChatUnitOfWork, get_session_factory()), get_gateway(),
                           Readers(upload_text, prepare_image, scanned_pages), vision=bool(settings.model_vision),
                           enabled=files_enabled(settings))


def get_chat_service() -> ChatService:
    reader = ERPDataTool() if get_settings().erp_read_database_url else None
    deps = TaxQADeps(
        gateway=get_gateway(), retrieval=get_retrieval_service(), settings=get_settings(), jev=get_jev_guard(),
        product_reader=reader, cit_calculator=get_cit_calculator(), conversation_screen=get_conversation_screen(),
        revenue_reader=reader, period_reader=reader, period_calculator=PeriodTaxCalculator(),
        figures_reader=StoreFiguresReader(reader) if reader else None, business_screen=get_business_screen(),
        web_search=get_web_search(), corpus_suggestions=get_corpus_suggestions(),
        action_reader=reader, agent_actions=get_agent_actions(),
    )

    async def workflow(request, trace):
        return await run_tax_qa(request, deps, trace)

    return ChatService(
        partial(SqlAlchemyChatUnitOfWork, get_session_factory()), workflow, deps.settings.history_max_turns,
        product_reader=reader,
        session_lock_seconds=deps.settings.chat_deadline_seconds + deps.settings.chat_session_lock_margin_seconds,
        company_reader=reader,
        memory=get_memory_service() if deps.settings.tax_qa_user_memory_enabled else None,
        web_lookup=WebLookup(deps),
    )


@lru_cache
def get_memory_service() -> MemoryService:
    return MemoryService(SqlAlchemyMemoryRepository(get_session_factory()), get_embedding_service(), get_gateway())


def get_idempotency_store() -> SqlAlchemyIdempotencyStore:
    return SqlAlchemyIdempotencyStore(get_session_factory())


def get_ingestion_pipeline() -> IngestionPipeline:
    return IngestionPipeline(
        uow_factory=partial(SqlAlchemyIngestionUnitOfWork, get_session_factory()),
        embedder=get_embedding_service(),
        gateway=get_gateway(),
        downloader=download_object,
        publisher=RedisLegalEventPublisher(get_redis(), get_settings().events_stream),
        settings=get_settings(),
    )


def get_document_service(
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(redis_dependency),
) -> DocumentService:
    return DocumentService(SqlAlchemyDocumentRegistry(session, redis), MinioObjectStorage())


def get_legal_admin_service(redis: Redis = Depends(redis_dependency)) -> LegalAdminService:
    """Own sessions per use case: publish commits before legal.corpus_changed is emitted."""
    settings = get_settings()
    return LegalAdminService(
        partial(SqlAlchemyLegalAdminUnitOfWork, get_session_factory(), redis),
        MinioObjectStorage(),
        CorpusChangedNotifier(redis, settings.events_stream),
        settings.legal_upload_max_bytes,
        stale_after=timedelta(minutes=settings.legal_ingest_stale_minutes),
    )


def get_cit_calculator() -> CitCalculator:
    return CitCalculator(SqlAlchemyRuleSnapshotSource(get_session_factory()))


def get_calculator_rules_service() -> CalculatorRulesService:
    return CalculatorRulesService(partial(SqlAlchemyCalculatorRulesUnitOfWork, get_session_factory()))


def get_job_queue(
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(redis_dependency),
) -> JobQueue:
    return RedisJobQueue(session, redis)


class PinnedVatSources:
    """Luồng 2 RuleSources: the passages chat pins for a product's VAT rate (spec 2026-11-02 §3), numbered C1…"""

    def __init__(self, retrieval) -> None:
        self.retrieval = retrieval

    async def vat_rate_sources(self, on_date) -> list[dict]:
        from app.modules.tax_qa.domain.vat_rules import PINNED_RULES
        from app.modules.tax_qa.workflows.agent_answer import passage_entry

        found = await self.retrieval.passages_by_path({(d, p) for d, p, _ in PINNED_RULES}, on_date)
        by_path = {(c.document_number, c.structure_path): c for c in found}
        entries: list[dict] = []
        for document, path, kind in PINNED_RULES:
            if (chunk := by_path.get((document, path))) is not None:
                entries.append({**passage_entry(f"C{len(entries) + 1}", chunk), "kind": kind})
        return entries


def get_alert_store():
    from app.infrastructure.persistence.alert_repository import SqlAlchemyAlertStore

    return SqlAlchemyAlertStore(get_session_factory())


def get_tax_scan_deps():
    from app.modules.tax_alert.application.ports import ScanDeps

    return ScanDeps(products=ERPDataTool(), sources=PinnedVatSources(get_retrieval_service()),
                    store=get_alert_store(), gateway=get_gateway(), settings=get_settings())
