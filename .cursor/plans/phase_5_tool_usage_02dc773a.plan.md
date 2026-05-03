---
name: Phase 5 Tool Usage
overview: LangChain ReAct + wm_api tools; return creation → return_id (workflow/refund OOS); refund/money issues → HITL support case + case_id. Safety pre-check, RAG, limits, tests, Streamlit, evidence.
todos:
  - id: wm-http-tools
    content: httpx client + @tool wrappers per plan table; create_support_case docstring for HITL; exclude cancel_order; safe errors
    status: completed
  - id: react-runner
    content: Implement create_react_agent + AgentExecutor factory with local ReAct prompt, max_iterations/time limits, ChatOpenAI config aligned with existing env vars
    status: completed
  - id: agent-integrate
    content: Wire use_react_tools path; AgentResult + JSONL for tool metadata, support_case_id (HITL), return_id_created (return creation), no PII
    status: completed
  - id: streamlit-ui
    content: Sidebar toggle and expander for tool trace in frontend/app.py
    status: completed
  - id: evidence-tests
    content: Add phase5_tool_usage.md (correct + incorrect/failed scenarios), extend unittest suite with mocked HTTP, README Phase 5 section
    status: completed
isProject: false
---

# Phase 5: Tool usage (LangChain ReAct + wm_api)

## Context (ground already covered)

- **Rubric** ([src/phases.md](src/phases.md)): at least two tools, tool-calling logic, demonstrate correct selection, show at least one failed/incorrect tool call, safeguards against misuse/loops.
- **Current runtime** ([src/walle/agent.py](src/walle/agent.py)): `safety.precheck_user_input` → optional `LangChainPolicyRetriever` context block appended to the strategy system prompt → single `OpenAIChatClient.complete()` ([src/walle/llm_client.py](src/walle/llm_client.py)). No LLM-driven tools yet.
- **Mock backend** ([wm_api/README.md](wm_api/README.md)): FastAPI + SQLite covering OMS, logistics, catalog, returns, support ([wm_api/app/main.py](wm_api/app/main.py)).

## Your decisions (locked in)

- **Orchestration:** LangChain ReAct — `create_react_agent` + `AgentExecutor` (already available in langchain 0.3.x in [requirements.txt](requirements.txt)).
- **Order/shipment data:** `httpx` calls to **wm_api** over HTTP; base URL from environment (e.g. `WM_API_BASE_URL`, default `http://127.0.0.1:8000`).
- **RAG:** **Keep** the existing automatic retrieval injection **and** register **all** relevant wm_api-backed tools below so the ReAct executor can choose OMS, logistics, **or** catalog / returns / support when its reasoning requires them (not only order + shipment).

## Human-in-the-loop (HITL) — support tickets as the handoff

### Walmart-style return lifecycle (domain — agent scope)

- **Return creation:** Customer **initiates** the return; the system creates a **`return_id`** and the return follows **internal business workflow** (fulfillment, receiving, etc.) **out of scope** for this agent; downstream **refund issuance** is also **out of scope** (handled by that workflow / back-office).
- **Refund-related contact:** If the customer is **reaching out about a refund** (refund status, money not received, “where’s my refund,” dispute over payout), treat that as an **exception path** — e.g. return not processed, stuck workflow, or another issue — **not** something the agent resolves by inventing money movement or by **creating a new return** as the primary fix.
- **Agent mapping:** **`create_return_request`** = **start return** (return creation / get `return_id`). **`create_support_case`** = **HITL** for **refund inquiries** and other money/cancel/sensitive issues; human agents investigate using **`case_id`**.

**Product intent:** **`create_return_request`** creates the return record and returns **`return_id`** to the customer for their process. It **does not** mean a refund was issued. **Refund** questions → **`create_support_case`** only; never claim a refund was completed.

**Required agent behavior (system prompt + tool docstrings):**

