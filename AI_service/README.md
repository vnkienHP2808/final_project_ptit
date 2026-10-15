# AI Service — SmallBiz Manager

FastAPI service for the thesis *"Xây dựng hệ thống hỗ trợ quản lý SME tích hợp AI hỗ trợ nghiệp vụ thuế"*.
Architecture spec: `Kien_truc_luong_AI.md` (chương 4 + phụ lục A).

| Flow | Status | Entry points |
|---|---|---|
| Luồng 0 — nhập văn bản pháp luật | Done | `POST /ai/documents`, `POST /ai/documents/upload`, worker job `document_ingestion` |
| Luồng 1 — hỏi đáp thuế (RAG, LangGraph) | Done | `POST /ai/chat`, `GET /ai/chat/{session_id}`, `POST /ai/chat/{session_id}/expert-review` |
| Luồng 2 — cảnh báo sai lệch thuế | Not started | routes return placeholders; `POST /ai/tax/scan` jobs fail with `HANDLER_NOT_IMPLEMENTED` |
| Luồng 3 — dự báo, đề xuất nhập hàng | Not started | same as above |

## Architecture map

- `app/api` — REST boundary for Spring Boot. Every `/ai/*` route requires the internal HS256 JWT (`app/auth.py`).
- `app/graphs/tax_qa` — LangGraph state graph: intent → rewrite → hybrid retrieve + rerank → relevance gate
  → context expansion → answer with citations → validation (1 retry) → escalation.
- `app/services/llm_gateway.py` — OpenAI-compatible client (OpenRouter by default): per-task model routes,
  retry with backoff, fallback model, JSON-schema structured output with one repair attempt, tracing.
- `app/services/embedding.py` — 1024-dim embeddings from `BAAI/bge-m3` run locally (default) or
  `openai/text-embedding-3-large` via OpenRouter (`EMBEDDING_PROVIDER`); Redis cache keyed by model. Each chunk stores
  its `embedding_model` and retrieval only compares vectors of the active model.
- `app/services/retrieval.py` — pgvector cosine + PostgreSQL full-text, RRF, effectivity/tax-type filters,
  optional local `bge-reranker-v2-m3`, parent Article expansion.
- `app/services/ingestion` — PDF/DOCX/HTML extraction, cleaning, Chương/Mục/Điều/Khoản/Điểm parsing,
  structure-aware chunking, pipeline with supersede handling and `legal_document.updated` events.
- `app/workers` — Redis Streams consumer (`python -m app.workers.consumer`) and Spring Boot callback.
- `app/models` / `migrations` — AI-owned tables (Alembic) in the AI Service's own database `ai`. Business tables
  live in Spring Boot's separate database (`erp`) and are only read through `ERP_READ_DATABASE_URL` with a read-only
  account. Spring Boot never connects to `ai`; it reads and writes AI data through the `/ai/*` API.
- The schema now contains 19 AI tables at revision `0005`. See `SCHEMA.md` for the ERD,
  effectivity/versioning conventions, legacy-data checks and backup/upgrade procedure.
- `app/prompts` — versioned prompts (`<name>.v1.md`, `### SYSTEM` / `### USER`, `{{variables}}`).

## Local development

Requires Python 3.12, [uv](https://docs.astral.sh/uv/) and Docker.

```powershell
Copy-Item .env.example .env          # then set OPENROUTER_API_KEY and INTERNAL_JWT_SECRET
uv sync --extra local --group dev    # local bge-m3 embeddings + reranker (CPU torch)
docker compose -f docker-compose.dev.yml up -d   # postgres:5433 (pgvector), redis:6380, minio:9000
uv run alembic upgrade head
uv run uvicorn app.main:app --reload             # API on :8000, docs at /docs
uv run python -m app.workers.consumer            # job worker (second terminal)
```

The dev database was named `erp` before 2026-09-27. To keep an existing `pgdata` volume, rename it once
(`POSTGRES_DB` only applies to an empty volume):

```powershell
docker exec ai_service-postgres-1 psql -U ai_service -d postgres -c "ALTER DATABASE erp RENAME TO ai;"
docker compose -f docker-compose.dev.yml up -d postgres   # picks up the new healthcheck
```

Calling the API needs a bearer token signed with `INTERNAL_JWT_SECRET` (issuer `spring-boot`):

```powershell
uv run python -c "from app.auth import create_internal_token; from app.config import get_settings; print(create_internal_token(get_settings(), '1'))"
```

The token `sub` is the caller's Spring Boot `users.id`. AI tables store user references as BIGINT (`chat_sessions.user_id`,
`chat_messages.reviewed_by`, ...); a non-numeric `sub` (service tokens such as `ai-service`) is not linked to any user,
so chat sessions opened with it have no owner check.

### Changing the embedding model

Vectors of different models are not comparable. After changing `EMBEDDING_PROVIDER`, `LOCAL_EMBEDDING_MODEL` or
`MODEL_EMBEDDING`, run `uv run alembic upgrade head` and then `uv run python scripts/reembed.py`. Until a chunk is
re-embedded it is ignored by retrieval; the script is resumable.

## Tests

```powershell
uv run pytest tests/unit -q          # no network, no docker
uv run pytest -q                     # + integration tests on the docker Postgres (database ai_test)
uv run ruff check .
```

Integration tests are skipped automatically when Postgres on `localhost:5433` is unreachable
(override with `TEST_DATABASE_URL`).

## Evaluation and smoke test

- `tests/eval/golden_qa.jsonl` — format of the golden Q&A set (spec mục 4.6.5).
  `uv run python -m tests.eval.run_eval --base-url http://localhost:8000` scores citation accuracy and
  refusal accuracy against a running service and writes `tests/eval/results.json`.
- `uv run python scripts/smoke_test.py` — real OpenRouter models, in-process: checks the embedding dimension
  returned, ingests the sample document into the dev database and asks three questions.
