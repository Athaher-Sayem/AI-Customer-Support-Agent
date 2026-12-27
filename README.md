# AI Customer Support Agent

A multi-tenant, bilingual (English + বাংলা) AI customer-support platform for e-commerce stores. Connect a GitHub repository, a read-only store database and your documents; the bot answers product and policy questions, verifies and tracks orders, escalates to humans, learns from unanswered questions, and ships with a Shadow-DOM embeddable widget and a live React dashboard.

![Dashboard inbox with answer provenance](docs/screenshots/dashboard/en/light/inbox-1280.png)

## Features

- **Bilingual RAG chat:** hybrid retrieval (pgvector cosine + PostgreSQL full-text, RRF), snippet provenance (document, page, passage, confidence), Bangla/Banglish/English detection, source-grounded answers only.
- **Order tools & verification:** order status, tracking, recent orders, product search and stock — enforced verification (order number + last 4 phone digits or email), 5-attempt lockout, masked PII, tool-call audit log.
- **Schema-first ingestion:** safe GitHub clone (no code execution, URL allowlist, size/time/file limits, tokens encrypted), stack detection, code parsers (Django AST, Prisma, SQL, Laravel) with LLM fallback, read-only DB introspection (PostgreSQL + MySQL/MariaDB) with write-access warnings, merged canonical schema snapshots, editable mapping wizard, repo-docs import and daily resync with drift detection.
- **Escalation & learning loop:** human handoff on explicit request, sensitive topics, negative sentiment, lockout, repeated failure, unanswerable or low-confidence answers; tickets inbox, agent replies delivered by polling, unanswered-question clustering and one-click bilingual FAQ promotion.
- **Dashboard:** three-pane Inbox with Answer provenance and "Fix this answer", Knowledge manager (documents, FAQs, Test the bot), Knowledge gaps, Connections wizard, Analytics, Settings (widget appearance with live preview, contrast guard, business hours/languages, widget keys & domain allowlist, logo upload).
- **Embeddable widget:** Shadow DOM, 56 px launcher, lazy chat app, Bangla-first typography (Anek Bangla / Instrument Sans / Bricolage Grotesque / JetBrains Mono), ≤ 9.2 KB gzip launcher and ≤ 60 KB gzip total JS, paper-and-ink chat with order/product cards, verification form, feedback, CSAT, mobile full-screen sheet, dark mode, keyboard trap/Escape, reduced-motion support.
- **Landing page:** bilingual EN/বাংলা marketing site in the warm-paper Despatch design system (see [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md)), with BDT pricing, FAQ accordion, lead form (honeypot + throttling), SEO/hreflang/JSON-LD, and a hero storefront with the real widget playing a scripted Bangla order conversation.
- **Production stack:** Docker images for backend and frontend, nginx reverse proxy, full-stack `docker-compose.yml` (web, worker, beat, frontend, db, redis), production hardening settings, JSON logging, optional Sentry, health checks.

More screenshots: [Knowledge gaps](docs/screenshots/dashboard/en/light/knowledge-gaps-1280.png) · [Connections & mapping wizard](docs/screenshots/dashboard/en/light/connection-mapping-1280.png) · [Settings live preview](docs/screenshots/dashboard/en/light/settings-1280.png)

## Architecture

```mermaid
flowchart LR
  W[Widget / docs/demo.html] --> N[nginx]
  L[Landing page] --> N
  D[Dashboard SPA] --> N
  N -->|/api| B[Django + DRF + DRF Spectacular]
  B --> P[(PostgreSQL 16 + pgvector)]
  B --> R[(Redis cache / Celery broker)]
  B --> M[LLM + embedding provider]
  CW[Celery worker] --> P
  CB[Celery beat] --> CW
  CW --> R
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for components, the ingestion pipeline and chat sequence diagrams.

## Quick start (Docker)

```bash
cp .env.example .env      # PowerShell: Copy-Item .env.example .env
# optional: set LLM_API_KEY / FIELD_ENCRYPTION_KEY (auto-generated into the backend data volume when blank)
docker compose up -d --build
```

| URL | What |
|---|---|
| http://localhost:8080/ | Landing page |
| http://localhost:8080/app/ | Dashboard (demo owner: `owner@demo.local` / `demo-pass-1234` when `SEED_DEMO=true`) |
| http://localhost:8080/demo.html?key=WIDGET_KEY | Storefront demo with the live widget |
| http://localhost:8080/api/docs/ | Swagger UI |
| http://localhost:8080/api/health/ | Health check |

After stack startup, run `./scripts/smoke_stack.ps1` to verify all routes. Without an `LLM_API_KEY` the bot still runs and replies with its localized fallback/escalation copy (no crash).

## Local development

```powershell
# Infra
docker compose up -d db redis

# Backend (Python 3.12)
cd backend
python -m venv .venv; .\.venv\Scripts\activate
pip install -r requirements/dev.txt
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py seed_demo_store --reset
.\.venv\Scripts\python manage.py seed_demo_support
.\.venv\Scripts\python manage.py runserver 8001
# Celery (optional, for background ingestion/resync/email)
.\.venv\Scripts\celery -A config worker -l info
.\.venv\Scripts\celery -A config beat -l info