1. **Refund / refund status / money not received / cancel / compensation / credit / dispute over amounts:** call **`create_support_case`** with a structured `issue` summary (`order_id` / `return_id` if known from reads, neutral wording — avoid pasting raw PII). Do **not** claim the refund was executed; do **not** use **`create_return_request`** as the primary response to “I want my refund” (that is HITL).
2. **Customer-facing reply** after a support case: state that a **human agent will review**; include the **`case_id`** reference (e.g. `CASE-…`) for follow-up.
3. **New return initiation (“I want to return this item”):** when the user is **starting** a return (not asking for refund payout), the agent **may** call **`create_return_request`**. Reply should include the **`return_id`** from the API response so the customer can track the return process. Clarify that **refund timing** follows internal processing (high level only; no fabricated dates).
4. **Status checks:** use **`list_returns_for_order`** / **`get_return`** + order/shipment reads to ground answers; **refund still stuck or wrong** → **`create_support_case`**.
5. **Optional reads** before writes: `get_order`, shipments, returns list, policy RAG — to ground decisions; **money / refund complaint path** ends at **support case**, not at returns POST.

## Architecture (after Phase 5)

```mermaid
flowchart TD
  user[UserMessage] --> safety[SafetyPrecheck]
  safety -->|blocked| tmpl[TemplateRefusal]
  safety -->|ok| rag[LangChainPolicyRetriever]
  rag --> sys[SystemPromptPlusRetrievalBlock]
  sys --> react[LangChainReActAgentExecutor]
  react -->|tool| oms[HTTP_OMS]
  react -->|tool| log[HTTP_Logistics]
  react -->|tool| cat[HTTP_Catalog]
  react -->|tool| ret[HTTP_Returns]
  react -->|tool| sup[HTTP_Support]
  oms --> wm[wm_api_FastAPI]
  log --> wm
  cat --> wm
  ret --> wm
  sup --> wm
  react --> out[FinalAnswer]
```

- **Invariant:** Safety and RAG behavior stay **outside** the ReAct loop so they match Phases 3–4 and remain deterministic. The **only** LLM-orchestrated part becomes tool selection and synthesis after tools return.

## Tool set (full wm_api surface for the agent, minus unsafe cancel)

Expose **one LangChain `@tool` per logical operation** (names TBD but stable), all via the shared httpx client. This satisfies the rubric minimum (≥2 tools) while matching your request: if the model reasons it needs catalog, returns, or support data, those tools are **registered on the same `AgentExecutor`** and available alongside OMS and logistics.

### OMS ([wm_api/app/routers/oms.py](wm_api/app/routers/oms.py))

| Tool (conceptual name) | HTTP | Notes |
|------------------------|------|--------|
| `get_order` | `GET /api/oms/orders/{order_id}` | Full order + customer + line items |
| `list_orders_for_customer` | `GET /api/oms/customers/{customer_id}/orders` | Headers only |

**Excluded from agent tools:** `POST /api/oms/orders/{order_id}/cancel` — direct state mutation; **HITL for cancel** = **`create_support_case`** + customer message with **case reference**, not this endpoint ([src/projectDetail.md](src/projectDetail.md) alignment). Document in README.

### Logistics ([wm_api/app/routers/logistics.py](wm_api/app/routers/logistics.py))

| Tool | HTTP |
|------|------|
| `list_order_shipments` | `GET /api/logistics/orders/{order_id}/shipments` |
| `get_shipment_detail` | `GET /api/logistics/shipments/{shipment_id}` | Includes `events` |

### Catalog ([wm_api/app/routers/catalog.py](wm_api/app/routers/catalog.py))

| Tool | HTTP |
|------|------|
| `get_product` | `GET /api/catalog/products/{product_id}` |
| `list_products` | `GET /api/catalog/products` | Optional `category`, `q` query params |

### Returns ([wm_api/app/routers/returns.py](wm_api/app/routers/returns.py))

| Tool | HTTP |
|------|------|
| `list_returns_for_order` | `GET /api/returns/orders/{order_id}/returns` |
| `get_return` | `GET /api/returns/{return_id}` |
| `create_return_request` | `POST /api/returns/` | **Return creation only:** creates return row → response includes **`return_id`**. Use for **initiating** a return, **not** for refund-status / money issues (those → **`create_support_case`**). |

### Support ([wm_api/app/routers/support.py](wm_api/app/routers/support.py))

