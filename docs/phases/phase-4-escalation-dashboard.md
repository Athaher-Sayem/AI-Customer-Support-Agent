# Phase 4 — Escalation, unanswered questions, dashboard (`phase-4-escalation-dashboard`)

## What was built

### Backend
- **`tickets` app:** `Ticket` (reason/priority/status/assignee, resolved_at), `TicketMessage`, `UnansweredQuestion` (embedding VectorField + HNSW index, `cluster_id`, `count`, `variants`, status, `source_message`, `resolved_faq`), all business-scoped, admin registered.
- **Escalation engine (`apps/tickets/escalation.py`):** triggers — explicit human request (EN/BN/Banglish phrases), sensitive topics (refund/chargeback/payment failed/complaints + Bangla/Banglish), verification lockout (`failed_attempts >= 5` or `lockout` tool flag), strongly negative sentiment, repeated failure (two prior non-escalated failed bot messages), invalid model output, unanswerable, low confidence. Priority map (`high` for human requested / sensitive / negative / lockout / repeated failure). `escalate()` reuses an open/assigned ticket, sets conversation `waiting_human`, and schedules `notify_escalation_task` via `on_commit` — emails `escalation_email` + owner/agent members (deduped) with ticket id, priority, reason, last customer message (500 chars) and `DASHBOARD_URL`; Celery `autoretry_for` max 3.
- **Unanswered questions & learning loop (`apps/tickets/services.py`):** `record_unanswered` embeds the question (embedding failures still log the row), clusters into the nearest open row with cosine similarity ≥ `UNANSWERED_CLUSTER_SIMILARITY` (0.85), increments `count`, appends distinct `variants` (cap 20), updates `last_seen`; never crosses businesses. `promote_unanswered` creates an `FAQEntry` (bilingual; row question goes to EN or BN field based on language), embeds a chunk via `sync_faq_chunk`, marks the cluster `answered` + links the FAQ; `AlreadyAnswered` on repeat. `ignore_unanswered` marks ignored.
- **Chat service integration (`apps/chat/services.py`):** `send_message` now:
  1. saves the customer message and detects script language;
  2. `is_test` conversations bypass tickets/emails/unanswered logging (used by dashboard Test the bot);
  3. while a ticket is open (`waiting_human`/`with_human`) no LLM call is made and no bot message is saved — the reply JSON carries `needs_human: true`, `ticket_id`, `message_id: null`; agent replies are delivered via polling;
  4. human requests escalate immediately without calling the LLM, with localized handoff copy (Banglish heuristics choose Bangla);
  5. otherwise runs the RAG/tool agent, evaluates `should_escalate`, creates/reuses a ticket, replaces the reply with the localized escalation copy (lockout message for lockout; `LLM_UNAVAILABLE_REPLY` preserved when the provider failed), stores bot message with `meta.ticket_id/reason`, logs unanswered questions for `unanswerable`/`low_confidence`/`repeated_failure`, and fills `ticket_id` in reply JSON;
  6. resolved/closed conversations resume the bot; `RAGResult` gained `ticket_id` and `llm_unavailable`.
- **Dashboard APIs (`apps/tickets/views.py`, `urls.py`, `serializers.py`; `apps/chat/analytics.py`):**
  - `GET /api/v1/dashboard/tickets/` (filters `status`, `priority`, `assignee=me|<id>`, `search` on customer messages/reason/id) and `GET tickets/{id}/` (ticket messages + conversation messages with provenance fields).
  - `POST tickets/{id}/messages/` — saves `TicketMessage` + chat `Message(role=agent, sender_name)`, assigns ticket to responder, sets conversation `with_human`; 400 when resolved/closed.
  - `POST tickets/{id}/assign/` (must be a business member), `resolve/` (sets `resolved_at`, conversation back to `bot`), `close/` (only resolved tickets).
  - `GET /api/v1/dashboard/conversations/` (excludes `is_test`, filters/search) and detail with messages.
  - `GET /api/v1/dashboard/knowledge-gaps/?status=`; `POST .../{id}/preview/` returns `{bn, en}` previews with cross-language fallback; `POST .../{id}/promote/` (owner) publishes FAQ; `POST .../{id}/ignore/` (owner).
  - `POST /api/v1/dashboard/test-chat/` — per-user `is_test` conversation (persists history with `conversation_id`), sets `onboarding_meta.tested_bot`, no side effects (no tickets/emails/gaps).
  - `GET /api/v1/dashboard/overview/` — open tickets/gaps, documents ready, checklist (`add_knowledge`, `connect_store`, `test_bot`, `add_widget`), `dismissed`.
  - `POST /api/v1/dashboard/onboarding/actions/` — `embed_copied` (any member), `dismiss`/`reopen` (owner only).
  - `GET /api/v1/dashboard/analytics/overview/?range=7d|30d|90d` — KPIs (total conversations, bot resolution rate, escalated, open tickets, open gaps, avg confidence), zero-filled per-day series, top 5 open gaps; `is_test` conversations excluded; cross-business isolated.
  - `Business.onboarding_meta` JSONField added (migration `tenants/0003`).

