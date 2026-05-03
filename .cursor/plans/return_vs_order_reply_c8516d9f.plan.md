---
name: Return vs order reply
overview: The mock DB does contain a return for `ORD_0000011`, but the agent’s reply came from the OMS-only path because **`list_returns_for_order` never ran** on that turn. In this codebase that happens when return intent is not detected from the messages passed into `run_react_turn`, even though the schema and API support returns.
todos:
  - id: repro-trace
    content: Reproduce in Streamlit without refresh; confirm Tool trace includes list_returns_for_order on ORD turn when prior user said “my return”.
    status: completed
  - id: optional-hardening
    content: If gaps remain, extend return routing (topic_coarse / full-conversation topic) in react_runner.merge or return_intent — only after confirming repro.
    status: completed
isProject: false
---

# Why the agent answered with order details instead of return details

## What the data layer actually has

- [`wm_api/app/routers/returns.py`](wm_api/app/routers/returns.py) exposes `GET /api/returns/orders/{order_id}/returns`, backed by the `returns` table.
- The seeded [`wm_api/data/cx_mock.db`](wm_api/data/cx_mock.db) includes a row for **`ORD_0000011`** (e.g. `return_id` `RET_C7ZQZK1I`, `status` `REQUESTED`). So the API can answer return questions when the agent calls the returns endpoint.

## How WALLE is supposed to choose returns vs OMS

In [`src/walle/react_runner.py`](src/walle/react_runner.py), after one ReAct pass:

1. **Order JSON** — If the **current** user message contains `ORD_[digits]` but ReAct never called `get_order`, the runner **injects** `get_order` (by design only the **current** turn is scanned for `ORD_*`, see comment at lines 244–246).
2. **Return JSON** — `list_returns_for_order` is injected **only when** `return_intent_in_recent_user_messages(user_text, conversation)` is true (lines 255–256, 262–283). That helper concatenates the **last 12 user-only** lines from `conversation` plus the **current** `user_text` and regex-matches phrases like `my return`, `returns`, `RMA`, etc. (lines 71–88).
3. **Forced summarizer** — If the combined bundle contains a `## Returns for` section, the system prompt tells the model to **lead with return facts** (lines 318–335). If there is **no** returns section, it uses the **OMS-only** prompt (lines 336–345), which matches the reply you saw (delivered, line items, prices).

So: **your tool trace showing no `list_returns_for_order` means the returns bundle was never built** for that turn, and the summarizer defaulted to order-centric JSON.

## Most likely reason (given Streamlit + no `list_returns_for_order`)

`return_intent` was **false** on the `ORD_0000011` turn, so the programmatic `list_returns_for_order` block was skipped. The usual ways that happens in this architecture:

- **Prior user wording not visible to the helper** — e.g. page refresh / new Streamlit session so `st.session_state.messages` no longer contains “Tell me about my return” when building `history` (see [`src/frontend/app.py`](src/frontend/app.py) lines 110–112: `history` is all messages **except** the latest user line). If the earlier turn was lost, the current blob is only `ORD_0000011`, which does **not** match `_RETURN_INTENT_RE`.
- **Less common:** `conversation` passed to `Agent.run_turn` missing or malformed (wrong `role` string so user lines are skipped), or an older checkout without the Phase 5 §5 behavior in [`src/phase5_findings.md`](src/phase5_findings.md).

Streamlit’s wiring is correct **when** `messages` still contains the first user turn: the regression test [`src/walle/tests/test_phase5.py`](src/walle/tests/test_phase5.py) `test_programmatic_list_returns_and_order_when_return_intent` encodes exactly “Tell me about my return” then bare `ORD_0000011` and expects `list_returns_for_order` in `tool_names`.

## Secondary nuance (memory topic, not root of missing tool)

[`src/walle/persistent_memory.py`](src/walle/persistent_memory.py) `merge_memory_slice` sets `topic_coarse` from **`infer_topic_coarse(user_text)` only** (line 193). A bare `ORD_*` line matches `ord_` and becomes **`order_status`**, which can **override** the usefulness of persisted topic for hints — but **return intent for tool injection does not read `topic_coarse`**, so this alone does not remove `list_returns_for_order`; it mainly mislabels the session-memory hint when the user’s *current* line is only an order id.

## Suggested next steps (after you confirm)

1. **Reproduce with Tool trace open** — On the `ORD_*` turn, confirm whether `history` in the browser session actually includes the prior “Tell me about my return” user message (no refresh between turns).
2. **If you want a code hardening (optional follow-up work)** — Broaden return routing so a bare `ORD_*` still fetches returns when **`topic_coarse` is `return_refund`** from persisted memory, or when **`infer_topic_coarse`** is applied to a **conversation + current text** blob (not `user_text` alone), so an order-id-only follow-up stays return-oriented without relying solely on regex over prior user lines.