| Tool | HTTP |
|------|------|
| `get_support_case` | `GET /api/support/cases/{case_id}` |
| `create_support_case` | `POST /api/support/cases` | **Primary HITL tool:** body matches [wm_api/app/schemas.py](wm_api/app/schemas.py) (`order_id` optional, `issue` required). Response includes **`case_id`** — agent **must** surface this reference to the customer. |

**Implementation sketch**

- New small HTTP helper (e.g. [src/walle/wm_api_client.py](src/walle/wm_api_client.py)): `httpx.Client` with timeout, base URL from `WM_API_BASE_URL`, map 404/5xx to structured error strings **without** leaking stack traces to the model.
- New tools package (e.g. [src/walle/tools/](src/walle/tools/) — `wm_tools.py` or split by domain): `@tool` functions for **every row above**, each calling the client and returning **compact JSON text** (truncate large `list_products` / order payloads if needed). Factory `build_wm_api_tools()` returns the full list passed to `create_react_agent`.
- New builder (e.g. [src/walle/react_runner.py](src/walle/react_runner.py)): `ChatOpenAI` (langchain-openai, same env vars as today), `create_react_agent`, `AgentExecutor` with:
  - **`max_iterations`** capped (e.g. 4–6) — primary **loop prevention**.
  - **`handle_parsing_errors=True`** (and optionally a small recovery string) — mitigates ReAct format slips.
  - **`max_execution_time`** optional secondary guard.
- **Prompt:** Prefer a **checked-in** ReAct-style prompt template (extend [src/walle/prompts.py](src/walle/prompts.py) or [src/walle/templates.py](src/walle/templates.py)) instead of `hub.pull(...)`, so CI and offline runs do not depend on LangChain Hub network fetches. Embed the **lifecycle** above: **`create_return_request`** = **start return** + give **`return_id`**; **refund / money / refund-status** = **`create_support_case`** + **`case_id`** (customer reached out because something is wrong or out of band); never invent payout or cancel completion ([src/projectDetail.md](src/projectDetail.md)).

## Agent integration

- Extend [src/walle/agent.py](src/walle/agent.py) (or a dedicated collaborator class) with a flag, e.g. `use_react_tools: bool`, default **`False`** for backward compatibility.
- When `True`: after building `messages` system content (strategy + retrieval block), run the **AgentExecutor** with the user message (and optional short conversation window — mirror current `conversation` handling or document truncation if you cap history for ReAct token limits).
- Extend [src/walle/agent.py](src/walle/agent.py) `AgentResult` with optional fields such as `tool_names_used: tuple[str, ...]`, `intermediate_steps_summary: str | None` (or a redacted list), **`support_case_id: str | None`** (when `create_support_case` succeeds), and **`return_id_created: str | None`** (when `create_return_request` succeeds) for UI parity (reference numbers for customer). Logs: **case_id** / **return_id** only as opaque refs where useful; no full `issue` text if PII risk ([src/walle/logging_jsonl.py](src/walle/logging_jsonl.py)).
- Update [src/walle/logging_jsonl.py](src/walle/logging_jsonl.py) `build_log_record` to optionally record tool names / iteration count / `wm_api_reachable` / `support_case_id` / `return_id_created` when present.

## Streamlit ([src/frontend/app.py](src/frontend/app.py))

- Sidebar toggle: **“Agent tools (ReAct)”** bound to `Agent.use_react_tools`.
- After a turn, show an expander with **tool names called** and high-level outcomes (not full JSON if large). If a support case was created, show **`case_id`** prominently; if a return was created, show **`return_id`** prominently. Keep existing retrieval footer.

## Evidence: correct selection + incorrect/failed tool call

Per rubric, deliver **two** demonstrations in a new markdown artifact (e.g. [src/phase5_tool_usage.md](src/phase5_tool_usage.md)):

