# Architecture

## Components

```mermaid
flowchart LR
  subgraph Clients
    W[Shadow-DOM widget]
    L[Landing page]
    D[Dashboard SPA]
  end
  N[nginx] --> D
  N --> L
  N --> W
  N -->|/api /admin /static /media| B[Django API + admin]
  B --> P[(PostgreSQL 16 + pgvector)]
  B --> R[(Redis cache / broker)]
  B --> E[LLM + embedding provider]
  CW[Celery worker] --> P
  CW --> E
  CB[Celery beat] --> CW
```

- **Django apps:** `accounts` (JWT users), `catalog/cart/orders/payments/reviews` (demo store + sandbox payments), `tenants` (business, members, widget keys, hours, leads, settings API), `knowledge` (sources, documents, chunks with HNSW index, FAQs, RAG ingestion), `chat` (conversations, messages, tool logs, connectors, RAG agent, public widget API, throttling, widget config cache), `tickets` (escalation, tickets, unanswered clusters, CSAT), `ingestion` (connections, clone, parsers, introspection, merge, mapping, pipeline, resync).
- **Multi-tenancy:** every business-owned row is scoped by `business` and dashboard requests require `X-Business-ID` + membership. Public chat requests authenticate by `X-Widget-Key` + origin allowlist and short-lived session tokens (24h expiry, SHA-256 hash stored).

## Schema-first ingestion pipeline

```mermaid
sequenceDiagram
  participant Owner
  participant API as Connections API
  participant Worker as Celery worker
  participant Git as GitHub
  participant DB as Read-only DB
  Owner->>API: POST /dashboard/connections/
  API->>Worker: run_connection_pipeline_task(id)
  Worker->>Git: shallow clone (allowlist, limits, no execution)
  Worker->>Worker: detect stack + code parsers (LLM fallback)
  Worker->>DB: read-only introspection + write-access check
  Worker->>Worker: merge snapshots, import repo docs, propose mapping
  Owner->>API: GET detail (poll!) → mapping_ready
  Owner->>API: POST mapping/ + confirm/
  API-->>Owner: status confirmed
  Note over Worker,DB: daily beat resync, drift → needs_review
```

Chat tools use `MappedDatabaseConnector` (confirmed mappings + merged schema allowlist, SQLAlchemy Core bound parameters, read-only transaction, statement timeout). Drift or SQL errors become `connector_unavailable` → polite escalation (`reason="other", priority="high"`).

## Chat request flow

```mermaid
sequenceDiagram
  participant C as Customer (widget)
  participant API as Public chat API
  participant S as send_message
  participant A as Agent/RAG
  participant T as Tools
  participant K as Tickets
  C->>API: POST sessions/{id}/messages/
  API->>S: save customer message
  alt ticket open (waiting/with human)
    S-->>API: no LLM, needs_human=true
  else bot mode
    S->>A: answer_question (hybrid search + tool loop)
    A->>T: get_order_status / track / products
    S->>K: should_escalate → escalate (ticket + email on commit)
  end
  API-->>C: reply, sources, confidence, needs_human, ticket_id, ui
  C->>API: GET messages/?after=id (poll every 3s)
```

Widget build: `widget.js` (classic IIFE launcher, tokens CSS inline, fonts injected into host `<head>`) lazy-loads `app.js` (ES module, Preact compat React runtime) on first open into an open Shadow DOM. Budgets: launcher 8.92 KB gzip (limit 9.2 KB), total JS 28.23 KB gzip (limit 60 KB).

Landing: React + Vite + Tailwind using `@asc/design` tokens; hero storefront embeds the built widget inline with `data-demo="order-bn"`, falling back to a static scripted conversation when no widget key is configured.
