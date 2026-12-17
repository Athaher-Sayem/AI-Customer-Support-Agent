# Phase 2 — Knowledge base and RAG chat (`phase-2-knowledge-rag-chat`)

## What was built

- **Tenants and strict scoping:** `Business`, `BusinessMember` (owner/agent), `WidgetKey`; `BusinessScopedModel` / `BusinessScopedQuerySet.for_business()`; `X-Business-ID` header resolved by `IsBusinessMember` / `IsBusinessOwner`; business onboarding API (`GET/POST /api/v1/businesses/`, `GET /api/v1/businesses/{id}/`, default widget key + owner membership created on signup, unique auto-slug with suffixes).
- **LLM layer (`apps/common/llm.py`):** OpenAI-compatible `LLMClient` (`chat(messages, tools, json_schema)`, `stream_chat`) with `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` env config (default OpenCode Go `https://opencode.ai/inference/go/openai/v1`, `deepseek-v4.1-flash`). Always sends `x-opencode-session` (OpenCode Go rejects chat calls without it). Pydantic-validated JSON output with one retry, `LLMOutputError` after second failure, `LLMNotConfiguredError` when key is blank, `LLMRequestError` with safe messages. Manual live check command: `python manage.py llm_smoke`. Tests mock via `FakeLLMClient`.
- **Embedding layer (`apps/common/embeddings.py`):** `EmbeddingClient` (`embed_texts`, `embed_query`), API provider (`text-embedding-3-small`, `dimensions=EMBEDDING_DIM=1024`, key falls back to `LLM_API_KEY`) as default, optional `local` provider (`BAAI/bge-m3`, lazily imports `sentence-transformers` from `requirements/embeddings-local.txt`), dimension guard. Deterministic `FakeEmbedder` used in tests.
- **Knowledge models + pgvector:** `KnowledgeSource`, `Document` (status + progress stage for UI steps), `FAQEntry`, `Chunk` (exactly-one-owner check constraint document XOR faq). Migration `0001_enable_vector` enables `vector` extension; `0002_initial` creates tables with HNSW index (`chunk_embedding_hnsw`, cosine ops) and GIN full-text index (`chunk_text_gin`).
- **Ingestion pipeline:** PDF (`pypdf`, page numbers), DOCX (`python-docx`), TXT/MD UTF-8; sentence-aware chunker (~500 tokens, 80 overlap, splits Bangla on `।` as well as `.?!`, language labels bn/en/mixed, token-counted with `tiktoken`); Celery task `process_document_task` sets status/stage (`pending→processing→ready|failed`, stage `uploaded→reading→understanding→ready|failed`), embeds and bulk-creates chunks, stores sanitized error messages. CSV upload parses `question_en,question_bn,answer_en,answer_bn` rows into FAQs + embedded FAQ chunks (all-or-nothing on validation errors). Knowledge manager APIs under `/api/v1/dashboard/`: documents upload/list/detail/delete (file removed from storage), FAQs CRUD (create/update re-syncs chunk in place, delete removes chunk via cascade); mutations owner-only, reads member-only, all business-scoped.
- **Hybrid retrieval:** vector similarity (cosine distance via pgvector, filtered by `RAG_MIN_SIMILARITY`) + Postgres full-text (`simple` config, exact `tsvector @@ tsquery` match — see ruling) merged with reciprocal rank fusion (`score = Σ 1/(60 + rank)`); returns `RetrievedChunk` with chunk id, text, source title, page, RRF score, vector similarity. All lookups business-scoped.
- **Chat models + public API:** `Conversation` (public UUID, hashed session token, status, language, failed attempts, verified order refs, visitor meta), `Message` (role, content, language, `sources`, `confidence`, `answerable`, `needs_human`, `ui`, `feedback`, `sender_name`). Widget-key permission + session-token hashing/check. Endpoints:
  - `POST /api/v1/chat/sessions/` (`X-Widget-Key`) → `{id, session_token, greeting, language}`
  - `POST /api/v1/chat/sessions/{id}/messages/` (`X-Widget-Key`, `X-Session-Token`) → reply JSON
  - `GET /api/v1/chat/sessions/{id}/messages/?after=<id>` → poll messages
- **RAG engine:** system prompt with rules + `<context>` passages; answers ONLY from context; structured `AgentAnswer` JSON (`answer, answerable, confidence, language, source_chunk_ids`) validated with Pydantic (LLMClient retries once; RAG also retries once for scripted clients; second failure → escalation); confidence threshold (`RAG_MIN_CONFIDENCE`); provenance sources resolved only from retrieved chunks (fallback top retrieved chunk when citations omitted); graceful escalation on blank key/provider errors/unanswerable/low confidence/no retrieval (LLM skipped when no context); canned localized messages (BN/EN/Banglish); `send_message` persists customer + bot messages with sources/confidence/answerable/needs_human; history (last 12 messages) passed to the model.

