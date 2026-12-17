# Phase 5 — GitHub + database ingestion, mapped connector, Connections wizard (`phase-5-github-db-ingestion`)

## What was built

### Backend

- **Encrypted credentials (`apps/common/crypto.py`, `config/settings/test.py`, `.env.example`)**
  - `EncryptedTextField` uses Fernet (`FIELD_ENCRYPTION_KEY`) in `get_prep_value` / `from_db_value`; blank values pass through; missing/invalid key raises `ImproperlyConfigured` only when encrypting/decrypting non-empty values; model `repr`/`str` and API responses never include secrets. Test settings use a dedicated test-only key.
- **Ingestion models (`apps/ingestion/models.py`, migration `0001_initial.py`, `admin.py`)**
  - `DataSourceConnection` (business-scoped; `repo_url`, `branch`, encrypted `repo_token`, optional `db_engine/db_host/db_port/db_name/db_user` + encrypted `db_password`, `db_ssl_mode`, `db_schema`, pipeline `status`, sanitized `error_message`, `has_write_access`, `write_access_warning`, `last_synced_at`, `created_by`), `RepoSnapshot`, `SchemaSnapshot` (`latest_for`), `SchemaMapping` (unique `(connection, concept)`; `config`, `confidence`, `confirmed`, `needs_review`), `IngestionEvent` audit log.
- **Canonical concepts (`apps/ingestion/concepts.py`)**
  - Pydantic `CanonicalSchema/Table/Column/ForeignKey`, `REQUIRED_CONCEPTS`, `OPTIONAL_CONCEPTS`, `ALL_CONCEPTS`, `CANONICAL_STATUSES`, `MappingProposal/ProposedMapping`, `validate_mapping_entries` and `validate_mapping` (unknown concept/duplicate, table/column allowlist against the snapshot, required concept presence, `order_status.config.value_map` canonical keys).
- **Safe clone (`apps/ingestion/clone.py`)**
  - `validate_repo_url` accepts only `https://github.com/<owner>/<repo>[.git][/]`; rejects other hosts/schemes, lookalike hosts, path suffixes, query strings, traversal. `clone_repo` runs `git -c core.symlinks=false -c core.hooksPath=... clone --depth 1 --single-branch --no-tags --branch <branch> <url> <dest>` with `GIT_TERMINAL_PROMPT=0`; token is sent via an `http.extraHeader` authorization value (never in argv/URL/env/logs); enforces `INGESTION_MAX_REPO_MB` (200), `INGESTION_MAX_FILES` (20000), `INGESTION_CLONE_TIMEOUT_SECONDS` (60); skips symlinks; redacts token from error messages; cleanup helper. Nothing in the repo is executed or imported.
- **Stack detection + fixture repos (`apps/ingestion/stack.py`, `backend/tests/fixtures/repos/*`)**
  - Detects Django (manage.py + requirements/pyproject), Node/Prisma/Express/Next/Nest + Sequelize/TypeORM/Mongoose/Knex, Laravel (composer.json + artisan + config/database.php), Rails, Spring, .NET, SQL-only; reads only small text indicators. Fixtures: `node_prisma_shop` (Express + Prisma schema with enum/maps/relations + README/docs), `laravel_sql_shop` (Laravel migration + SQL schema + config), `evil_hooks` (side-effect `setup.py` / `__init__.py`).
- **Code schema parsers (`apps/ingestion/parsers.py`)**
  - Django AST parser (`**/models.py`, skips migrations/tests; AutoField/BigAutoField, implicit `id`, `Meta.db_table`, `db_table`/`db_column`, ForeignKey/OneToOneField → `*_id` + FK relation, `app.Model` refs; no imports), Prisma parser (models, `@@map`, `@map`, enums, `@id/@unique/@default`, `@relation(fields, references)`), SQL parser (`sqlglot` Postgres + MySQL dialect selection; CREATE TABLE columns/PK/unique/FK incl. inline `REFERENCES`; `CREATE TYPE ... AS ENUM`), Laravel migration parser (`Schema::create`, `id/string/text/decimal/integer/bigInteger/boolean/date/dateTime/timestamps/enum/foreignId->constrained`, nullable), LLM fallback `extract_with_llm` sending schema files only (skips `.env`, keys, `.pem`, `secrets*`) with `CanonicalSchema` JSON schema; failures return a conflict note and never crash the pipeline. `extract_code_schema` merges parser outputs.
