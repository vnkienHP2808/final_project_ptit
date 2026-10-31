# AI Service — SmallBiz Manager

FastAPI service for the thesis *"Xây dựng hệ thống hỗ trợ quản lý SME tích hợp AI hỗ trợ nghiệp vụ thuế"*.
Architecture spec: `Kien_truc_luong_AI.md` (chương 4 + phụ lục A).

Standalone [AI Test Workspace](test_ui/README.md) is available for local mock/replay testing.
Run `.\scripts\start_test_ui.ps1` from `AI_service`, then open `http://127.0.0.1:8010`.
Live model calls are disabled by default; the launcher always keeps them disabled.
Build, 9 browser E2E and 13 gateway/API tests pass; these are not model-quality scores.

The subsequent [UI/UX redesign](docs/AI_TEST_UI_DESIGN.md) applies Anthropic frontend-design and
Vercel web-design-guidelines. The final UI passes16 browser tests, including axe scans on5 states,
context cancel/apply, one-click positive feedback, stable conversation titles and long source quotes.
See [final acceptance evidence](docs/verification/AI_TEST_UI_CLOSEOUT_20261025.json).
See the [new desktop view](docs/screenshots/ai-test-ui-v2-desktop.png).

Latest offline fixes: [reference dates, retrieval and applicability checks](tests/eval/artifacts/OFFLINE_FIXES_REPORT_20261024.md).
554 tests pass; corpus and historical results are preserved. Two retrieval cases and saved drafts were checked locally,
with no paid calls. Full answer-quality/JEV comparison remains unrun; CPU reranking is still slow.

| Flow | Status | Entry points |
|---|---|---|
| Luồng 0 — nhập văn bản pháp luật | Done | `POST /ai/documents`, `POST /ai/documents/upload`, worker job `document_ingestion` |
| Luồng 1 — hỏi đáp thuế (RAG, LangGraph) | Done | `POST /ai/chat`, `GET /ai/chat/{session_id}`, `POST /ai/chat/{session_id}/expert-review` |
| Luồng 2 — cảnh báo sai lệch thuế | Not started | routes return placeholders; `POST /ai/tax/scan` jobs fail with `HANDLER_NOT_IMPLEMENTED` |
| Luồng 3 — dự báo, đề xuất nhập hàng | Not started | same as above |

Core chat is implemented; answer quality is still under evaluation. The latest dev baseline and partial
RAGAS results are in [EVALUATION_REPORT.md](tests/eval/artifacts/EVALUATION_REPORT.md). JEV is implemented
behind `ENABLE_JEV=false`, using the existing OpenRouter key and pinned `jev-1.14`. One gateway smoke
preceded the user's pause; quality evaluation and the baseline/JEV comparison remain pending.
**Paid API calls are paused. Finish/review code first; future runs and costs are listed in the
[measurement plan](tests/eval/artifacts/MEASUREMENT_PLAN_OPENROUTER_20261024.md).**

## Architecture map

See [ARCHITECTURE.md](ARCHITECTURE.md) for dependency rules, transaction boundaries and compatibility imports.

- `app/modules/tax_qa` ? chat use cases, independent grounding/access rules, retrieval orchestration and LangGraph workflow.
- `app/modules/ingestion` ? document registration/upload and the extraction, structure/chunking and ingestion pipeline.
- `app/modules/tax_alert`, `app/modules/forecasting` ? existing APIs and unfinished flow skeletons.
- `app/infrastructure` ? SQLAlchemy/pgvector repositories and Units of Work, LLM gateway, local/API embeddings,
  reranker, Redis jobs/events, MinIO and read-only ERP access.
- `app/entrypoints`, `app/main.py`, `app/workers` ? HTTP schemas/error mapping, operational routes and worker entrypoints.
- `app/bootstrap.py` ? composition root; providers remain overridable through the `app.dependencies` compatibility alias.
- `app/shared` ? transport-independent errors, trace records and shared ports.
- `app/prompts` ? existing versioned prompt files; model routes, fallback, verification and retrieval behavior are retained.
- AI-owned tables and Alembic migrations stay in the separate `ai` database. ERP access remains read-only through
  `ERP_READ_DATABASE_URL`. See [SCHEMA.md](SCHEMA.md) for the 19 AI tables at revision `0005`.