# Frontend (repo root, npm workspaces)
npm install
npm run dev --workspace dashboard     # http://localhost:5173
npm run build --workspace widget      # dist/widget.js + dist/app.js + fonts
npm run build --workspace landing     # includes widget dist for preview
npm run preview --workspace landing   # http://localhost:4174
```

Copy `.env.example` to `.env` and fill secrets locally (never commit `.env`). For the landing hero widget, set `VITE_WIDGET_KEY` to the demo store's widget public key (printed by `seed_demo_store` / shown in Dashboard → Settings → Widget keys).

## Environment variables (`.env.example`)

| Group | Keys |
|---|---|
| Django | `DJANGO_SETTINGS_MODULE`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DEFAULT_FROM_EMAIL` |
| Database / Redis | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, `REDIS_URL`, host ports |
| LLM / embeddings | `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_MODELS_URL`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_TOOL_ITERATIONS`, `LLM_TOOL_MODE`, `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `EMBEDDING_API_BASE_URL`, `EMBEDDING_API_KEY` |
| RAG / knowledge | `RAG_TOP_K`, `RAG_MIN_SIMILARITY`, `RAG_MIN_CONFIDENCE`, `UNANSWERED_CLUSTER_SIMILARITY`, `KNOWLEDGE_MAX_UPLOAD_MB` |
| Security / ingestion | `FIELD_ENCRYPTION_KEY`, `INGESTION_MAX_REPO_MB`, `INGESTION_MAX_FILES`, `INGESTION_CLONE_TIMEOUT_SECONDS`, `INGESTION_DB_STATEMENT_TIMEOUT_MS`, `TEST_MYSQL_URL` |
| Email / leads | `LEADS_NOTIFY_EMAIL`, `DASHBOARD_URL`, `EMAIL_BACKEND`, SMTP keys |
| Payments (sandbox only) | `PAYMENT_WEBHOOK_SECRET`, `BKASH_*`, `SSLCOMMERZ_*` |
| Landing / widget / prod | `VITE_SITE_URL`, `VITE_API_BASE_URL`, `VITE_WIDGET_URL`, `VITE_WIDGET_KEY`, `VITE_WIDGET_KEY`, `NGINX_PORT`, `BACKEND_PORT`, `PUBLIC_BASE_URL`, `SEED_DEMO`, `SENTRY_DSN`, `DJANGO_SECURE_COOKIES`, `DJANGO_ALLOWED_HOSTS` |

## Search quality

`python manage.py evaluate_search` asks 42 questions about 14 sample store policies and checks whether search finds the right one. Measured with the free `BAAI/bge-m3` model on 27 December 2026:

| Questions | Right policy first | In the top 5 |
|---|---|---|
| English | 79% | 100% |
| Bangla | 79% | 100% |
| Banglish | 64% | 79% |
| **All** | **74%** | **93%** |

- **Banglish is the weak spot.** Bangla typed in English letters misses the right policy about one time in five.
- Search returned nothing for only 1 of 10 questions the store cannot answer. For the other 9, the language model has to say it does not know.
- Giving keyword matches an equal vote made results worse (57% first), so they only fill places that meaning-based search leaves empty.
- This measures search, not the written answers. The set is small and the questions were written for this test, not taken from real customers. The default `text-embedding-3-small` model has not been measured.

GitHub repeats the test when search code changes and fails below 90% in the top 5.

## Testing & quality gates

```powershell
# Backend
cd backend
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m black --check .
.\.venv\Scripts\python manage.py check
.\.venv\Scripts\python manage.py makemigrations --check --dry-run
.\.venv\Scripts\python -m pytest --disable-warnings

# Each frontend workspace
npm run lint --workspace dashboard; npm run typecheck --workspace dashboard; npm run test --workspace dashboard; npm run build --workspace dashboard
npm run lint --workspace widget; npm run typecheck --workspace widget; npm run test --workspace widget; npm run build --workspace widget; npm run size --workspace widget
npm run lint --workspace landing; npm run typecheck --workspace landing; npm run test --workspace landing; npm run build --workspace landing

# Root gates
node scripts/check_tokens.mjs
py -3.12 scripts/check_contrast.py
$env:DASHBOARD_URL='http://localhost:5173'; npx tsx scripts/axe.ts
npx tsx scripts/screenshots.ts
npm run test:e2e            # Playwright widget/landing/matrix specs
node scripts/lighthouse-check.mjs   # requires `npm i -D lighthouse chrome-launcher`
```

No test calls real LLM or embedding APIs: tests inject fake LLM/embedder clients.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [API reference](docs/API.md)
- [Deployment guide](docs/DEPLOYMENT.md)
- [Design system](docs/DESIGN_SYSTEM.md)
- [18-case test matrix](docs/TEST_MATRIX.md)
- Phase reports: [Phase 4](docs/phases/phase-4-escalation-dashboard.md) · [Phase 5](docs/phases/phase-5-github-db-ingestion.md) · [Phase 6](docs/phases/phase-6-widget-deploy.md)

## Roadmap / out of scope

- Real payment gateways (bKash/SSLCommerz adapters are sandbox-only).
- Languages beyond Bangla and English.
- Website crawling for automatic knowledge import.
- Analytics export/BI connectors and WebSocket push for live agent replies.
- Multi-region object storage for uploads.

## License

MIT — see [LICENSE](LICENSE).