### Frontend
- **Workspace setup:** root `package.json` npm workspaces (`packages/design`, `dashboard`, `widget`, `landing`), shared design package `@asc/design` (tokens, Tailwind preset, contrast helpers, accessible UI primitives, focus-trapped Modal/Drawer with focus restore).
- **Dashboard (`dashboard/`, React 18 + TypeScript + Vite + Tailwind + TanStack Query + react-i18next + recharts + sonner + zod):**
  - Email/password login with localized validation and error states; auth context with access/refresh token handling; business context with `X-Business-ID` switcher; collapsible navigation rail (persisted) with Inbox, Conversations, Knowledge, Knowledge gaps, Connections, Analytics, Settings; `Ctrl/⌘+K` command palette; EN/বাংলা toggle (`document.documentElement.lang`); light/dark/system theme toggle; logout.
  - **Home:** overview cards, onboarding checklist (“Get your bot live”) with progress bar, deep links, dismiss action; create-business form when the user has no business; loading/error/retry states.
  - **Inbox:** three panes — ticket list (status segmented control, search, skeletons/empty/error), conversation thread (customer/bot/agent bubbles, clickable bot answers, reply composer with Ctrl+Enter), context panel with **Answer provenance** (document title, page, highlighted passage, confidence bar/label, empty message for order-data/escalated answers, “Wrong answer? Fix it” publishing an FAQ prefilled with the customer question). Resolve confirmation dialog. Keyboard shortcuts `J/K/R/E//?` ignored while typing.
  - **Knowledge gaps:** status tabs, ranked clusters with count/language/variants/last asked, “Answer it” drawer with EN/BN answers, debounced bilingual reply preview, validation, Publish to knowledge base (toast + refresh).
  - **Knowledge manager:** Documents tab with drag/drop upload, extension/size validation, process steps (Uploaded → Reading → Understanding → Ready) mapped from status/stage, error display, polling while processing, delete confirmation; FAQs tab with searchable list, bilingual editor tabs (English/বাংলা), validation, create/edit/delete; Test the bot tab with conversation history, source chips/excerpts, needs-human badge, clear chat.
  - **Analytics:** range selector (7/30/90 days), bot-resolution rate as the largest KPI tile (spans 2 cols/rows, larger type), other KPI tiles, conversations-per-day line chart and top-gaps bar chart with tooltips/legends and visually-hidden data tables as accessible equivalents, empty state with test-bot action, error retry.
  - Placeholders for Connections and Settings (replaced in Phases 5 and 6).
- **Quality scripts:** `scripts/check_contrast.py` (all token pairs pass both themes), `scripts/check_tokens.mjs` (no raw colours in app sources), `scripts/screenshots.ts` (72 dashboard screenshots), `scripts/axe.ts`.
- **Docs:** `docs/DESIGN_SYSTEM.md`, screenshots under `docs/screenshots/dashboard/`.

## Verification

| Gate | Result |
|---|---|
| Backend `pytest -q` | **223 passed** (Phase 4 adds tickets models, escalation services, escalation flow, dashboard APIs, analytics) |
| Backend ruff / black / check / migrations check | clean |
| Dashboard `npm run lint` / `typecheck` / `test` / `build` | clean; **26 tests passed**; build succeeds |
| `py -3.12 scripts/check_contrast.py` | all text pairs ≥4.5:1 and UI pairs ≥3:1 in light + dark |
| `node scripts/check_tokens.mjs` | passed (no raw colours in dashboard sources) |
| `npx tsx scripts/screenshots.ts` (`DASHBOARD_URL=http://localhost:5173`) | 72 screenshots saved to `docs/screenshots/dashboard/{en,bn}/{light,dark}/*-{375,768,1280}.png` |
| `npx tsx scripts/axe.ts` | **zero serious/critical violations** across 375/1280px × light/dark × EN/BN on all key screens |

