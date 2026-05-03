---
name: Four mock CX APIs
overview: "Stand up mock CX HTTP APIs under `wm_api/`: four read domains (OMS, logistics, catalog, returns) plus write endpoints for return creation, conditional order cancellation (pre-ship only), and support-case creation for escalations. Data grounded in [customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx](customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx); aligns with §6 inputs in [Walmart Cx-PRD and MVP.pdf](Walmart%20Cx-PRD%20and%20MVP.pdf)."
todos:
  - id: scaffold-wm-api
    content: "Create wm_api/: FastAPI app, SQLite config, requirements, `/docs` smoke run"
    status: completed
  - id: ingest-xlsx
    content: wm_api/scripts/seed_from_xlsx.py — xlsx sheets -> SQLite (mirror columns)
    status: completed
  - id: router-oms-read
    content: "OMS read: GET order by id (items + customer), GET customer orders"
    status: completed
  - id: router-oms-write
    content: "OMS write: POST order cancel with pre-ship guard + clear error if shipped"
    status: completed
  - id: router-logistics
    content: "Logistics: GET shipments by order, GET shipment by id with events"
    status: completed
  - id: router-catalog
    content: "Catalog: GET product + availability; GET products with filters"
    status: completed
  - id: router-returns-read
    content: "Returns read: GET return by id; GET returns by order id"
    status: completed
  - id: router-returns-write
    content: "Returns write: POST create return (validate order exists; assign return_id)"
    status: completed
  - id: router-support
    content: "Support: POST create support_case; GET case by id (escalation flow)"
    status: completed
  - id: verify-sample
    content: "Tests or manual checks: reads match xlsx; writes persist and enforce rules"
    status: completed
isProject: false
---

# Mock CX APIs in `wm_api/`

## Layout

All service code lives under **[wm_api/](wm_api/)** at the capstone project root (sibling to [Policy Documents/](Policy%20Documents/) and the PRD/xlsx assets). Suggested tree:

- `wm_api/app/main.py` — FastAPI app, mount routers.
- `wm_api/app/db.py` — SQLite connection / lifecycle.
- `wm_api/app/routers/` — `oms.py`, `logistics.py`, `catalog.py`, `returns.py`, `support.py`.
- `wm_api/app/repositories/` — SQL per domain (including mutations).
- `wm_api/scripts/seed_from_xlsx.py` — seed from [customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx](customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx) into e.g. `wm_api/data/cx_mock.db` (path via env).
- `wm_api/requirements.txt` — `fastapi`, `uvicorn[standard]`, xlsx loader (`openpyxl` or `pandas`).
- Optional: `wm_api/docker-compose.yml` exposing port 8000.

## PRD alignment (§6 Inputs)

| PRD input | API area | Tables |
|-----------|----------|--------|
| OMS | `oms` | `orders`, `order_items`, `customers` |
| Logistics | `logistics` | `shipments`, `fulfillment_events`, `warehouses` (labels if useful) |
| Catalog | `catalog` | `products`, `inventory`, `warehouses` |
| Returns | `returns` | `returns` |

**Support cases** ([`support_cases`](customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx): `case_id`, `order_id`, `issue`, `status`) are used for **escalations** via a dedicated **`support`** router (not one of the four PRD “inputs,” but required for your write flow).

## Data model (seed columns)

Same as before: customers, products, warehouses, inventory, orders, order_items, shipments, fulfillment_events, returns, support_cases.

## Read API surface

Prefixes stay grouped for clarity (example: `/api/oms`, `/api/logistics`, `/api/catalog`, `/api/returns`, `/api/support`).

- **OMS**: `GET /orders/{order_id}` (items + customer); `GET /customers/{customer_id}/orders`.
- **Logistics**: `GET /orders/{order_id}/shipments`; `GET /shipments/{shipment_id}` + ordered `events`.
- **Catalog**: `GET /products/{product_id}` + availability; `GET /products` with `category`, `q`.
- **Returns**: `GET /returns/{return_id}`; `GET /orders/{order_id}/returns`.
- **Support**: `GET /cases/{case_id}` — fetch created/seeded case for agent verification.

## Write API surface

### 1) Return creation — `returns`

- **`POST /api/returns`** (or `POST /api/returns/orders/{order_id}/returns` — pick one style and document in OpenAPI).
- Body (example): `order_id` (required), `reason` (required), optional `status` default e.g. `"requested"`.
- Behavior: validate `order_id` exists (`404` if not); insert new `returns` row; generate `return_id` (e.g. `RET-` + UUID or monotonic integer); return created resource `201`.
- Optional validation later: line-item level returns — **out of scope** unless dummy data gains line refs; keep order-level for MVP.

### 2) Order cancellation (pre-ship only) — `oms`

- **`POST /api/oms/orders/{order_id}/cancel`** (or `PATCH` with `status=cancelled` — prefer explicit cancel for agent tools).
- **Shipped rule (define in code and tests):** treat order as **already shipped** if **any** row in `shipments` for that `order_id` has a **non-null `ship_date`** (or, if `ship_date` is always null in seed data, fall back to **any `fulfillment_events` row** whose `event_type` indicates carrier handoff — inspect seed values at implementation time and document the single rule you enforce).
- If not shipped: set `orders.status` to a cancelled state (e.g. `"cancelled"`) in SQLite; return `200` with updated order summary.
- If shipped: **`409 Conflict`** (or `422`) with a stable error body, e.g. `{ "code": "ORDER_ALREADY_SHIPPED", "message": "..." }` — no mutation.
- Idempotency: if order already `cancelled`, return `200` with same state (optional but agent-friendly).

### 3) Support case creation (escalations) — `support`

- **`POST /api/support/cases`**
- Body (example): `order_id` (optional if escalation is not order-specific), `issue` (required), optional `status` default `"open"`.
- Generate new `case_id` (e.g. `CASE-` + UUID); insert into `support_cases`; return `201` with full row.
- **`GET /api/support/cases/{case_id}`** for read-back.

## Architecture

```mermaid
flowchart LR
  subgraph data [Data]
    XLSX[xlsx dummy dataset]
    DB[(SQLite wm_api/data)]
  end
  subgraph api [wm_api service]
    OMS[OMS]
    LOG[Logistics]
    CAT[Catalog]
    RET[Returns]
    SUP[Support]
  end
  XLSX --> DB
  DB --> OMS
  DB --> LOG
  DB --> CAT
  DB --> RET
  DB --> SUP
```

- **Transactions**: use SQLite transaction per write; cancel + any future side-effects stay atomic.
- **OpenAPI**: `/docs` documents read + write bodies and error schemas.

## Non-goals (this slice)

- No LLM/agent loop; auth still assumed upstream (optional: `X-Customer-Id` header later for mock auth).
- No compensation/goodwill (per PRD MVP out-of-scope).
- Logging: avoid writing full PII from payloads to application logs.

## Acceptance checks

- Reads: sample IDs from xlsx match JSON.
- **Cancel**: order with no shipment or null `ship_date` → success; after seeding a shipped scenario (or manual insert) → `409` and order unchanged.
- **Return create**: new row visible via `GET /returns/{id}` and list-by-order.
- **Support create**: new case visible via `GET /cases/{id}`.

## Later iterations

- Agent tools calling these endpoints; RAG over [Policy Documents/](Policy%20Documents/).
- Structured analytics logs (PRD §6 outputs).
