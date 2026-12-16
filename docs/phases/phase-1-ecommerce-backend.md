# Phase 1 — E-commerce backend (`phase-1-ecommerce-backend`)

## What was built

- Django 5.2 project (`backend/`) with split settings (`base`, `dev`, `prod`, `test`), custom email-login `accounts.User`, and PostgreSQL + pgvector / Redis via Docker Compose.
- `accounts`: registration, JWT login/refresh (`simplejwt`), profile, multiple addresses with Bangladesh defaults (8 divisions, phone regex `^(?:\+?88)?01[3-9]\d{8}$`, `Asia/Dhaka`, `BDT`).
- `catalog`: category tree, brands, products with Bangla + English names, variants (size/color/SKU/price/sale price/stock), images, stock movements, search/filter/sort/pagination.
- `cart`: guest cart (`X-Cart-Session`) + user cart, merge on login, stock validation, wishlist.
- `orders`: order numbers `ORD-YYYY-000001`, status state machine with history, cancellation restock, coupons, shipping zones (Dhaka 60 / outside 120 / free ≥ 2000), atomic checkout with `select_for_update` locks on variants and coupons.
- `payments`: `PaymentGateway` interface, Cash on Delivery, **SANDBOX ONLY** bKash + SSLCommerz adapters (httpx, injectable transport), HMAC-SHA256 signed webhook endpoints with amount check + idempotency.
- `reviews`: verified-purchase reviews (delivered orders only), rating aggregates on product APIs.
- `notifications`: Celery app + order-placed / status-changed email tasks via Django signals (console email backend in dev, locmem in tests).
- `django-unfold` admin with brand green primary palette for every store model.
- `python manage.py seed_demo_store [--reset]`: deterministic (seed 42) 8 categories, 40 bilingual products (120 variants), 20 customers, 60 orders across all 9 statuses with couriers/tracking numbers, 2 coupons, 2 shipping zones, demo owner.
- OpenAPI schema (`/api/schema/`) and Swagger UI (`/api/docs/`) via `drf-spectacular`.
- CI workflow (ruff, black, Django checks, migration check, pytest) against Postgres 16 + pgvector and Redis services.

## How to run (local)

```powershell
# 1. Start DB + Redis (host ports 55432 / 56379)
docker compose up -d db redis

# 2. Backend environment (Python 3.12)
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements\dev.txt

# 3. Create untracked .env from template and put the OpenCode Go key in LLM_API_KEY only
Copy-Item ..\.env.example ..\.env
# edit ..\.env -> LLM_API_KEY=<your key>  (never commit .env)

# 4. Migrate + seed + run
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py seed_demo_store
.\.venv\Scripts\python manage.py runserver 8001
```

Demo owner login (dev only): `owner@demo.local` / `demo-pass-1234` (override with `DEMO_OWNER_PASSWORD`).
Demo customers: `customer01@demo.local` … `customer20@demo.local` / `demo-user-1234`.

## Quality gates (all green on this branch)

```powershell
cd backend
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m black --check .
.\.venv\Scripts\python manage.py check
.\.venv\Scripts\python manage.py makemigrations --check --dry-run
.\.venv\Scripts\python -m pytest -q
```

Result: **70 passed**, `ruff` clean, `black` clean, no pending migrations, `manage.py check` clean.

## New environment variables (added to `.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.dev` | Settings module |
| `DJANGO_SECRET_KEY` | dev placeholder | Django secret (replace in prod) |
| `DJANGO_DEBUG` | `true` | Debug flag |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Allowed hosts |
| `POSTGRES_*` | local compose values (`asc` / `asc_dev_password`, port `55432`) | Database |
| `REDIS_URL` / `REDIS_HOST_PORT` | `redis://localhost:56379/0` / `56379` | Celery broker/result |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://localhost:5174,http://localhost:5175` | Frontend dev servers |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | console backend | Transactional email |
| `LLM_BASE_URL` | `https://opencode.ai/inference/go/openai/v1` | OpenAI-compatible provider URL (change for another provider) |
| `LLM_API_KEY` | blank (untracked `.env` only) | Provider key — OpenCode Go key from Windows env `OPENCODE_API` |
| `LLM_MODEL` | `deepseek-v4.1-flash` | Model id (swap for any Go/provider model) |
| `LLM_MODELS_URL` | `https://opencode.ai/inference/go/v1/models` | Model list for the `llm_smoke` check (Phase 2) |
| `LLM_TIMEOUT_SECONDS`, `LLM_MAX_TOOL_ITERATIONS`, `LLM_TOOL_MODE` | `60`, `4`, `native` | LLM client controls |
| `EMBEDDING_PROVIDER` | `api` | `api` (Docker default, small image) or `local` |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | API model (local mode: `BAAI/bge-m3`) |
| `EMBEDDING_DIM` | `1024` | pgvector dimension |
| `EMBEDDING_API_BASE_URL`, `EMBEDDING_API_KEY` | Go URL / blank (falls back to `LLM_API_KEY`) | Embeddings endpoint/key |
| `RAG_TOP_K`, `RAG_MIN_SIMILARITY`, `RAG_MIN_CONFIDENCE`, `UNANSWERED_CLUSTER_SIMILARITY` | `5`, `0.30`, `0.55`, `0.85` | RAG tuning (Phase 2+) |
| `KNOWLEDGE_MAX_UPLOAD_MB` | `10` | Upload limit (Phase 2) |
| `FIELD_ENCRYPTION_KEY` | blank | Fernet key (Phase 5) |
| `LEADS_NOTIFY_EMAIL` | `owner@demo.local` | Demo booking notifications (Phase 6) |
| `PAYMENT_WEBHOOK_SECRET`, `BKASH_*`, `SSLCOMMERZ_*` | blank / sandbox URLs | Sandbox payment adapters |

