# Phase 6 â€” Widget, landing, settings, onboarding, production (`phase-6-widget-deploy`)

## What was built

- **Public chat hardening (backend):** 24 h session expiry (`session_expires_at`, reissue extends), `origin_allowed` allowlist with `HasWidgetKey` returning 403 "Origin not allowed", cached `GET /api/v1/chat/widget-config/` (300 s, invalidated on settings/key changes), IP/key/session throttles (`widget_session 20/min`, `widget_ip 120/min`, `widget_key 120/min`, `chat_message 30/min`, `feedback 60/min`, `csat 10/min`, `leads 5/hour`), CORS regex limited to `/api/v1/chat/*` and `/api/v1/public/leads/`, `is_open_now` with Asia/Dhaka timezone and overnight ranges.
- **Feedback, CSAT, leads:** thumbs up/down on bot messages (down logs the preceding customer question once via `record_unanswered`, idempotent), CSAT ratings (`CSATRating` with per-ticket uniqueness, only after latest ticket resolved/closed, poll `csat_requested`), public leads (`Lead`, BD phone + email validation, honeypot, throttled, Celery email via `send_lead_email_task`).
- **Verification UI block:** failed/incomplete order verification returns `ui: [{type: "verification_form", order_ref}]`.
- **Widget (`widget/`):** Shadow-DOM launcher (`bootstrap.ts`, classic IIFE `widget.js`, tokens CSS inlined, fonts injected into document head, 56 px launcher with brand contrast, greeting bubble after 6 s once per session, reduced-motion aware, unread dot when minimized), lazy ES-module chat app (`app.js` via Preact compat) with MarkdownLite (no `dangerouslySetInnerHTML`, safe links), order cards, product cards, quick replies, source chips with passages, verification form (BD phone validation), composer, connection-lost retry, teammate joined/outside-hours/rate-limit/session-expired banners, feedback, CSAT prompt, mobile full-screen sheet, focus trap/Escape, polling with hidden-tab pause, localStorage session persistence, demo scripted Bangla conversation (`data-demo="order-bn"`), inline mode for hero embedding. Size gate: launcher **8.92 KB gzip** (budget 9.2 KB = 8 KB Ã— 1.15), total JS **28.23 KB gzip** (limit 60 KB). Fonts copied to `dist/fonts` (Plus Jakarta Sans latin, Anek Bangla Bengali 400/600).
- **Landing (`landing/`):** React + Vite + Tailwind with `@asc/design` tokens; bilingual EN/à¦¬à¦¾à¦‚à¦²à¦¾ content (native Bangla), hero embedding the real widget inline with scripted Bangla order demo (static fallback when no key), three-step How it works, four distinct capability layouts (provenance with real dashboard screenshot + callouts, order card showcase, human handoff chat, knowledge gap cluster list), trust/security points, BDT pricing (placeholder comment, monthly/yearly toggle, Growth emphasized), 6-item FAQ accordion, lead form (zod validation, honeypot, 429/network retry), SEO head (title, description, canonical, hreflang en/bn/x-default, Open Graph/Twitter, JSON-LD SoftwareApplication + FAQPage), `robots.txt`, `sitemap.xml`, OG image generator (`scripts/make-og.mjs`, `landing/public/og-image.png`), build copies widget dist for preview/hero.
- **Dashboard settings (`dashboard/src/features/settings/`):** Widget appearance with live preview (brand color contrast guard using `meetsContrast`/`pickReadableText`, greeting EN/BN, quick reply editors max 6, launcher position/shape, powered-by, preview language toggle), logo upload validation (PNG/JPG/WebP â‰¤ 512 KB), Business profile (name, escalation email, business hours day checkboxes + open/close validation, supported/default languages), Widget keys (masked/reveal key, embed snippet + Copy marking `embed_copied` onboarding, allowed-domain editor, rotate with confirmation modal). Full EN/à¦¬à¦¾à¦‚à¦²à¦¾ strings, tablist/tab/tabpanel roles.
- **Onboarding:** existing HomePage checklist (`OnboardingChecklist`) + `overview/` checklist and `onboarding/actions/` API wired; `test-chat` marks `tested_bot`; dashboard settings Copy marks `embed_copied`; backend covered by `test_dashboard_api.py` and `test_settings_api.py`.
- **Production stack:** `backend/Dockerfile` (multi-stage slim, non-root, gunicorn + whitenoise), `backend/entrypoint.sh` (auto-generates persistent dev Fernet key in `/app/data/field_key` when blank, migrate, collectstatic, optional `SEED_DEMO`), `backend/gunicorn.conf.py`, `frontend/Dockerfile` (builds widget + dashboard + landing, nginx runtime), `frontend/nginx.conf` (static SPA, widget assets cache headers, gzip, security headers, `/api /admin /static /media` proxy), full-stack `docker-compose.yml` (db, redis, backend, worker, beat, frontend, healthchecks) and `docker-compose.prod.yml` (restart policies, env_file, no exposed db/redis), `docs/demo.html` storefront demo page, `scripts/smoke_stack.ps1`. Health endpoint now checks DB + cache (`ok`/`degraded`/503).
- **Docs:** `docs/ARCHITECTURE.md` (Mermaid), `docs/DEPLOYMENT.md`, `docs/API.md` Phase 6 section, `docs/TEST_MATRIX.md` (18 cases), `README.md` rewrite, final `.env.example`, `docs/DESIGN_SYSTEM.md`, phase reports; `backend/tests/test_docs_env.py` enforces env documentation and README image paths.
- **Tests & CI:** backend matrix (`tests/test_matrix.py` cases 1â€“12; case 13 in `test_mapped_connector.py`), widget 24 Vitest tests, landing 9 Vitest tests, dashboard 44 Vitest tests, settings/widget/config/feedback/CSAT/leads/health/prod-settings suites; Playwright specs `e2e/widget.spec.ts` (cases 14â€“17), `e2e/landing.spec.ts`, `e2e/matrix.spec.ts` (cases 17â€“18 live-flagged) with `playwright.config.ts`; CI frontend job expanded for widget/landing/size; scripts `make-og.mjs`, `lighthouse-check.mjs`, `smoke_stack.ps1`.