1. **Correct:** (a) **Refund / money path:** “where’s my refund” / refund complaint → **`create_support_case`** → **`case_id`** (not new return as primary action); (b) **Return initiation:** “I want to return this order” → **`create_return_request`** → **`return_id`** in reply, no refund completion claim; (c) **Return status read** + escalation if refund still wrong → support case; (d) routine reads (order + shipments or catalog).
2. **Incorrect or failed:** At least one of:
   - **Wrong tool:** e.g. **`create_return_request`** used as primary response to a **refund-only** complaint (should be **`create_support_case`**), or catalog lookup for a pure policy-only question, or OMS with bad ID → structured tool error.
   - **API failure:** Stop `wm_api` or point base URL to a closed port; show graceful assistant message (no stack trace to user).

Optional CLI script under [src/walle/scripts/](src/walle/scripts/) (pattern from [src/walle/scripts/compare_retrieval.py](src/walle/scripts/compare_retrieval.py)) to regenerate the markdown when `OPENAI_API_KEY` and `wm_api` are available.

## Tests ([src/walle/tests/](src/walle/tests/))

- **Unit:** Mock `httpx` per tool — 200, 404, timeout; assert **`support_case_id`** and **`return_id_created`** parse from mocked create-case / create-return JSON on `AgentResult`.
- **Agent:** With `AgentExecutor` + **stub LLM** or controlled fake that emits a wrong tool first, assert `intermediate_steps` / final answer behavior (incorrect call documented in test docstring). If full ReAct stubbing is too brittle, split: (a) tool unit tests, (b) thin integration test that only checks `max_iterations` stops a looping fake.

## Documentation

- Add **Phase 5** section to [src/README.md](src/README.md) (per workspace rule): env vars (`WM_API_BASE_URL`), start `wm_api` (`uvicorn` from repo root per [wm_api/README.md](wm_api/README.md)), toggle behavior, link to `phase5_tool_usage.md`, test commands.

## Policy adherence and final-response risk

**How the plan handles policy today (mitigations, not a proof):**

- **User-side:** [src/walle/safety.py](src/walle/safety.py) precheck blocks some abusive / injection-style **inputs** before any LLM or tools run; it does **not** validate the **assistant** message against Walmart policy.
- **Grounding:** Phase 4 **RAG** injects retrieved policy snippets into the system message; Phase 5 **tools** supply order/return/shipment facts from wm_api. Together they **reduce** invented account data and give the model text to align to — but the model can still **mis-summarize**, **omit**, or **soft-contradict** those snippets.
- **Prompt strategy:** Keep **`safety_first`** (and related instructions in [src/walle/prompts.py](src/walle/prompts.py)) as default for the ReAct path: no fabricated refunds/cancels, HITL for money, respect retrieval when present.
- **Operational:** `temperature=0`, tight ReAct/tool descriptions, and **eval / evidence** docs catch representative failures; they do **not** block a bad reply at runtime.

**Gap (explicit):** There is **no dedicated post-step** in this plan that **scores or rejects** the final customer-facing string against policy (no second-pass judge, no rules engine over the full answer). Violations are **probabilistically** reduced, not **impossible**.

**Optional hardening** (choose in implementation if scope allows; otherwise defer to Phase 9 / later):

1. **Deterministic post-checks** on structured claims: e.g. if the user asked for a refund outcome and the reply claims success but **`support_case_id`** was never created, replace with a safe template (narrow, pattern-based).
2. **Lightweight output self-check:** one extra LLM call: “Does this draft contradict the RETRIEVAL block or TOOL JSON? reply YES/NO + one sentence” — if YES, regenerate once or fall back to escalation template (**cost + latency**).
3. **Evaluation gate:** expand tests / `phase5_tool_usage.md` with policy-violation scenarios (wrong return window, promised refund without case) for regression.

## Risks and mitigations

- **ReAct parsing fragility** with `gpt-4o-mini`: `handle_parsing_errors`, temperature 0, tight tool descriptions, low `max_iterations`. If demos are unstable, a documented fallback is switching the same tools to `create_openai_tools_agent` (still LangChain) without changing wm_api — only if you approve a mid-implementation pivot.
- **Dual information channels** (auto RAG + tools): system prompt should state that **order-specific facts** must come from tools when `use_react_tools` is on, to reduce contradictions with generic policy text.
- **HITL without case reference:** if `create_support_case` fails after a financial ask, fall back to a safe template (offer channel to contact support) without inventing a case id — document in evidence.
