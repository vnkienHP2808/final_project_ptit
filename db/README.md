# Database ownership and ERP upgrades

The application uses two databases: `erp` owned by Spring Boot, and `ai` owned by
the AI Service. Never run Alembic against `erp` or the ERP SQL scripts against `ai`.
There are no physical foreign keys between databases; ERP IDs in AI tables are
logical references. Each installation serves one company.

New ERP installations run `init.sql` followed by `migrations/002_ai_inputs.sql`.
The root Compose file mounts both scripts automatically. Existing volumes are not
reinitialized: back up the ERP database and execute the second file explicitly
with `psql -v ON_ERROR_STOP=1 -d erp -f db/migrations/002_ai_inputs.sql`.
The script is transactional and can be run repeatedly. Existing chat tables are
retained for data preservation, but only AI Service chat tables receive new data.

The migration adds normalized categories while preserving `products.category` for
older clients. New clients should use `category_id`. It also adds descriptions,
company tax context, tax classification/effectivity, supplier lead time and sales
indexes. Set `company_info.business_type`, `vat_method`, `main_industry` explicitly.
`UNKNOWN` is not a tax-method assumption. Classify each `LEGACY_*` tax category
with a meaningful code and treatment; a 0 rate cannot distinguish zero-rated,
exempt and non-declarable transactions. Lead time stays NULL until configured.
Effectivity windows use an exclusive `effective_to` date.

Provision a dedicated `ai_reader` login with a password supplied outside SQL/source
control. Re-run `002_ai_inputs.sql` after provisioning to grant SELECT only on AI
input tables. Do not grant writes, superuser, schema ownership, or access to users,
customers, employees, payroll or attendance. Set `ERP_READ_DATABASE_URL` to its
connection URL. `ERPDataTool` also uses read-only database transactions.
The stock ledger contract is signed quantities (OUT/TRANSFER_OUT negative), and
sales forecasts use completed invoices, subtract returns and fill missing days
with zero. Daily net demand below zero is clipped to zero for forecasting.

The root PostgreSQL image now includes pgvector while keeping PostgreSQL major
version 15, so existing PostgreSQL 15 volumes are not silently upgraded to 16.
The separate AI dev Compose uses PostgreSQL 16. Both bind port 5433: choose one
server, or change the published port and both connection URLs. Do not run both
on the same host port. AI migrations require the vector extension and HNSW support.

AI schema and migration instructions are in `../AI_service/SCHEMA.md`.

For a new empty AI database, `ai_schema.sql` is a complete bootstrap generated
from Alembic revision `0004`, including the Alembic revision stamp. Run it using
`psql -v ON_ERROR_STOP=1 -d ai -f db/ai_schema.sql`. Use Alembic for an existing
database; never load the bootstrap into a populated database. Regenerate this file
from `alembic upgrade head --sql` whenever a later migration is added.