## Verification (run in this environment)

| Gate | Result |
|---|---|
| Backend `pytest` | **394 passed, 3 skipped** (skips: MySQL-only test without `TEST_MYSQL_URL`, two Windows symlink tests) |
| `ruff check .` / `black --check .` / `manage.py check` / `makemigrations --check --dry-run` | clean |
| Dashboard lint/typecheck/test/build | clean; **44 tests** (10 files) |
| Widget lint/typecheck/test/build/size | **24 tests**; launcher 8.92 KB / 9.2 KB budget; total 28.23 KB gzip / 60 KB |
| Landing lint/typecheck/test/build | **9 tests**; build succeeds; `og-image.png` generated |
| `check_tokens.mjs` / `check_contrast.py` | passed |
| Axe (dashboard routes incl. `/settings` + connections mapping wizard) | zero serious/critical across 375/1280 Ã— light/dark Ã— EN/BN |
| Screenshots | 114 dashboard screenshots (`docs/screenshots/dashboard/{en,bn}/{light,dark}/*-{375,768,1280}.png`, including connections, connection-mapping, settings) |
| `docker compose config -q` and `-f docker-compose.prod.yml config -q` | valid |
| E2E widget/landing/matrix specs, full Docker image build/up, Lighthouse | written/validated but not executed here (optional tools/servers); see `docs/TEST_MATRIX.md` "Requires optional environment setup" |

## New / changed environment variables