Visual review notes from screenshots: Inbox three-pane layout shows provenance panel with Return Policy page 2 passage and 93% confidence; Bangla UI renders with Anek Bangla; dark theme uses elevated surfaces and verified contrast.

## New environment variables

`DASHBOARD_URL` (default `http://localhost:5173`) — included in links in escalation emails.

## Commands

```powershell
# Backend (from backend/)
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py seed_demo_store --reset
.\.venv\Scripts\python manage.py seed_demo_support   # demo ticket, chunk, gap for screenshots
.\.venv\Scripts\python manage.py runserver 8001
# Dashboard (from repo root)
npm.cmd install
npm.cmd run dev --workspace dashboard    # http://localhost:5173
npm.cmd run lint --workspace dashboard; npm.cmd run typecheck --workspace dashboard; npm.cmd run test --workspace dashboard; npm.cmd run build --workspace dashboard
py -3.12 scripts/check_contrast.py; node scripts/check_tokens.mjs
$env:DASHBOARD_URL='http://localhost:5173'; npx.cmd tsx scripts/screenshots.ts; npx.cmd tsx scripts/axe.ts
```

## Rulings / notes

- Phase 2 chat API test updated: an unanswerable message via the public API now returns `ESCALATION_REPLY` (escalation overrides the earlier `UNANSWERABLE_REPLY` copy) with a real `ticket_id`.
- `LLM_UNAVAILABLE` provider failures keep their dedicated localized reply while still creating a ticket.
- `assignee` on ticket list returns `{id, full_name, email}` or `null`.
- Ticket conversation nested key is `conversation.id` (public UUID), documented in `docs/API.md`.

## Known limitations

- Dashboard authentication stores tokens in `localStorage` (refresh token) / memory; XSS is mitigated by React escaping and CSP later, but httpOnly cookies would be stronger.
- Ticket list/detail polling only refreshes while the page is open; no WebSocket push yet.
- Test-chat conversations are per-user and excluded from analytics/lists; CSAT/feedback endpoints arrive in Phase 6.
- Connections and Settings pages are placeholders until Phases 5 and 6.
- Recharts in jsdom logs zero-size warnings in tests (cosmetic; ResizeObserver mocked).

## Files created or changed in this phase

```text
.env.example
backend/apps/chat/analytics.py
backend/apps/chat/rag.py
backend/apps/chat/services.py
backend/apps/chat/views.py
backend/apps/tenants/migrations/0003_business_onboarding_meta.py
backend/apps/tenants/models.py
backend/apps/tickets/__init__.py
backend/apps/tickets/admin.py
backend/apps/tickets/apps.py
backend/apps/tickets/escalation.py
backend/apps/tickets/management/__init__.py
backend/apps/tickets/management/commands/__init__.py
backend/apps/tickets/management/commands/seed_demo_support.py
backend/apps/tickets/migrations/0001_initial.py
backend/apps/tickets/migrations/__init__.py
backend/apps/tickets/models.py
backend/apps/tickets/serializers.py
backend/apps/tickets/services.py
backend/apps/tickets/tasks.py
backend/apps/tickets/templates/tickets/escalation_email.txt
backend/apps/tickets/urls.py
backend/apps/tickets/views.py
backend/config/settings/base.py
backend/config/urls.py
backend/tests/test_analytics.py
backend/tests/test_chat_api.py
backend/tests/test_dashboard_api.py
backend/tests/test_escalation_flow.py
backend/tests/test_escalation_services.py
backend/tests/test_tickets_models.py
dashboard/ (entire React app: package.json, vite/ts/tailwind/eslint configs, index.html, src/lib/*, src/components/*, src/pages/*, src/test/*, colocated *.test.tsx)
docs/DESIGN_SYSTEM.md
docs/phases/phase-4-escalation-dashboard.md
docs/screenshots/dashboard/{en,bn}/{light,dark}/{login,home,inbox,knowledge-gaps,knowledge,analytics}-{375,768,1280}.png  (72 files)
package.json, package-lock.json
packages/design/ (package.json, tailwind-preset.js, src/index.ts, src/tokens.css, src/lib/cn.ts, src/lib/contrast.ts, src/components/ui/index.tsx)
scripts/check_contrast.py, scripts/check_tokens.mjs, scripts/screenshots.ts, scripts/axe.ts
```
