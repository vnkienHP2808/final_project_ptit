"""Composition root: builds long-lived service objects once; FastAPI dependencies are overridable in tests."""

from functools import lru_cache

from app.config import get_settings
from app.db import get_session_factory
from app.graphs.tax_qa.nodes import TaxQADeps
from app.redis_client import get_redis
from app.services.chat import ChatService
from app.services.embedding import EmbeddingService
from app.services.ingestion.pipeline import IngestionPipeline
from app.services.llm_gateway import LLMGateway
from app.services.reranker import get_reranker
from app.services.retrieval import RetrievalService
from app.storage import download_object


@lru_cache
def get_gateway() -> LLMGateway:
    return LLMGateway(get_settings())


@lru_cache
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService(get_settings(), redis=get_redis())


@lru_cache
def get_retrieval_service() -> RetrievalService:
    return RetrievalService(get_session_factory(), get_embedding_service(), get_reranker(), get_settings())


def get_chat_service() -> ChatService:
    deps = TaxQADeps(gateway=get_gateway(), retrieval=get_retrieval_service(), settings=get_settings())
    return ChatService(get_session_factory(), deps)


def get_ingestion_pipeline() -> IngestionPipeline:
    return IngestionPipeline(
        session_factory=get_session_factory(),
        embedder=get_embedding_service(),
        gateway=get_gateway(),
        downloader=download_object,
        redis=get_redis(),
        settings=get_settings(),
    )