## curl examples (hand-testing)

```bash
# Health
curl http://localhost:8001/api/health/

# Swagger + OpenAPI
curl -o NUL http://localhost:8001/api/docs/
curl http://localhost:8001/api/schema/

# Login as demo owner (or register a new user)
curl -X POST http://localhost:8001/api/v1/auth/token/ -H "Content-Type: application/json" \
  -d "{\"email\":\"owner@demo.local\",\"password\":\"demo-pass-1234\"}"

# Register
curl -X POST http://localhost:8001/api/v1/auth/register/ -H "Content-Type: application/json" \
  -d "{\"email\":\"new@example.com\",\"password\":\"V7t!qR2mZx9#\",\"full_name\":\"New User\",\"phone\":\"01712345678\"}"

# Products (search Bangla, filter, order, paginate)
curl "http://localhost:8001/api/v1/products/?search=জামা"
curl "http://localhost:8001/api/v1/products/?category=mens-fashion&ordering=price&page_size=5"

# Cart (guest session header returned by GET /cart/)
curl http://localhost:8001/api/v1/cart/
curl -X POST http://localhost:8001/api/v1/cart/items/ -H "Content-Type: application/json" \
  -H "X-Cart-Session: <session_key>" -d "{\"variant_id\":1,\"quantity\":2}"

# Checkout (Bearer token, own address_id, optional coupon_code)
curl -X POST http://localhost:8001/api/v1/orders/ -H "Authorization: Bearer <access>" \
  -H "Content-Type: application/json" -d "{\"address_id\":1,\"coupon_code\":\"WELCOME10\",\"payment_method\":\"cod\"}"

# Cancel order
curl -X POST http://localhost:8001/api/v1/orders/ORD-2026-000001/cancel/ -H "Authorization: Bearer <access>"

# Initiate COD payment
curl -X POST http://localhost:8001/api/v1/payments/initiate/ -H "Authorization: Bearer <access>" \
  -H "Content-Type: application/json" -d "{\"order_number\":\"ORD-2026-000001\",\"gateway\":\"cod\"}"

# Payment webhook (sandbox normalized contract). Signature = hex HMAC-SHA256(raw_body, PAYMENT_WEBHOOK_SECRET)
# body: {"order_number":"ORD-2026-000001","amount":"1000.00","transaction_id":"txn_1","status":"success"}
curl -X POST http://localhost:8001/api/v1/payments/webhooks/bkash/ \
  -H "Content-Type: application/json" -H "X-Signature: <hmac_hex>" --data-binary @webhook.json

# Reviews (delivered purchase only)
curl http://localhost:8001/api/v1/products/mens-fashion-1/reviews/
```

## Known limitations / notes

- Payments are **sandbox only** (bKash/SSLCommerz adapters never move real money); webhook payloads use a documented normalized sandbox contract signed with `PAYMENT_WEBHOOK_SECRET`. Read official provider docs before any live use.
- Email uses the console backend in dev; configure SMTP env vars in production.
- Seeded product images are URL placeholders (`media/products/seed-XX.jpg`); real assets arrive with the storefront work.
- Product price filters/sorting apply to `price_from` (lowest effective variant price, i.e. sale price when lower).
- `Order.coupon` FK was added in Task 1.7 together with `Coupon`; `StockMovement.order_item` became a real FK once `orders` existed.
- Python default on this machine is 3.14 — always use `py -3.12` / `.venv`.
- Docker Compose currently runs only `db` + `redis`; full-stack compose is Phase 6.

## Files created or changed in this phase (exact paths)

