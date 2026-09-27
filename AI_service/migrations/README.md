# Migrations

Alembic, async engine. Only AI Service tables live here (`legal_*`, `tax_rules`, `tax_alerts`, `alert_feedback`,
`chat_*`, `ai_*`, `forecasts`, `restock_suggestions`, `pricing_suggestions`). Business tables stay owned by Spring Boot.

```powershell
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "describe change"
```

`0001_init` is frozen explicit DDL: it enables the `vector` extension and creates every table and index, including
the HNSW cosine index on `legal_chunks.embedding` (vector(1024)) and the GIN index on the generated `content_tsv`.
Never edit it; add a new revision (`--autogenerate`) for every model change.
