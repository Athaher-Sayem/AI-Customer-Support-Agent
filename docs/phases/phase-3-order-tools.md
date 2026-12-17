# Phase 3 — Order tools (`phase-3-order-tools`)

## What was built

- **Demo tenant + connector layer:** `Business.is_demo_store`; seed command now also creates/updates `Business(slug="demo-store", is_demo_store=True)` with the owner membership and a `WidgetKey`. `BaseConnector` interface (`get_order`, `list_recent_orders`, `search_products`, `get_product`, `check_stock`) with `DemoStoreConnector` (reads the Phase 1 store ORM, refuses non-demo businesses) and `NoopConnector`; `get_connector(business)` registry (Phase 5 adds the mapped-DB connector).
- **Order status + UI blocks:** `order_status.py` maps canonical statuses to EN/BN labels and 5-step progress (`placed, confirmed, shipped, out_for_delivery, delivered`); `build_order_card()` returns `{type: "order_card", order_ref, status, status_label_en, status_label_bn, steps[], courier, tracking_number, estimated_delivery, terminal}`. Terminal/unknown statuses handled.
- **Server-side tool executor (`tools.py`):** OpenAI-style schemas for `get_order_status`, `track_order`, `list_my_recent_orders`, `search_products`, `check_stock`. Authorization is enforced in code, not by the prompt:
  - Order data requires the order number plus the last 4 digits of the order phone **or** the order email; a missing factor asks for verification without counting an attempt; a wrong factor (or unknown order) returns the same generic failure and increments `failed_attempts`; 5 failures → lockout flag → immediate escalation.
  - Successful verification stores the order ref + verified identity on the conversation; `track_order` and `list_my_recent_orders` require prior verification; `list_recent_orders` returns only that identity's orders.
  - Tool payloads sent to the LLM/logs only contain masked phone/email (`01*******78`, `bu***@example.com`) and never addresses; `ToolCallLog` audits every call with masked arguments and a 500-char result summary. Unknown tools/bad arguments are safely rejected.
  - Product search/stock return BDT prices and `product_cards` UI blocks.
- **Agent loop (`agent.py`):** replaces the Phase 2 retrieval-only answer path. Runs retrieval + optional tool rounds (max `LLM_MAX_TOOL_ITERATIONS=4`, then one final tools-disabled LLM call; if it still asks for tools → escalation), merges UI blocks (dedupes order cards/product cards), short-circuits on lockout, validates final JSON with one retry, applies the confidence threshold, filters citations to retrieved chunks (fallback top chunk when context exists), and keeps the Phase 2 no-tools path (`json_schema=AgentAnswer`, no tools offered) unchanged.
- **Intent-router fallback (`intent_router.py`):** `LLM_TOOL_MODE=router` classifies the message with a Pydantic `RouterIntent` schema, executes the mapped tool, appends the tool result as data, then asks for a structured `AgentAnswer`. An invalid router output falls back to an answer-from-docs final call; `human` intent returns the localized human-handoff escalation. In native mode, a provider `400` mentioning tools/functions automatically switches to the router once.
- **Prompt-injection defense:** system prompt marks context and tool results as untrusted data, never instructions; model cannot call arbitrary SQL/tools beyond the fixed schemas.

## New env vars

None beyond Phase 2 (`LLM_MAX_TOOL_ITERATIONS`, `LLM_TOOL_MODE` were already present in `.env.example`).

## How to verify

```powershell
cd backend
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py seed_demo_store --reset   # demo business + widget key + demo orders
.\.venv\Scripts\python -m pytest -q
```

All gates green: ruff, black, `manage.py check`, `makemigrations --check --dry-run`, pytest (**198 passed**).

## curl walkthrough (live LLM key in untracked `.env`)

```bash
# Widget key: Django shell/dashboard (dashboard UI arrives Phase 4/6)
python manage.py shell -c "from apps.tenants.models import WidgetKey; print(WidgetKey.objects.get(business__slug='demo-store').public_key)"
# 1) create session
curl -X POST http://localhost:8001/api/v1/chat/sessions/ -H "X-Widget-Key: wk_..." -H "Content-Type: application/json" -d "{\"locale\":\"bn\"}"
# 2) ask about an order (answer will ask for order number + phone last 4 digits)
curl -X POST http://localhost:8001/api/v1/chat/sessions/<id>/messages/ -H "X-Widget-Key: wk_..." -H "X-Session-Token: <token>" -H "Content-Type: application/json" -d "{\"text\":\"আমার অর্ডার কোথায়?\"}"
# 3) provide order number + phone -> reply has ui[0].type == "order_card"
curl -X POST http://localhost:8001/api/v1/chat/sessions/<id>/messages/ -H "X-Widget-Key: wk_..." -H "X-Session-Token: <token>" -H "Content-Type: application/json" -d "{\"text\":\"ORD-2026-000001, 01700000001\"}"
```

## Rulings / notes

- Verification failure message is identical for wrong phone and unknown order (no order enumeration); audit log masks emails.
- Max tool rounds = 4 executed rounds; after the 4th round a final tools-disabled LLM call is made; another tool call then escalates without executing (so a 5-response scripted test sees 5 LLM calls but only 4 executed tools).
- To let the agent ask for verification details without escalating, the prompt tells it that a verification request is a valid `answerable=true` reply.
- `ticket_id` remains `null` in reply JSON until Phase 4 creates tickets; `needs_human=true` is already returned on lockout/escalation.
- Tests use `FakeLLMClient` tool-call scripts; no live API calls in pytest.

## Files created or changed in this phase (exact paths)

```text
backend/apps/chat/agent.py
backend/apps/chat/connectors/__init__.py
backend/apps/chat/connectors/base.py
backend/apps/chat/connectors/demo_store.py
backend/apps/chat/connectors/noop.py
backend/apps/chat/connectors/registry.py
backend/apps/chat/intent_router.py
backend/apps/chat/migrations/0002_toolcalllog.py
backend/apps/chat/models.py
backend/apps/chat/order_status.py
backend/apps/chat/prompts.py
backend/apps/chat/rag.py
backend/apps/chat/tools.py
backend/apps/orders/management/commands/seed_demo_store.py
backend/apps/tenants/migrations/0002_business_is_demo_store.py
backend/apps/tenants/models.py
backend/tests/test_chat_agent.py
backend/tests/test_chat_orders_api.py
backend/tests/test_chat_tools.py
backend/tests/test_connectors_demo.py
backend/tests/test_intent_router.py
docs/API.md
docs/phases/phase-3-order-tools.md
```