- **Live DB introspection (`apps/ingestion/introspection.py`)**
  - `DbCredentials`, `build_sqlalchemy_url` (`postgresql+psycopg`, `mysql+pymysql`), `introspect_database` using SQLAlchemy Inspector only inside a read-only session (`SET TRANSACTION READ ONLY` + `SET LOCAL statement_timeout` for PostgreSQL; `SET SESSION TRANSACTION READ ONLY` + `MAX_EXECUTION_TIME` for MySQL/MariaDB), connect timeout; write-access check (`has_write_access`, `WRITE_WARNING` plain message); sanitized `IntrospectionError`.
- **Merge (`apps/ingestion/merge.py`)**
  - `merge_schemas`: live types/nullability win on conflicts while code-only tables/columns and relations are kept; conflicts recorded (`"orders.total: code ... vs live ... — using live"`); `save_schema_snapshot`, `latest_merged_schema`.
- **Mapping proposal (`apps/ingestion/mapping.py`, `heuristics.py`)**
  - Schema-only summary prompt (table/column names/types/PK/FKs/enums — never row data) to the LLM with `MappingProposal` JSON schema; validates concept/table/column/value-map against the snapshot and drops invalid LLM entries; merges over low-confidence (≤0.4) name heuristics (`propose_by_names`) so the pipeline still produces mappings when the LLM is unavailable (warning `IngestionEvent`).
- **Pipeline, repo docs, resync (`apps/ingestion/{pipeline,tasks,docs_import,resync}.py`, `config/celery.py`)**
  - `start_connection_pipeline` resets to `pending`, clears old temp dir and enqueues `run_connection_pipeline_task`; `run_pipeline` moves through `cloning → detecting → extracting → [introspecting] → merging → proposing → mapping_ready` (or `failed` with sanitized message), creating `RepoSnapshot`, `SchemaSnapshot(code/live/merged)`, temporary repo source docs and mappings; records `IngestionEvent`s per step; always cleans the temp repo directory. Without DB config introspection is skipped and mapping uses the code schema.
  - `import_repo_docs`: imports `README*`, `docs/**/*.md`, `*.md`, `openapi.json` (≤1 MB/file, 200 files, 5 MB/import; skips `.git`, `node_modules`, `vendor`, dist/build/venvs) into `KnowledgeSource(kind="repo", name="repo:owner/repo")` + chunked/embedded `Document`s tagged with `commit_sha`; re-import replaces that source's documents.
  - `resync_connection`: same-commit resync skips doc re-import but refreshes schema snapshots; new commit re-imports docs; `flag_stale_mappings` marks mappings whose table/column vanished as `needs_review` and logs a warning event (connection stays confirmed; runtime drift still escalates gracefully).
  - Celery Beat `resync-connections-daily` at 03:00 (`config/celery.py`) → `resync_all_connections` iterates confirmed connections of active businesses.
  - Management command `seed_demo_connection` (also invoked from `seed_demo_support`) creates a mapping-ready demo connection with stack report, merged snapshot and demo mappings.
- **Connections API (`apps/ingestion/{serializers,views,urls}.py`, `config/urls.py`)**
  - `/api/v1/dashboard/connections/` — list (members, plain array), create (owner; validates URL + DB fields; never returns/logs secrets; enqueues pipeline), detail (owner/member; summary + stack report, merged schema snapshot, mappings, repo snapshot meta, events), `POST {id}/mapping/` (owner validation against merged snapshot allowlist; 400 `{errors}`; rejected once confirmed), `POST {id}/confirm/` (all required concepts + allowlist + value maps; marks mappings confirmed and connection `confirmed`), `POST {id}/resync/` (re-enqueues, keeps mappings).
- **Mapped connector + registry integration (`apps/chat/connectors/{mapped_db,registry,base}.py`, `tools.py`, `apps/tickets/escalation.py`)**
  - `MappedDatabaseConnector` reads only confirmed `SchemaMapping` rows whose tables/columns exist in the latest merged `SchemaSnapshot`; builds SQL exclusively with SQLAlchemy Core `Table`/`select().where(col == bindparam(...))` (`limit(1|5)`, expanding `IN`); runs each query in a read-only transaction with statement timeout; maps `order_status` via `value_map` (unknown statuses preserved as readable labels); Decimal-safe totals; phone normalization matching in Python limited to 2000 customer rows; product search uses bound `LIKE LOWER(...)` params; engine cached per connection with `dispose_engine`/`close`.
  - `MappingDriftError` for missing/dropped tables/columns or invalid totals, `ConnectorUnavailable` for SQL errors; `execute_tool` converts both to `{"error": "connector_unavailable", ...}` with flag `connector_error`; `should_escalate` returns `("other", "high")`; the bot replies with the localized escalation message and creates a high-priority ticket.
  - `registry.get_connector` prefers a confirmed mapped connection over the demo-store connector; otherwise demo store → Noop.
  - `overview/` now computes `has_confirmed_connection` from confirmed `DataSourceConnection` rows.

