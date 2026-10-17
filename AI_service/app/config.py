from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration; secrets remain outside source control."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "AI Service"
    app_env: str = "development"
    internal_jwt_secret: str = "change-me"
    internal_jwt_issuer: str = "spring-boot"
    internal_jwt_ttl_seconds: int = 3600
    callback_jwt_audience: str = "spring-boot"

    database_url: str = "postgresql+asyncpg://ai_service:change-me@localhost:5433/ai"
    erp_read_database_url: str | None = None
    redis_url: str = "redis://localhost:6380/0"
    jobs_stream: str = "ai:jobs"
    events_stream: str = "ai:events"
    consumer_group: str = "ai-workers"
    job_claim_idle_ms: int = 300000

    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_secure: bool = False
    minio_bucket: str = "legal-docs"

    spring_boot_callback_url: str = "http://localhost:8080/internal/ai/callback"

    # LLM provider: OpenAI-compatible endpoint (OpenRouter by default).
    llm_provider: str = "openrouter"
    llm_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_api_key: str = ""
    openrouter_site_url: str = "http://localhost"
    openrouter_app_title: str = "SmallBiz Manager AI Service"
    llm_max_retries: int = 2
    llm_data_collection: Literal["allow", "deny"] = "deny"  # OpenRouter zero data retention

    model_intent: str = "google/gemini-2.5-flash-lite"
    model_rewrite: str = "google/gemini-2.5-flash-lite"
    model_embedding: str = "openai/text-embedding-3-large"
    model_answer: str = "openai/gpt-4.1"
    model_answer_fallback: str = "anthropic/claude-sonnet-4.5"  # another vendor, so one outage cannot take both
    model_classify: str = "google/gemini-2.5-flash"
    model_evaluate: str = "anthropic/claude-sonnet-4.5"
    model_summary: str = "google/gemini-2.5-flash-lite"
    model_explain: str = "google/gemini-2.5-flash"
    model_fallback_fast: str = "google/gemini-2.5-flash"
    model_fallback_lite: str = "google/gemini-2.5-flash-lite"
    model_fallback_strong: str = "google/gemini-2.5-pro"

    # Embeddings: "local" runs a sentence-transformers model in-process (needs `uv sync --extra local`);
    # "openrouter" calls MODEL_EMBEDDING through the OpenAI-compatible API.
    embedding_provider: Literal["local", "openrouter"] = "local"
    local_embedding_model: str = "BAAI/bge-m3"
    embedding_device: str = "auto"  # auto | cpu | cuda
    local_embedding_max_length: int = 1024
    local_embedding_batch_size: int = 8
    embedding_dim: int = 1024
    embedding_batch_size: int = 64

    reranker_enabled: bool = False
    reranker_model: str = "BAAI/bge-reranker-v2-m3"

    relevance_threshold: float = 0.65  # calibrated on the dev split, see Báo cáo mục 11.1
    escalation_confidence: float = 0.6
    rrf_k: int = 60
    retrieve_top_k: int = 20
    rerank_top_k: int = 5
    max_context_tokens: int = 6000
    chunk_min_tokens: int = 500
    chunk_max_tokens: int = 1000
    history_max_turns: int = 10
    chat_deadline_seconds: float = 55.0
    classify_batch_size: int = 20
    slow_moving_days: int = 90
    safety_stock_factor: float = 1.65
    min_margin_percent: float = 0


DEFAULT_JWT_SECRET = "change-me"
DEV_ENVIRONMENTS = {"development", "dev", "test", "local"}


def validate_settings(settings: Settings) -> None:
    """Refuse to start outside development with a guessable internal JWT secret."""
    if settings.app_env.lower() in DEV_ENVIRONMENTS:
        return
    secret = settings.internal_jwt_secret
    if secret == DEFAULT_JWT_SECRET or len(secret.encode()) < 32:
        raise ValueError("INTERNAL_JWT_SECRET must be set to a random value of at least 32 bytes")


@lru_cache
def get_settings() -> Settings:
    return Settings()