## New environment variables (all present in `.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `LLM_BASE_URL` | `https://opencode.ai/inference/go/openai/v1` | OpenAI-compatible provider URL |
| `LLM_API_KEY` | blank (put real key only in untracked `.env`) | LLM provider key |
| `LLM_MODEL` | `deepseek-v4.1-flash` | Model id (change here for another provider/model) |
| `LLM_MODELS_URL` | `https://opencode.ai/inference/go/v1/models` | Models list for `llm_smoke` |
| `LLM_TIMEOUT_SECONDS` | `60` | HTTP timeout |
| `EMBEDDING_PROVIDER` | `api` | `api` (default, small Docker image) or `local` |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | API embedding model (local: `BAAI/bge-m3`) |
| `EMBEDDING_DIM` | `1024` | Vector dimensions (baked into migration; change requires new migration) |
| `EMBEDDING_API_BASE_URL` | `https://opencode.ai/inference/go/openai/v1` | Embeddings endpoint |
| `EMBEDDING_API_KEY` | blank → falls back to `LLM_API_KEY` | Embeddings key |
| `RAG_TOP_K` | `5` | Top chunks sent to the model |
| `RAG_MIN_SIMILARITY` | `0.30` | Vector candidate threshold |
| `RAG_MIN_CONFIDENCE` | `0.55` | Below this → escalate to human |
| `UNANSWERED_CLUSTER_SIMILARITY` | `0.85` | (used in Phase 4 clustering) |
| `KNOWLEDGE_MAX_UPLOAD_MB` | `10` | Upload size limit |

## How to run locally

```powershell
docker compose up -d db redis
cd backend
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py runserver 8001   # API
# in a second terminal (for async document processing; tests use eager Celery)
.\.venv\Scripts\python -m celery -A config worker -l info
```

Manual live checks performed with the key from untracked `.env` (not in tests):

- `.\.venv\Scripts\python manage.py llm_smoke` → `Model deepseek-v4.1-flash is available... Reply: ok` with real usage/billing metadata (`billing_source: go`).
- `get_embedding_client().embed_query("test")` → 1024-dim vector from `text-embedding-3-small`.

## curl examples

```bash
# Register / login
curl -X POST http://localhost:8001/api/v1/auth/register/ -H "Content-Type: application/json" \
  -d "{\"email\":\"me@shop.com\",\"password\":\"V7t!qR2mZx9#\",\"full_name\":\"Shop Owner\"}"
# -> access token + user id; create business (default widget key created)
curl -X POST http://localhost:8001/api/v1/businesses/ -H "Authorization: Bearer <access>" \
  -H "Content-Type: application/json" -d "{\"name\":\"My Shop\",\"name_bn\":\"আমার দোকান\"}"
# Use X-Business-ID from response, widget key from Django admin/shell for now (Phase 6 exposes it in dashboard)
curl -X POST http://localhost:8001/api/v1/dashboard/documents/ \
  -H "Authorization: Bearer <access>" -H "X-Business-ID: 1" -F "file=@policy.txt" -F "title=Return Policy"
curl http://localhost:8001/api/v1/dashboard/documents/1/ -H "Authorization: Bearer <access>" -H "X-Business-ID: 1"
# FAQ CRUD
curl -X POST http://localhost:8001/api/v1/dashboard/faqs/ -H "Authorization: Bearer <access>" \
  -H "X-Business-ID: 1" -H "Content-Type: application/json" \
  -d "{\"question_en\":\"Do you deliver?\",\"answer_en\":\"Yes, within 3 days.\"}"
# CSV of FAQs
curl -X POST http://localhost:8001/api/v1/dashboard/documents/ -H "Authorization: Bearer <access>" \
  -H "X-Business-ID: 1" -F "file=@faqs.csv"
# Public widget chat
curl -X POST http://localhost:8001/api/v1/chat/sessions/ -H "X-Widget-Key: wk_..." \
  -H "Content-Type: application/json" -d "{\"locale\":\"bn\"}"
# -> {id, session_token, greeting, language}
curl -X POST http://localhost:8001/api/v1/chat/sessions/<id>/messages/ \
  -H "X-Widget-Key: wk_..." -H "X-Session-Token: <token>" -H "Content-Type: application/json" \
  -d "{\"text\":\"আপনাদের রিটার্ন পলিসি কী?\"}"
curl "http://localhost:8001/api/v1/chat/sessions/<id>/messages/?after=0" \
  -H "X-Widget-Key: wk_..." -H "X-Session-Token: <token>"
```