### Dashboard (Connections wizard)

- **`dashboard/src/api/connections.ts`** — typed API client; always sends the stored business id; shared `ALL_CONCEPTS`, `STATUS_LABEL_KEYS`, `REPO_URL_PATTERN`.
- **`dashboard/src/features/connections/`**
  - `ConnectionsPage.tsx`: loads connections, owner-only create/edit/resync controls, agent read-only notice, empty/loading/error states, opens wizard for new or existing connections.
  - `ConnectionWizard.tsx`: 4-step stepper (Repository → Database → Review mapping → Go live); repo URL validation before continuing, password-masked token/password inputs, optional DB form with read-only helper text, creates connection and polls detail every 2 s while active, step progress (`Clone → Detect stack → Extract schema → Introspect DB → Merge → Propose mapping`), sanitized failure state with Retry scan, mapping edit/save/confirm, test-question step handoff.
  - `StackBadges.tsx`: language/framework/ORM/database badges + evidence text.
  - `DbHealthCheck.tsx`: "Read-only user ✓" or warning card with `write_access_warning`.
  - `MappingTable.tsx` / `MappingRow.tsx`: editable concept rows (table select, column select limited to snapshot columns, confidence High/Medium/Low badge, `needs_review` badge, inline client validation + server errors, order_status value-map editor with "raw → canonical" chips), Save mapping + Confirm mapping.
  - `TestQuestionStep.tsx`: suggested questions (EN + Bangra "আমার অর্ডার কোথায়?"), posts `/dashboard/test-chat/`, shows reply and `needs_human` escalation note, Done.
  - `ConnectionList.tsx`: connection cards with status badges, branch/db info, sanitized error, last synced date, Review/Open, Resync (loading state); empty state CTA.
- **Routing/i18n/scripts:** `/connections` route now renders `ConnectionsPage`; full EN + বাংলা copy for all connections strings (`dashboard/src/lib/i18n.ts`); `scripts/screenshots.ts` adds `connections` and `connection-mapping` screens; `scripts/axe.ts` checks `/connections` and the open mapping wizard view.

## Verification

| Gate | Result |
|---|---|
| Backend `pytest` | **345 passed, 3 skipped** (Phase 5 adds 122 tests across 13 files; skips are the MySQL-only test without `TEST_MYSQL_URL` and two Windows symlink tests) |
| Backend `ruff check .` / `black --check .` / `manage.py check` / `makemigrations --check --dry-run` | clean / no changes |
| Dashboard `lint` / `typecheck` / `build` | clean; build succeeds |
| Dashboard `test` | **36 passed** (9 files; 10 new ConnectionsPage tests) |
| `node scripts/check_tokens.mjs` / `py -3.12 scripts/check_contrast.py` | passed |
| `npx tsx scripts/axe.ts` (`DASHBOARD_URL=http://localhost:5173`) | **zero serious/critical violations** across 375/1280 px × light/dark × EN/BN on `/`, `/inbox`, `/knowledge-gaps`, `/knowledge`, `/analytics`, `/connections` list and mapping-review wizard |
| `npx tsx scripts/screenshots.ts` | **96 screenshots** (24 new connection screenshots at `docs/screenshots/dashboard/{en,bn}/{light,dark}/{connections,connection-mapping}-{375,768,1280}.png`) |

### How "Where is my order?" was verified against a mapped DB

- Backend test `tests/test_mapped_connector.py::test_bot_answers_where_is_my_order_against_mapped_db` runs the full chat pipeline (`send_message`) against Postgres fixture tables (`ns_customers/ns_products/ns_orders/ns_order_items`) created from the fixture schema: scripted LLM tool call `get_order_status(order_ref="ORD-2026-000101", phone_last4="5678")` → `MappedDatabaseConnector.get_order` (bound parameters, read-only session, `completed → delivered` value map) → tool returns verified summary + `order_card` → final JSON answer; asserts reply, order card status `delivered`, no ticket, and `ToolCallLog`.
- Other mapped connector tests cover normalized phone/email listing, bound-parameter SQL capture, NULL total → graceful `connector_unavailable`, unknown status label, allowlist rejection, registry preference and drift → high-priority escalation ticket.
- Frontend `ConnectionsPage.test.tsx` covers the wizard test-question step (`POST /dashboard/test-chat/`) showing reply/escalation note.

