---
name: Order lookup denial fix
overview: "Original issue: ReAct was off in the UI while wm_api ran, so the chat-only path could not call `get_order`. **Product change (requested):** In Streamlit, ReAct + wm_api tools are **always enabled**; remove the sidebar toggle so Walmart customers never see or control `use_react_tools`. CLI `Agent` and tests keep `use_react_tools` as an optional flag unless you later change those too."
todos:
  - id: streamlit-always-react
    content: Remove `use_react_tools` toggle from [`src/frontend/app.py`](src/frontend/app.py); pass `use_react_tools=True` to `Agent` and `set_use_react_tools(True)` (or omit setter if constructor is enough each run).
    status: completed
  - id: streamlit-copy-meta
    content: "Adjust caption/footer in `app.py`: drop misleading ‘no live data’ tone where appropriate; optionally remove redundant `_ReAct tools: on` from customer-visible meta (keep Tool trace expander for demo ops if desired, or move to sidebar dev-only — your call at implement time)."
    status: completed
  - id: docs-phase5
    content: "Update [`src/README.md`](src/README.md) Phase 5 / Streamlit section: no sidebar toggle; state that the chat UI always uses ReAct + wm_api. Per workspace rules, keep phases in separate sections."
    status: completed
  - id: docs-phase5-md
    content: Update [`src/phase5_tool_usage.md`](src/phase5_tool_usage.md) prerequisites (remove ‘enable sidebar toggle’; say tools are always on in Streamlit).
    status: completed
  - id: validate-order-id
    content: If tools run but observation is error/404, pick a seeded `order_id` from wm_api `/docs` or the workbook-backed DB.
    status: completed
  - id: optional-react-system-addendum
    content: (Optional) In `agent.py` `_run_react_turn`, append a line that mock API tool observations are authoritative for order/shipment facts.
    status: completed
isProject: false
---

# Root cause and fix: order lookup returns generic denial

## What you observed (mapped to code)

| Turn | User expectation | Actual behavior |
|------|------------------|-----------------|
| 1 | Order status | Model asks for `order_id` — consistent with [`safety_first`](src/walle/prompts.py) rule 3 (“ask for order_id; do not guess”). |
| 2 | Status for `ORD_0000304` | Model denies live access — consistent with **no tools** + rules 1–2 (“never invent… if you do not have live data, say so”). |

## Root cause (confirmed)

You reported **ReAct toggle OFF** and **wm_api running**. That combination explains the transcript exactly.

1. **Tools path was gated off in the UI**  
   In [`src/frontend/app.py`](src/frontend/app.py), `use_react_tools` defaulted to `False` via a sidebar toggle (since removed from **plan scope** — see **Implementation request** below).

2. **When tools are off, the agent never calls wm_api**  
   [`src/walle/agent.py`](src/walle/agent.py) branches: ReAct only if `self._use_react_tools`; otherwise `OpenAIChatClient.complete` only — **no** `get_order` / `list_order_shipments`.

3. **Default strategy tells the model not to fabricate order facts**  
   [`default_strategy_id()`](src/walle/prompts.py) is `safety_first`, which requires saying when there is no live data — **always** true in chat-only mode.

4. **wm_api running did not help**  
   Tools and [`react_runner`](src/walle/react_runner.py) are only used from `_run_react_turn` when `use_react_tools` is true.

## Implementation request (Streamlit UX)

**You asked:** no toggle; **always** ReAct + wm_api in the Streamlit app; **customers must not** be able to switch agent tools off.

**Concrete changes:**

- **[`src/frontend/app.py`](src/frontend/app.py):** Delete the `st.toggle` for “Agent tools (ReAct + wm_api)”. Use a module-level or local constant, e.g. `USE_REACT_TOOLS = True`, and pass `use_react_tools=True` into `Agent(...)`, and call `agent.set_use_react_tools(True)` on each run (so even old `st.session_state.agent` instances from before the change get flipped to tools mode).
- **Do not remove** `Agent.use_react_tools` from the library: the CLI and unit tests may still construct `Agent(use_react_tools=False)` for faster/cheaper paths — only the **customer** Streamlit surface is fixed to always-on.
- **[`src/README.md`](src/README.md)** Phase 5: replace “Sidebar: Agent tools…” with language that the **Streamlit chat always** uses ReAct + wm_api (operators still run `wm_api` + `OPENAI_API_KEY`).
- **[`src/phase5_tool_usage.md`](src/phase5_tool_usage.md):** Update prerequisites to match (no toggle step for Streamlit).

**Caption / footer (recommended at implement time):** The main caption currently says answers are “not live account data” while also describing RAG; once tools are always on, clarify that **order/shipment/return facts** come from the **mock wm_api** for this demo (still not production Walmart). Optionally shorten or relocate the `_ReAct tools: …` line in the assistant footer so it is less “internal switch” and more neutral, or hide it from the message stored in `st.session_state.messages` if you want zero leakage to customers (today the whole reply including meta is appended to messages).

## Verification checklist (Streamlit)

1. `wm_api` reachable at `WM_API_BASE_URL` (default `http://127.0.0.1:8000`).  
2. `OPENAI_API_KEY` set.  
3. No ReAct toggle in sidebar; ask “where is my order?” then supply a valid seeded `order_id`.  
4. **Tool trace** expander should show `get_order` (and possibly `list_order_shipments`).  
5. If the order ID is missing from the seeded DB, tool JSON shows `ok: false` — fix is **data**, not wiring.

```mermaid
flowchart LR
  subgraph ui [Streamlit app.py]
    fixed[use_react_tools always True]
  end
  subgraph agent [walle/agent.py run_turn]
    branch{use_react_tools?}
    chatOnly[OpenAI chat only]
    react[_run_react_turn]
  end
  subgraph backend [Phase 5]
    tools[wm_tools]
    api[wm_api HTTP]
  end
  fixed --> branch
  branch -->|true in UI| react
  branch -->|false CLI or tests| chatOnly
  react --> tools --> api
```

## Summary

| Item | Conclusion |
|------|------------|
| **Root cause** | ReAct was **off** in Streamlit while wm_api ran; chat-only path cannot call OMS. |
| **Streamlit fix (your spec)** | Remove toggle; **always** `use_react_tools=True` for the customer app; update README + phase5 doc. |
| **Not a bug in** | `react_runner.py` / `wm_tools.py` when tools path is actually used. |
