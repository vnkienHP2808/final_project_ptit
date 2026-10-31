# AI database contract

The AI database has 23 application tables at Alembic revision `0009` (21 at `0008`).
The standalone bootstrap SQL is `../db/ai_schema.sql`; it is for empty databases only.
`erp` and `ai` are separate databases. Each deployment serves one company.
User/product/variant/supplier IDs are BIGINT logical references to ERP, not physical
cross-database foreign keys. AI-owned IDs are UUID except chat session IDs and setting keys.

| Area | Tables | Purpose |
|---|---|---|
| Legal corpus | legal_documents, legal_document_versions, legal_document_relations, legal_chunks, legal_admin_audit | Current document metadata, source snapshots, clause relations, searchable/cited chunks, reviewer audit log |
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
`status` is `staged` (draft, never read by chat)/`active`/`superseded`/`archived`; `document_version_id` ties each chunk to the source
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

## Legal corpus administration (revision 0008)

`legal_documents.status` is one of `pending, in_review, active, superseded, expired, failed, rejected, withdrawn`
(CHECK `ck_legal_documents_status`). `active_version_id` points at the published version whose chunks are
`active`; the composite foreign key `(active_version_id, id)` keeps it inside the same document. The migration
fills it with the highest version of every document that has active chunks.

`legal_document_versions.review_status` is `ingesting → in_review → published | rejected`, or `ingesting →
failed`; legacy rows are `published`. A partial unique index allows one `ingesting`/`in_review` version per
document. `pending_relations` holds relations declared with a draft and applied only on publish;
`ingest_report` holds structure counts, warnings and the failure code; `file_hash` is the SHA-256 of the uploaded
file, unique among versions that are not `rejected`/`failed` (`uq_legal_versions_file_hash`), distinct from
`content_hash` (metadata + chunk fingerprint used for idempotent re-ingestion). `uploaded_by`, `published_by` are
Spring Boot `users.id`.

Draft chunks are `staged`; retrieval reads only `active` chunks of `active` documents (unchanged). A document
replaced or repealed through the admin keeps `status='active'` and gets an exclusive `effective_to`, like the
corpus catalog does, so it still answers questions dated before its end; "superseded"/"expired" shown to
reviewers is computed from incoming relations whose date has passed and from `effective_to`. Publishing swaps
the document's `active` chunks to `superseded` and the version's `staged` chunks to `active` in one transaction;
rollback re-activates an older version's `superseded`/`archived` chunks without re-embedding. Published chunks are
never deleted; only `staged` chunks of a rejected or deleted draft are.

`legal_admin_audit` is append-only (`actor_id`, `actor_roles`, `action`, `document_id`, `version_id`, `before`,
`after`, `reason`, `created_at`). Document/version ids are logical references so the log survives deleting a
draft. Downgrading 0008 drops the log and the review columns; restore a backup instead on a populated database.

## Calculator rules (revision 0009, added 29/10/2026)

Revision `0009_cit_calculator` adds two tables (23 application tables at `0009`); it only adds tables and does
not touch existing data. It is NOT applied to the real `ai` database yet; the user must approve it.

`calculator_rules` holds one versioned calculator parameter per row: `tax_type` (CHECK `CIT`), `rule_key`
(e.g. `cit.rate.standard`, `cit.rate.tier_15`), `value` NUMERIC(20,6) (null for exclusion/formula rows), `unit`
(`rate|vnd|none`), `conditions` JSONB (validated on write), `period_from`/`period_to` (tax years, `period_to`
nullable and >= `period_from`), `legal_document_id` (FK RESTRICT), `verified_version_id` (composite FK
`(verified_version_id, legal_document_id)` to `legal_document_versions(id, document_id)`),
`verified_relation_ids` JSONB, `structure_path`, `chunk_id` (FK RESTRICT), `source_quote` (verbatim text that must
exist in the cited chunk), `status` (`active|needs_reverification|retired`), `review_reason`, `verified_by/at`,
`created_by/at`, `updated_at`. Two active rows of the same `rule_key` may not overlap in period; this is checked in
the writing transaction under an advisory lock on `hashtext(rule_key)` (no `btree_gist`). Rows are never deleted,
because saved answers keep `rule_ids`.

`calculator_rule_audit` is append-only (`actor_id`, `actor_roles`, `action` `create|confirm|retire|flag`, `rule_id`
as a logical reference, `before`, `after`, `reason`, `created_at`). It is separate from `legal_admin_audit`, whose
`document_id` is NOT NULL. Downgrading 0009 drops both tables.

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