## New / changed environment variables (`.env.example`)

- `FIELD_ENCRYPTION_KEY` — Fernet key for `repo_token` and `db_password` (generate with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`; test settings carry a test-only key).
- `INGESTION_MAX_REPO_MB=200`, `INGESTION_MAX_FILES=20000`, `INGESTION_CLONE_TIMEOUT_SECONDS=60`, `INGESTION_DB_STATEMENT_TIMEOUT_MS=5000`.
- `TEST_MYSQL_URL` — optional MySQL/MariaDB integration-test URL (blank locally → skipped; CI sets a MySQL 8.4 service URL).
- `pymysql` added to `backend/requirements/dev.txt`.

## Commands

```powershell
# Backend setup / migrate / seed
cd backend
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py seed_demo_store --reset
.\.venv\Scripts\python manage.py seed_demo_support     # also seeds the mapping-ready demo connection
.\.venv\Scripts\python manage.py runserver 8001

# Celery worker + beat (for real ingestion jobs in dev)
.\.venv\Scripts\celery -A config worker -l info
.\.venv\Scripts\celery -A config beat -l info

# Tests & gates
.\.venv\Scripts\python -m pytest --disable-warnings
.\.venv\Scripts\python -m ruff check .; .\.venv\Scripts\python -m black --check .
.\.venv\Scripts\python manage.py check; .\.venv\Scripts\python manage.py makemigrations --check --dry-run

# Dashboard
cd ..
npm.cmd run dev --workspace dashboard
npm.cmd run lint --workspace dashboard; npm.cmd run typecheck --workspace dashboard; npm.cmd run test --workspace dashboard; npm.cmd run build --workspace dashboard
node scripts/check_tokens.mjs; py -3.12 scripts/check_contrast.py
$env:DASHBOARD_URL='http://localhost:5173'; npx.cmd tsx scripts/axe.ts; npx.cmd tsx scripts/screenshots.ts
```

### curl walkthrough (auth + `X-Business-ID` required)

```bash
BASE=http://localhost:8001/api/v1/dashboard
# 1. Create a connection (owner). Add db_engine/db_host/db_port/db_name/db_user/db_password for live introspection.
curl -X POST "$BASE/connections/" -H "Authorization: Bearer $ACCESS" -H "X-Business-ID: $BUSINESS_ID" \
  -H "Content-Type: application/json" \
  -d '{"repo_url":"https://github.com/acme/node-prisma-shop","branch":"main"}'
# 2. Poll status/detail (stack_report, schema_snapshot, mappings)
curl "$BASE/connections/$ID/" -H "Authorization: Bearer $ACCESS" -H "X-Business-ID: $BUSINESS_ID"
# 3. Edit mapping before confirm
curl -X POST "$BASE/connections/$ID/mapping/" -H "Authorization: Bearer $ACCESS" -H "X-Business-ID: $BUSINESS_ID" \
  -H "Content-Type: application/json" -d '{"mappings":[{"concept":"orders","table_name":"orders","column_name":"id","confidence":0.9}]}'
# 4. Confirm (all required concepts must be mapped)
curl -X POST "$BASE/connections/$ID/confirm/" -H "Authorization: Bearer $ACCESS" -H "X-Business-ID: $BUSINESS_ID"
# 5. Resync (keeps confirmed mappings; drift marks needs_review)
curl -X POST "$BASE/connections/$ID/resync/" -H "Authorization: Bearer $ACCESS" -H "X-Business-ID: $BUSINESS_ID"
```

## Known limitations / rulings

- SQLite introspection is not enabled for connection creation (generic read-only helper exists, UI/API expose `sqlite` only as an unused option; PostgreSQL + MySQL/MariaDB verified).
- MySQL/MariaDB live tests are gated on `TEST_MYSQL_URL`; local runs skip them (CI provides a MySQL 8.4 service). MariaDB shares the MySQL driver path; version detection is implemented in `_open_readonly_connection`.
- Code parsers cover Django, Prisma, SQL and Laravel directly; Sequelize/TypeORM/Mongoose (and unknown dialects) use the LLM fallback, which requires a configured provider — if unavailable, mapping falls back to name heuristics at confidence ≤0.4 and the pipeline continues.
- The Celery orchestration is a single `run_connection_pipeline_task` that performs all statuses in-process and records per-step `IngestionEvent`s (instead of one Celery task per step); API tests/eager mode exercise it synchronously and the dashboard polls the same statuses.
- `DataSourceConnection` writes are owner-only; reads (list/detail) are allowed to agents so the dashboard can show a read-only notice.
- `resync` marks drifted mappings `needs_review` and leaves the connection `confirmed`; at query time the mapped connector raises `MappingDriftError` for drifted concepts → the bot escalates politely rather than returning wrong data.
- Phone matching in `list_recent_orders` scans up to 2000 customer rows in Python after a schema-only query (bounded, no dynamic SQL).
- Provisioning a real GitHub repo with unknown private-repo credentials relies on the pipeline's sanitized `failed` state; tests use fake `git` runners and fixture-copied repos (no network access in tests).

## Files created or changed in this phase

```text
.env.example
.github/workflows/ci.yml
backend/apps/chat/connectors/__init__.py
backend/apps/chat/connectors/base.py
backend/apps/chat/connectors/mapped_db.py
backend/apps/chat/connectors/registry.py
backend/apps/chat/tools.py
backend/apps/common/crypto.py
backend/apps/ingestion/__init__.py
backend/apps/ingestion/admin.py
backend/apps/ingestion/apps.py
backend/apps/ingestion/clone.py
backend/apps/ingestion/concepts.py
backend/apps/ingestion/docs_import.py
backend/apps/ingestion/heuristics.py
backend/apps/ingestion/introspection.py
backend/apps/ingestion/management/__init__.py
backend/apps/ingestion/management/commands/__init__.py
backend/apps/ingestion/management/commands/seed_demo_connection.py
backend/apps/ingestion/mapping.py
backend/apps/ingestion/merge.py
backend/apps/ingestion/migrations/__init__.py
backend/apps/ingestion/migrations/0001_initial.py
backend/apps/ingestion/models.py
backend/apps/ingestion/parsers.py
backend/apps/ingestion/pipeline.py
backend/apps/ingestion/resync.py
backend/apps/ingestion/serializers.py
backend/apps/ingestion/stack.py
backend/apps/ingestion/tasks.py
backend/apps/ingestion/urls.py
backend/apps/ingestion/views.py
backend/apps/tickets/escalation.py
backend/apps/tickets/management/commands/seed_demo_support.py
backend/apps/tickets/views.py
backend/config/celery.py
backend/config/settings/base.py
backend/config/settings/test.py
backend/config/urls.py
backend/requirements/dev.txt
backend/tests/fixtures/repos/evil_hooks/__init__.py
backend/tests/fixtures/repos/evil_hooks/setup.py
backend/tests/fixtures/repos/laravel_sql_shop/artisan
backend/tests/fixtures/repos/laravel_sql_shop/composer.json
backend/tests/fixtures/repos/laravel_sql_shop/config/database.php
backend/tests/fixtures/repos/laravel_sql_shop/database/migrations/2024_01_01_create_orders.php
backend/tests/fixtures/repos/laravel_sql_shop/database/schema.sql
backend/tests/fixtures/repos/node_prisma_shop/README.md
backend/tests/fixtures/repos/node_prisma_shop/docs/shipping.md
backend/tests/fixtures/repos/node_prisma_shop/package.json
backend/tests/fixtures/repos/node_prisma_shop/prisma/schema.prisma
backend/tests/ingestion_helpers.py
backend/tests/test_connections_api.py
backend/tests/test_ingestion_clone.py
backend/tests/test_ingestion_models.py
backend/tests/test_ingestion_pipeline.py
backend/tests/test_ingestion_security.py
backend/tests/test_introspection.py
backend/tests/test_mapped_connector.py
backend/tests/test_mapping_proposal.py
backend/tests/test_repo_docs_import.py
backend/tests/test_resync.py
backend/tests/test_schema_merge.py
backend/tests/test_schema_parsers.py
backend/tests/test_stack_detection.py
dashboard/src/App.tsx
dashboard/src/api/connections.ts
dashboard/src/features/connections/ConnectionList.tsx
dashboard/src/features/connections/ConnectionWizard.tsx
dashboard/src/features/connections/ConnectionsPage.test.tsx
dashboard/src/features/connections/ConnectionsPage.tsx
dashboard/src/features/connections/DbHealthCheck.tsx
dashboard/src/features/connections/MappingRow.tsx
dashboard/src/features/connections/MappingTable.tsx
dashboard/src/features/connections/StackBadges.tsx
dashboard/src/features/connections/TestQuestionStep.tsx
dashboard/src/lib/i18n.ts
docs/API.md
docs/phases/phase-5-github-db-ingestion.md
docs/screenshots/dashboard/{en,bn}/{light,dark}/{connections,connection-mapping}-{375,768,1280}.png
scripts/axe.ts
scripts/screenshots.ts
```
