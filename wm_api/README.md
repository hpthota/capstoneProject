# Walmart CX Mock APIs (`wm_api`)

## Quick reference (for humans and AI agents)

| Item | Value |
|------|--------|
| **What** | FastAPI service exposing mock **OMS**, **logistics**, **catalog**, **returns**, and **support** APIs over **SQLite** |
| **Data source** | Workbook in this folder: `customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx` (sheets become SQL tables) |
| **Default DB file** | `wm_api/data/cx_mock.db` |
| **Interactive docs** | `GET /docs` (Swagger UI), `GET /redoc` |
| **Health** | `GET /health` → `{"status":"ok"}` |
| **Auth** | None (assume upstream authentication in real deployments) |
| **Python deps** | Install from repo root: `requirements.txt` (use shared `.venv/` there; see *How to run*) |

**AI agent tip:** Prefer calling `/docs` OpenAPI for exact schemas. All JSON field names match seeded column names (e.g. `order_id`, `shipment_id`). Writes persist in SQLite until you re-seed or delete the DB file.

---

## Features

### Order management (OMS) — `/api/oms`

- **Read:** Full order with nested **customer** and **line items** (`order_items`).
- **Read:** List orders for a **customer** (order headers only, no line items).
- **Write:** **Cancel order** only if the order is not considered shipped (see *Limitations / business rules*).
- **Idempotency:** Cancel on an already `CANCELLED` order returns **200** with the current order payload.

### Logistics — `/api/logistics`

- List **shipments** for an order.
- Get one **shipment** with ordered **fulfillment_events** (`events` array).

### Catalog — `/api/catalog`

- Get **product** with **availability** joined from **inventory** and **warehouses** (per-warehouse quantity and location).
- List **products** with optional filters: `category` (exact match), `q` (case-insensitive substring on `name`).

### Returns — `/api/returns`

- **Read:** Return by `return_id`; list returns for an `order_id`.
- **Write:** Create return at **order** level (`order_id`, `reason`, optional `status`); server assigns `return_id` (`RET-` + short hex).

### Support (escalations) — `/api/support`

- **Read:** Support case by `case_id`.
- **Write:** Create case (`issue` required; `order_id` and `status` optional); server assigns `case_id` (`CASE-` + short hex).

---

## API surface (paths and methods)

Base URL in examples: `http://127.0.0.1:8000`.

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness |
| GET | `/api/oms/orders/{order_id}` | Order + customer + items |
| GET | `/api/oms/customers/{customer_id}/orders` | Orders for customer |
| POST | `/api/oms/orders/{order_id}/cancel` | Cancel if allowed |
| GET | `/api/logistics/orders/{order_id}/shipments` | Shipments for order |
| GET | `/api/logistics/shipments/{shipment_id}` | Shipment + `events` |
| GET | `/api/catalog/products/{product_id}` | Product + `availability` |
| GET | `/api/catalog/products` | List products (`category`, `q`) |
| GET | `/api/returns/orders/{order_id}/returns` | Returns for order |
| GET | `/api/returns/{return_id}` | Single return |
| POST | `/api/returns/` | Create return (JSON body) |
| POST | `/api/support/cases` | Create support case (JSON body) |
| GET | `/api/support/cases/{case_id}` | Get support case |

### Request bodies (writes)

**`POST /api/returns/`**

```json
{
  "order_id": "ORD_xxxxxxxx",
  "reason": "string",
  "status": "requested"
}
```

- `status` optional; default `"requested"`.

**`POST /api/support/cases`**

```json
{
  "order_id": "ORD_xxxxxxxx",
  "issue": "Customer requests supervisor",
  "status": "open"
}
```

- `order_id` optional (omit for non-order escalations).
- `status` optional; default `"open"`.

### Notable error responses

| Situation | HTTP | Notes |
|-----------|------|--------|
| Unknown `order_id` / `customer_id` / resource | **404** | Plain `detail` string or missing row |
| Cancel when a qualifying shipment exists | **409** | `detail` is an object: `{"code":"ORDER_ALREADY_SHIPPED","message":"..."}` |
| Create return for missing order | **404** | `"Order not found"` |

---

## How to run

### Prerequisites

- **Python 3.10+ required** (Pydantic/FastAPI use `str | None` and similar syntax; **3.9 will fail** at import). Prefer **`python3.11`** (Homebrew: `/opt/homebrew/bin/python3.11`).
- Workbook file **`customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx`** must live in the **`wm_api/`** directory (default seed path). Override with `WM_API_XLSX` or `--xlsx` if you relocate it.

### Virtual environment and dependencies

Dependencies are declared once at the **capstone project root** (`../requirements.txt` relative to this folder). Create and use a single **`.venv`** there:

