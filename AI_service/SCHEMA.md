# AI database contract

The AI database has 19 application tables at Alembic revision `0005`.
The standalone bootstrap SQL is `../db/ai_schema.sql`; it is for empty databases only.
`erp` and `ai` are separate databases. Each deployment serves one company.
User/product/variant/supplier IDs are BIGINT logical references to ERP, not physical
cross-database foreign keys. AI-owned IDs are UUID except chat session IDs and setting keys.

| Area | Tables | Purpose |
|---|---|---|
| Legal corpus | legal_documents, legal_document_versions, legal_document_relations, legal_chunks | Current document metadata, source snapshots, clause relations, searchable/cited chunks |
| Tax checks | tax_rules, tax_alerts, tax_alert_citations, alert_feedback | Effective rules, input snapshots, relational evidence, accountant decisions |
| Conversations | chat_sessions, chat_messages, chat_citations, chat_reviews | Messages, stable evidence, feedback, explicit review history |
| Execution | ai_jobs, ai_traces, ai_settings | Work lifecycle, model metrics, persisted configuration |
| Inventory intelligence | forecasts, forecast_points, restock_suggestions, pricing_suggestions | Per-SKU results, daily intervals, purchase/price decisions |

```mermaid
erDiagram
    legal_documents ||--o{ legal_document_versions : versions
    legal_document_versions ||--o{ legal_chunks : source
    legal_documents ||--o{ legal_document_relations : relations
    legal_document_versions ||--o{ tax_rules : basis
    legal_chunks ||--o{ chat_citations : evidence
    legal_chunks ||--o{ tax_alert_citations : evidence
    chat_sessions ||--o{ chat_messages : contains
    chat_messages ||--o{ chat_citations : cites
    chat_messages ||--o{ chat_reviews : reviews
    tax_alerts ||--o{ tax_alert_citations : cites
    tax_alerts ||--o{ alert_feedback : decisions
    ai_jobs ||--o{ tax_alerts : scan
    ai_jobs ||--o{ ai_traces : execution
    ai_jobs ||--o{ forecasts : forecasts
    forecasts ||--o{ forecast_points : daily
    forecasts ||--o{ restock_suggestions : restock
    forecasts ||--o{ pricing_suggestions : pricing
```

## Legal evidence and effectivity

All end dates are exclusive: an interval is `[effective_from, effective_to)`.
An unspecified boundary is open-ended. Chunk dates allow narrower clause effectivity
than the document. Relations can store affected structure paths and their effective date.
The pipeline currently applies full-document replacement; clause-specific amendment
management must populate those fields explicitly. Retrieval filters both document and chunk dates.

Chunk columns (`legal_chunks`): `level` is `dieu` (whole Article, parent context, no embedding),
`khoan` (clause, the searchable and cited unit, embedded) or `bieu_mau` (form text, not embedded).
`status` is `active`/`superseded`/`archived`; `document_version_id` ties each chunk to the source
version it came from; `effective_from`/`effective_to` are the chunk-level validity window.
Revision `0005` only adds indexes on foreign keys (`ai_traces.job_id`, `chat_reviews.corrected_message_id`,
`legal_chunks.parent_chunk_id`, `tax_alerts.job_id`, `tax_rules.legal_document_id`); it changes no data.

Re-ingestion computes a SHA-256 fingerprint of source metadata and chunk content/model tags.
Identical ingestion reuses the existing chunks. Changed ingestion creates a new version,
archives older active chunks and retains citation links and quotes. Cited chunks cannot
be physically deleted (`RESTRICT`). Source version metadata includes the original MinIO
key; uploaded object keys must be unique and never overwritten. Version rows and review
history are append-only application records; administrators must not edit them in SQL.
Approved answers with changed active sources return to review; active rules referencing
the old version are disabled. Related open tax alerts with normalized citations become stale.

Legacy versions are explicitly marked `metadata_snapshot.legacy=true`: they preserve what
was available at upgrade time, not unavailable historical source files. Existing NULL citation
links cannot be reconstructed. Legacy review timestamps are retained but never interpreted
as approval/rejection, because the old schema did not record that distinction.

## Review and tax workflows

Messages record `unreviewed/pending/approved/rejected` and the review reason.
`chat_reviews` preserves each decision; an edited expert message links back through
`reply_to_message_id`. A rejected answer requires a reason. Edited legal answers require
their own citations; review verifies that their quotes belong to active source chunks.
Approving one answer does not clear other pending answers in the same conversation.
Use `POST /ai/chat/{session}/messages/{message}/feedback` for user feedback.
`expert-review` also accepts `reason` and `citations`.

Tax rules store applicability dates, conditions and a source version. Alerts store the
product update timestamp, input snapshot and input fingerprint. Future scan handlers must
populate these fields and `tax_alert_citations` in one transaction, and compare the source
product timestamp before applying an accountant's decision. The partial unique index prevents
duplicate open alerts for the same product and fingerprint, while preserving resolved history.
Legacy NULL fingerprints are deliberately retained; writers must set a fingerprint for new scans.

## Forecast and configuration writers

Forecasts and suggestions require `variant_id`; stock is aggregated across warehouses as
specified in UC25. Link newly generated results to their job and input snapshots. Unique
keys prevent duplicate results per job/SKU/horizon. Forecast totals store 7/14/30-day demand;
`forecast_points` stores the date and interval of each daily prediction. Quantity bounds,
prices, confidence and progress have CHECK constraints. Restock/price feedback retains who,
when and why the suggestion was handled. Existing legacy job links may remain NULL.

`ai_settings` stores JSON objects such as `{"amount": 50, "currency": "USD"}` for a monthly
budget. This provides storage, not automatic runtime application: settings APIs, budget
notifications and the tax/forecast worker handlers remain separate implementation work.

## Upgrade and verification

1. Back up the `ai` database with `pg_dump -Fc`, and back up referenced MinIO objects.
2. Check `forecasts`, `restock_suggestions`, and `pricing_suggestions` for NULL `variant_id`.
   Supply a verified ERP mapping first. A product ID is not a variant ID.
3. Check existing effectivity windows, confidence/progress and duplicate document relations.
   Invalid existing records cause migration failure and a transaction rollback.
4. Run `uv run alembic upgrade head` from `AI_service`. Never edit revisions `0001`–`0005`.
5. Run tests and `alembic check`, and inspect PostgreSQL CHECK constraints. Backups should
   restore with `pg_restore` into a separate database before replacing the active database.

Downgrading removes the new version/review/forecast history; do not downgrade a populated
installation as a routine rollback. Restore a verified backup when history must be preserved.
For ERP prerequisites and the read-only account, see `../db/README.md`.

The schema supports all project AI data domains. The tax scan/forecast workers and their
frontend/business endpoints are still unfinished; database completion does not implement them.
