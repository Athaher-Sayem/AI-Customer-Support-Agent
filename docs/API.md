# AI Customer Support Agent — API Reference (Phase 1)

Base URL (local dev): `http://localhost:8001`
Swagger UI: `/api/docs/` · OpenAPI schema: `/api/schema/` · Health: `/api/health/`

Auth: `Authorization: Bearer <access_token>` (JWT, 15 min access / 7 day refresh).
Default permission is `IsAuthenticated`; public endpoints are marked below.

## Health & docs

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/health/` | public | `{"status": "ok"}` |
| GET | `/api/docs/` | public | Swagger UI |
| GET | `/api/schema/` | public | OpenAPI 3 schema |

## Accounts

| Method | Path | Auth | Body / notes |
|---|---|---|---|
| POST | `/api/v1/auth/register/` | public | `{email, password, full_name, phone?}` → `201 {user, access, refresh}` |
| POST | `/api/v1/auth/token/` | public | `{email, password}` → `{access, refresh}` |
| POST | `/api/v1/auth/token/refresh/` | public | `{refresh}` → `{access}` |
| GET/PATCH | `/api/v1/auth/me/` | user | profile (`full_name`, `phone`) |
| GET/POST | `/api/v1/addresses/` | user | list/create addresses |
| GET/PATCH/DELETE | `/api/v1/addresses/{id}/` | owner | own addresses only (404 otherwise) |

Address fields: `label, recipient_name, phone, division, district, upazila, details, is_default`.

## Catalog (public)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/categories/` | active categories (paginated) |
| GET | `/api/v1/brands/` | active brands |
| GET | `/api/v1/products/` | filters: `category` (slug, includes children), `brand` (slug), `min_price`, `max_price` (on `price_from`), `color`, `size`, `in_stock`, `search` (EN/BN name/description), `ordering` (`price`, `-price`, `created_at`, `-created_at`, `name`, `-name`), `page`, `page_size` |
| GET | `/api/v1/products/{slug}/` | detail with `variants[]`, `images[]`, `rating_avg`, `rating_count` |

## Cart & wishlist

Cart is per-user when authenticated, or per guest session using header `X-Cart-Session: <session_key>` (returned by `GET /api/v1/cart/`).

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/v1/cart/` | public/any | `{id, session_key, items[], subtotal, item_count}` |
| POST | `/api/v1/cart/items/` | public/any | `{variant_id, quantity}` → 201 item; 400 `{"detail": "Only N left in stock"}` |
| PATCH | `/api/v1/cart/items/{id}/` | cart owner | `{quantity}`; `0` deletes → 204 |
| DELETE | `/api/v1/cart/items/{id}/` | cart owner | 204 |
| POST | `/api/v1/cart/merge/` | user | `{session_key}` merges guest cart (capped at stock) |
| GET/POST | `/api/v1/wishlist/` | user | list / `{product_id}` (201 new, 200 existing) |
| DELETE | `/api/v1/wishlist/{product_id}/` | user | 204 |

## Orders & coupons

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/v1/orders/` | user | Checkout: `{address_id, coupon_code?, payment_method?}` (`cod|bkash|sslcommerz`) → 201 order; 400 on stock/coupon/empty cart |
| GET | `/api/v1/orders/` | user | own orders (paginated) |
| GET | `/api/v1/orders/{order_number}/` | owner | detail with `items[]` and `status_history[]` |
| POST | `/api/v1/orders/{order_number}/cancel/` | owner | allowed only from `pending`/`confirmed`; restores stock |
| POST | `/api/v1/coupons/validate/` | public | `{code, subtotal}` → 200 `{valid, code, discount}` or 400 |

Order statuses: `pending, confirmed, processing, shipped, out_for_delivery, delivered, cancelled, returned, refunded`.
Payment statuses: `unpaid, cod_pending, paid, refund_pending, refunded, failed`.
Order numbers: `ORD-{year}-{6 digits}`.

## Payments

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/v1/payments/initiate/` | owner | `{order_number, gateway}` → 201 `{payment_id, gateway, redirect_url, status}`; 400 already paid/unknown gateway; 404 other user's order; 502 provider error |
| POST | `/api/v1/payments/webhooks/{bkash|sslcommerz}/` | HMAC | Header `X-Signature: hex(HMAC-SHA256(raw_body, PAYMENT_WEBHOOK_SECRET))`. Body `{order_number, amount, transaction_id, status: "success"|"failed"}`. 400 bad signature / amount mismatch; idempotent on repeated success |

## Reviews

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/v1/products/{slug}/reviews/` | public | list reviews |
| POST | `/api/v1/products/{slug}/reviews/` | user | `{order_item_id, rating 1-5, text?}`; only delivered own purchase; 403 other user / not delivered; 400 wrong product / duplicate |

## Admin

Django admin with Unfold theme at `/admin/` (every store model registered; brand green primary palette).