```bash
cd ..                    # repository root (parent of wm_api/)
rm -rf .venv             # only if replacing an old venv (e.g. Python 3.9)
python3.11 -m venv .venv   # or: python3.10 -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
python --version             # should show 3.10.x or 3.11.x
pip install -r requirements.txt
```

Packages: **FastAPI**, **Uvicorn**, **httpx** (test client). After activation, use `python`, `pip`, and `uvicorn` from the venv for seeding, serving, and tests.

### Seed the database

Seeding reads the workbook with the **standard library only** (no `openpyxl`). It recreates the SQLite file.

```bash
# from repository root, with .venv activated:
cd wm_api
python scripts/seed_from_xlsx.py
```

Optional overrides:

```bash
python scripts/seed_from_xlsx.py --db ./data/cx_mock.db --xlsx ./customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx
```

Environment defaults (also used by the app for paths):

| Variable | Meaning |
|----------|---------|
| `WM_API_DB` | SQLite file path (runtime reads this on each connection) |
| `WM_API_XLSX` | Workbook path for the seed script defaults (`app.config`) |

### Start the server

From `wm_api/` with `PYTHONPATH` including the package root:

```bash
cd wm_api
export WM_API_DB="$(pwd)/data/cx_mock.db"   # optional; same as default
PYTHONPATH=. uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

(Use the venv’s `uvicorn` after `source ../.venv/bin/activate`.)

Then open **http://127.0.0.1:8000/docs**.

### Run tests

```bash
cd wm_api
PYTHONPATH=. python -m unittest discover -s tests -p 'test_*.py' -v
```
- **`test_sqlite_rules`:** Always runs; checks shipped/cancel rules and inserts.
- **`test_http_api`:** Skips if FastAPI is not installed (`pip install -r ../requirements.txt` from the activated venv); otherwise exercises HTTP endpoints against a temporary seeded DB.

### Run agent
Interactive customer chat (Streamlit) — this is the main “run the agent” path for Phases 5–6 (ReAct + tools + planner/memory)

```bash
export OPENAI_API_KEY=...   # required for a live model
PYTHONPATH=src python -m streamlit run src/frontend/app.py
```
---

## Limitations and assumptions

1. **Mock only** — Not connected to real Walmart or production systems. Safe for demos and agent tool-calling practice.
2. **No authentication or authorization** — Any client can read/write. Do not expose on the public internet without a gateway and auth.
3. **SQLite file** — Single-file DB; concurrent writers are limited. Fine for local/dev; not a production HA datastore.
4. **Cancellation rule** — An order is treated as **already shipped** if there exists any row in **`shipments`** for that `order_id` with a **non-null, non-blank `ship_date`**. There is **no** fallback to `fulfillment_events` in the current implementation.
5. **Cancel status value** — Successful cancel sets `orders.status` to **`CANCELLED`** (uppercase), matching the seed dataset style.
6. **Returns** — **Order-level** only; no `order_items` line references in the API or schema.
7. **Data freshness** — Re-running the seed script **deletes and recreates** the DB; any writes from API calls are lost.
8. **PII** — Seed data includes customer-like fields. Do not log full request/response bodies in real environments if policy forbids it.

---

## Project layout (for navigation)

Repository root (parent of `wm_api/`):

```
capstoneProject/
  requirements.txt          # shared Python dependencies
  .venv/                    # local virtualenv (gitignored; create with python -m venv .venv)
  wm_api/
    README.md               ← this file
    customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx  ← seed workbook
    data/                   ← cx_mock.db (gitignored when present)
    scripts/seed_from_xlsx.py
    app/
      main.py               # FastAPI app + router mounts
      db.py                 # SQLite connection; respects WM_API_DB
      config.py             # Default paths
      seed_db.py            # Load xlsx → SQLite
      xlsx_stdlib.py        # Minimal xlsx reader (zip/XML)
      schemas.py            # Pydantic bodies for writes
      routers/              # HTTP layer
      repositories/         # SQL layer
    tests/                  # unittest suite
```

---

## For AI agents (tool design hints)

- Use **GET `/docs`** or **`/openapi.json`** to stay aligned with request/response shapes.
- After **POST** creates a resource, use the returned **`return_id`** or **`case_id`** for follow-up **GET**s.
- On cancel failures, inspect **`detail.code === "ORDER_ALREADY_SHIPPED"`** (inside JSON **`detail`**) rather than parsing free text.
- If lookups return **404**, verify IDs against **`/api/oms/orders/{id}`** or list endpoints; IDs in the workbook are strings like `ORD_…`, `CUST_…`, `SHIP_…`, `RET_…`, `CASE_…`.

If something in this README disagrees with the running service, treat **OpenAPI (`/docs`) and the code under `app/routers/`** as authoritative.