## Gates (all green on this branch)

```powershell
cd backend
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m black --check .
.\.venv\Scripts\python manage.py check
.\.venv\Scripts\python manage.py makemigrations --check --dry-run
.\.venv\Scripts\python -m pytest -q
```

Result: **157 passed**, ruff/black clean, no pending migrations. Tests never call real LLM/embedding APIs (FakeLLMClient + FakeEmbedder; chat tests use in-memory PDF/DOCX/CSV builders).

## Known limitations / rulings

- Postgres `ts_rank` returns a tiny non-zero rank (`1e-20`) for non-matching documents; `keyword_search` therefore filters with `tsvector @@ tsquery` (not `rank > 0`). Postgres `simple` FTS config is language-agnostic — Bangla semantic matching relies mainly on vector embeddings; keyword search covers literal Bangla/English words.
- OpenCode Go rejects chat requests without `x-opencode-session`; `LLMClient` always sends one (generated stable id when no conversation id is supplied).
- Embeddings default to the Go API (`text-embedding-3-small`, dim 1024); needs the same key. Local mode (`EMBEDDING_PROVIDER=local`, `BAAI/bge-m3`) is opt-in and requires `pip install -r requirements/embeddings-local.txt` plus a ~2 GB model download. Changing `EMBEDDING_DIM` needs a new migration.
- Document processing runs in Celery; tests run it eagerly via `django_capture_on_commit_callbacks`. Without a worker, documents stay `pending`.
- `send_message` always saves the bot's escalation message with `answerable=False`, `needs_human=True`; Phase 4 will create tickets/emails and fill `ticket_id` (currently `null`).
- Conversation/message retention, rate limiting, domain allowlist/CORS, widget-config endpoint, feedback/CSAT are Phase 6 tasks (not yet implemented).
- `FakeLLMClient` returns raw responses without Pydantic parsing; RAG validates `content` itself in that case, while the real `LLMClient` validates internally and raises `LLMOutputError` after its retry.

## Files created or changed in this phase (exact paths)

```text
backend/apps/chat/__init__.py
backend/apps/chat/admin.py
backend/apps/chat/apps.py
backend/apps/chat/language.py
backend/apps/chat/messages.py
backend/apps/chat/migrations/0001_initial.py
backend/apps/chat/migrations/__init__.py
backend/apps/chat/models.py
backend/apps/chat/permissions.py
backend/apps/chat/prompts.py
backend/apps/chat/rag.py
backend/apps/chat/schemas.py
backend/apps/chat/serializers.py
backend/apps/chat/services.py
backend/apps/chat/urls.py
backend/apps/chat/views.py
backend/apps/common/embeddings.py
backend/apps/common/llm.py
backend/apps/common/management/__init__.py
backend/apps/common/management/commands/__init__.py
backend/apps/common/management/commands/llm_smoke.py
backend/apps/common/permissions.py
backend/apps/common/scoping.py
backend/apps/knowledge/__init__.py
backend/apps/knowledge/admin.py
backend/apps/knowledge/apps.py
backend/apps/knowledge/chunking.py
backend/apps/knowledge/extractors.py
backend/apps/knowledge/faq.py
backend/apps/knowledge/migrations/0001_enable_vector.py
backend/apps/knowledge/migrations/0002_initial.py
backend/apps/knowledge/migrations/__init__.py
backend/apps/knowledge/models.py
backend/apps/knowledge/retrieval.py
backend/apps/knowledge/serializers.py
backend/apps/knowledge/tasks.py
backend/apps/knowledge/urls.py
backend/apps/knowledge/views.py
backend/apps/tenants/__init__.py
backend/apps/tenants/admin.py
backend/apps/tenants/apps.py
backend/apps/tenants/migrations/0001_initial.py
backend/apps/tenants/migrations/__init__.py
backend/apps/tenants/models.py
backend/apps/tenants/serializers.py
backend/apps/tenants/urls.py
backend/apps/tenants/views.py
backend/config/settings/base.py
backend/config/urls.py
backend/tests/conftest.py
backend/tests/test_chat_api.py
backend/tests/test_chat_models.py
backend/tests/test_embeddings.py
backend/tests/test_knowledge_ingestion.py
backend/tests/test_knowledge_models.py
backend/tests/test_llm_client.py
backend/tests/test_rag_engine.py
backend/tests/test_retrieval.py
backend/tests/test_tenants_scoping.py
docs/API.md
docs/phases/phase-2-knowledge-rag-chat.md
```