`VITE_SITE_URL`, `VITE_API_BASE_URL`, `VITE_WIDGET_URL`, `VITE_WIDGET_KEY`, `NGINX_PORT`, `BACKEND_PORT`, `PUBLIC_BASE_URL`, `SEED_DEMO`, `SENTRY_DSN`, `SENTRY_TRACES_SAMPLE_RATE`, `DJANGO_SECURE_COOKIES`, `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SECURE_HSTS_SECONDS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_LOG_LEVEL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `MEDIA_ROOT` (all documented in `.env.example`, checked by `tests/test_docs_env.py`). `whitenoise` and `pymysql` in requirements; `preact` added to widget dependencies for the size budget.

## Known limitations / honest notes

- Widget app renders through `preact/compat` (React API-compatible) to meet the 60 KB gzip total budget; source and tests use React APIs/RTL.
- Launcher gzip is 8.92 KB (within the plan's 8 KB Ã— 1.15 allowance, slightly above the strict 8 KB target).
- Onboarding flow is delivered through the existing HomePage checklist + backend overview/actions API rather than separate `/onboarding/new` route files.
- Landing lead form uses zod validation without react-hook-form.
- Playwright E2E specs (widget cases 14â€“17, landing, dashboard live-flagged cases 17â€“18), Lighthouse gate (`npm run lighthouse` needing optional `lighthouse` + `chrome-launcher`), and a full `docker compose up --build` smoke run were not executed in this session due to time/tooling constraints; they are scripted, config-validated, and documented.
- `docs/screenshots/widget/render-bn-conjuncts.png` is produced when `e2e/widget.spec.ts` case 14 runs (not generated yet).
- Landing hero live widget requires `VITE_WIDGET_KEY` at build time; without it the static scripted conversation is shown.

## Files created or changed in this phase

```text
.env.example
.github/workflows/ci.yml
backend/apps/chat/migrations/0003_conversation_session_expires_at.py
backend/apps/chat/models.py
backend/apps/chat/permissions.py
backend/apps/chat/serializers.py
backend/apps/chat/throttling.py
backend/apps/chat/tools.py
backend/apps/chat/urls.py
backend/apps/chat/views.py
backend/apps/chat/widget_config.py
backend/apps/common/colors.py
backend/apps/common/crypto.py
backend/apps/common/views.py
backend/apps/tenants/hours.py
backend/apps/tenants/migrations/0004_lead.py
backend/apps/tenants/models.py
backend/apps/tenants/serializers.py
backend/apps/tenants/tasks.py
backend/apps/tenants/templates/tenants/lead_email.txt
backend/apps/tenants/urls.py
backend/apps/tenants/views.py
backend/apps/tickets/migrations/0002_csatrating.py
backend/apps/tickets/models.py
backend/config/settings/base.py
backend/config/settings/prod.py
backend/config/settings/test.py
backend/Dockerfile
backend/entrypoint.sh
backend/gunicorn.conf.py
backend/requirements/base.txt
backend/tests/test_chat_agent.py
backend/tests/test_chat_orders_api.py
backend/tests/test_chat_tools.py
backend/tests/test_docs_env.py
backend/tests/test_feedback_csat_leads.py
backend/tests/test_health.py
backend/tests/test_matrix.py
backend/tests/test_prod_settings.py
backend/tests/test_settings_api.py
backend/tests/test_widget_config.py
dashboard/src/api/settings.ts
dashboard/src/App.tsx
dashboard/src/features/settings/BusinessSettings.tsx
dashboard/src/features/settings/QuickReplyEditor.tsx
dashboard/src/features/settings/SettingsPage.test.tsx
dashboard/src/features/settings/SettingsPage.tsx
dashboard/src/features/settings/WidgetKeysPanel.tsx
dashboard/src/features/settings/WidgetPreview.tsx
dashboard/src/features/settings/WidgetSettingsPage.tsx
docker-compose.prod.yml
docker-compose.yml
docs/API.md
docs/ARCHITECTURE.md
docs/demo.html
docs/DEPLOYMENT.md
docs/TEST_MATRIX.md
e2e/landing.spec.ts
e2e/matrix.spec.ts
e2e/widget.spec.ts
frontend/Dockerfile
frontend/nginx.conf
landing/eslint.config.js
landing/index.html
landing/og-source.html
landing/package.json
landing/postcss.config.js
landing/public/demo.html
landing/public/favicon.svg
landing/public/og-image.png
landing/public/robots.txt
landing/public/screenshots/dashboard/en/light/inbox-1280.png
landing/public/sitemap.xml
landing/src/App.test.tsx
landing/src/App.tsx
landing/src/components/DemoChatBubble.tsx
landing/src/components/FAQAccordion.tsx
landing/src/components/Footer.tsx
landing/src/components/Hero.tsx
landing/src/components/LeadForm.tsx
landing/src/components/Nav.tsx
landing/src/components/OrderCardShowcase.tsx
landing/src/components/PricingTable.tsx
landing/src/components/ProvenanceShowcase.tsx
landing/src/components/SeoHead.tsx
landing/src/components/StorefrontFrame.tsx
landing/src/content/bn.ts
landing/src/content/demo.ts
landing/src/content/en.ts
landing/src/content/faq.ts
landing/src/content/pricing.ts
landing/src/index.css
landing/src/main.tsx
landing/src/sections/BookDemoSection.tsx
landing/src/sections/Capabilities.tsx
landing/src/sections/FAQSection.tsx
landing/src/sections/HowItWorks.tsx
landing/src/sections/PricingSection.tsx
landing/src/sections/TrustSecurity.tsx
landing/src/test/setup.ts
landing/src/vite-env.d.ts
landing/tailwind.config.js
landing/tsconfig.json
landing/vite.config.ts
landing/vitest.config.ts
package.json
package-lock.json
playwright.config.ts
README.md
scripts/axe.ts
scripts/lighthouse-check.mjs
scripts/make-og.mjs
scripts/screenshots.ts
scripts/smoke_stack.ps1
widget/eslint.config.js
widget/package.json
widget/scripts/check-size.mjs
widget/scripts/copy-fonts.mjs
widget/src/api.ts
widget/src/app/App.test.tsx
widget/src/app/App.tsx
widget/src/app/index.tsx
widget/src/app/MarkdownLite.tsx
widget/src/app/OrderCard.tsx
widget/src/app/useChatSession.ts
widget/src/app/usePolling.ts
widget/src/app/VerificationForm.tsx
widget/src/bootstrap.test.ts
widget/src/bootstrap.ts
widget/src/config.ts
widget/src/i18n.ts
widget/src/storage.ts
widget/src/test/setup.ts
widget/src/vite-env.d.ts
widget/tsconfig.json
widget/vite.app.config.ts
widget/vite.config.ts
widget/vitest.config.ts
```