Legacy `app/api`, `app/services`, `app/graphs`, `app/repositories` and infrastructure import paths remain supported
for existing scripts/tests. Implement new behavior in the feature modules and adapters; the legacy paths delegate there.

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

Local embedding startup now loads and runs bge-m3 once before accepting requests. Serving uses cached
weights (`LOCAL_EMBEDDING_FILES_ONLY=true`) and fails startup if the local model cannot warm up within
`EMBEDDING_WARMUP_TIMEOUT_SECONDS=180`. On a fresh machine, download the configured model during setup
or explicitly set `LOCAL_EMBEDDING_FILES_ONLY=false` for that initial preparation. Warmup bypasses Redis
so a cached vector cannot hide an unloaded model; it never calls a remote embedding API or ingests data.
`GET /health` is liveness; `GET /ready` reports embedding startup readiness (not DB/provider credit or answer
quality). Disabling `EMBEDDING_WARMUP_ON_STARTUP` leaves local `/ready` at503. In local testing, run one
worker without `--reload` to avoid repeatedly loading model weights. Each worker has its own model.

Conversation bypasses retrieval. Tax retrieval traces now separate `query_embedding`, `retrieval_sql`,
`retrieval_rerank`, and `retrieval_expand_context`; cancellation is recorded in the phase outcome. Native
inference already running in a thread cannot be interrupted by a chat deadline and may finish later.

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

Current tax-Q&A context expansion follows effective amendment relations and reserves room for operative
and transitional clauses before optional parent expansion. If this required context cannot be resolved
or fit the budget, the graph returns `insufficient_evidence` with expert routing before generation.
The v5 support checker also checks uncited context for conflicting rules; its evidence IDs and quotes
are validated in code. Missing corpus relations and semantic checker errors remain limitations.

Read-only diagnostics (no embedding/LLM calls, no corpus mutation):

```powershell
.venv/Scripts/python.exe -X utf8 scripts/audit_legal_context.py --on-date 2026-10-23
```

See [the evaluation notes](tests/eval/README.md) and [holdout v2 protocol](tests/eval/HOLDOUT_V2_PROTOCOL.md).
The subsequent 2026-10-24 closeout captured 25 live dev graph outcomes with answer v4/checker v5.
RAGAS-style judging completed only 6 of 13 eligible answers before provider/credit failures; this is not
a complete quality score. The latest report above records failures and pending work.

### Optional JEV experiment

Install `typesafe-sdk==0.7.5` separately (or the `jev` extra in a fresh environment), configure
the existing `OPENROUTER_API_KEY` locally, and explicitly select JEV mode. The adapter uses
`https://openrouter.ai/api` and pins `jev-1.14`; no separate TypeSafe account/key is needed.
Baseline does not call the SDK. Existing quote,
amendment and semantic checks remain; JEV replaces intent/reranking and adds a claim-support gate.
Missing credentials or failed JEV decisions do not silently fall back to baseline.

```powershell
uv pip install --python .venv/Scripts/python.exe "typesafe-sdk==0.7.5"
```

The adapter reads billed `usage.cost` from the raw OpenRouter response, falling back to an explicitly
labelled token-rate estimate. Unknown cost or provider failure stops evaluation before the next question.
Budgets stop before the next question and are not hard invoice caps. The measurement plan contains
the unexecuted full-50 baseline/JEV commands, offline Gemini judging/resume, and free report generation.
RAGAS-style judging is evaluation-only and never runs during chat. The 32 candidate holdout remains
unapproved; the 50-question comparison is descriptive on previously used data, not independent test evidence.

- `tests/eval/golden_qa.jsonl` — format of the golden Q&A set (spec mục 4.6.5).
  `uv run python -m tests.eval.run_eval --base-url http://localhost:8000` scores citation accuracy and
  refusal accuracy against a running service and writes `tests/eval/results.json`.
- `uv run python scripts/smoke_test.py` — real OpenRouter models, in-process: checks the embedding dimension
  returned, ingests the sample document into the dev database and asks three questions.