```text
.env.example
.github/workflows/ci.yml
.gitignore
.pre-commit-config.yaml
backend/apps/__init__.py
backend/apps/accounts/__init__.py
backend/apps/accounts/admin.py
backend/apps/accounts/apps.py
backend/apps/accounts/migrations/0001_initial.py
backend/apps/accounts/migrations/0002_alter_user_phone_address.py
backend/apps/accounts/migrations/__init__.py
backend/apps/accounts/models.py
backend/apps/accounts/serializers.py
backend/apps/accounts/urls.py
backend/apps/accounts/views.py
backend/apps/cart/__init__.py
backend/apps/cart/admin.py
backend/apps/cart/apps.py
backend/apps/cart/migrations/0001_initial.py
backend/apps/cart/migrations/__init__.py
backend/apps/cart/models.py
backend/apps/cart/serializers.py
backend/apps/cart/services.py
backend/apps/cart/urls.py
backend/apps/cart/views.py
backend/apps/catalog/__init__.py
backend/apps/catalog/admin.py
backend/apps/catalog/apps.py
backend/apps/catalog/filters.py
backend/apps/catalog/migrations/0001_initial.py
backend/apps/catalog/migrations/0002_alter_stockmovement_order_item.py
backend/apps/catalog/migrations/__init__.py
backend/apps/catalog/models.py
backend/apps/catalog/serializers.py
backend/apps/catalog/urls.py
backend/apps/catalog/views.py
backend/apps/common/__init__.py
backend/apps/common/apps.py
backend/apps/common/pagination.py
backend/apps/common/utils.py
backend/apps/common/validators.py
backend/apps/common/views.py
backend/apps/notifications/__init__.py
backend/apps/notifications/apps.py
backend/apps/notifications/migrations/__init__.py
backend/apps/notifications/signals.py
backend/apps/notifications/tasks.py
backend/apps/notifications/templates/notifications/order_placed.txt
backend/apps/notifications/templates/notifications/order_status_changed.txt
backend/apps/orders/__init__.py
backend/apps/orders/admin.py
backend/apps/orders/apps.py
backend/apps/orders/coupons.py
backend/apps/orders/management/__init__.py
backend/apps/orders/management/commands/__init__.py
backend/apps/orders/management/commands/seed_demo_store.py
backend/apps/orders/migrations/0001_initial.py
backend/apps/orders/migrations/0002_coupon_shippingzone_order_coupon.py
backend/apps/orders/migrations/__init__.py
backend/apps/orders/models.py
backend/apps/orders/serializers.py
backend/apps/orders/services.py
backend/apps/orders/shipping.py
backend/apps/orders/signals.py
backend/apps/orders/urls.py
backend/apps/orders/views.py
backend/apps/payments/__init__.py
backend/apps/payments/admin.py
backend/apps/payments/apps.py
backend/apps/payments/gateways/__init__.py
backend/apps/payments/gateways/base.py
backend/apps/payments/gateways/bkash.py
backend/apps/payments/gateways/cod.py
backend/apps/payments/gateways/registry.py
backend/apps/payments/gateways/sslcommerz.py
backend/apps/payments/migrations/0001_initial.py
backend/apps/payments/migrations/__init__.py
backend/apps/payments/models.py
backend/apps/payments/serializers.py
backend/apps/payments/urls.py
backend/apps/payments/views.py
backend/apps/reviews/__init__.py
backend/apps/reviews/admin.py
backend/apps/reviews/apps.py
backend/apps/reviews/migrations/0001_initial.py
backend/apps/reviews/migrations/__init__.py
backend/apps/reviews/models.py
backend/apps/reviews/serializers.py
backend/apps/reviews/urls.py
backend/apps/reviews/views.py
backend/config/__init__.py
backend/config/asgi.py
backend/config/celery.py
backend/config/settings/__init__.py
backend/config/settings/base.py
backend/config/settings/dev.py
backend/config/settings/prod.py
backend/config/settings/test.py
backend/config/urls.py
backend/config/wsgi.py
backend/manage.py
backend/pyproject.toml
backend/pytest.ini
backend/requirements/base.txt
backend/requirements/dev.txt
backend/requirements/embeddings-local.txt
backend/requirements/lock.txt
backend/requirements/prod.txt
backend/tests/__init__.py
backend/tests/conftest.py
backend/tests/test_accounts.py
backend/tests/test_admin.py
backend/tests/test_cart.py
backend/tests/test_catalog.py
backend/tests/test_checkout.py
backend/tests/test_common_validators.py
backend/tests/test_health.py
backend/tests/test_notifications.py
backend/tests/test_orders_core.py
backend/tests/test_payments.py
backend/tests/test_reviews.py
backend/tests/test_seed_demo_store.py
backend/tests/test_settings.py
docker-compose.yml
docs/API.md
docs/MASTER_BUILD_PROMPT.md
docs/phases/phase-1-ecommerce-backend.md
```
