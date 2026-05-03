# Phase 6 — Planning, memory, and context (findings)

## What shipped

1. **Explicit planner** — One low-temperature chat completion returns JSON (`subgoals`, `info_needed`, `suggested_tools`, `notes`). Malformed output or LLM errors fall back to a safe empty plan (`planner_ok=false` in logs) so the ReAct loop still runs.
2. **Session memory block** — Merged from (a) persisted allowlisted fields for the Streamlit session UUID, (b) latest `ORD_*` extracted from prior **user** turns plus the current message, (c) coarse `topic_coarse` heuristic (emails in the current text force `unknown` to avoid bogus topics), (d) `**CASE-*` / `RET-*` from recent assistant messages** when the model stated a ticket id in prose but did not call tools (so follow-ups like “What is my case ID?” still see `last_case_id` in the memory block).
3. **Persistent store** — JSON file (default `src/walle/memory_store/sessions.json`, gitignored). Each row: `updated_at`, optional `last_order_id`, `last_case_id`, `last_return_id`, `topic_coarse`. After each successful ReAct turn, `last_case_id` / `last_return_id` refresh from tool JSON when present; on load, chat-derived ids fill gaps when the row has no case/return yet.

## Retention, TTL, and reset


| Rule                      | Behavior                                                                                                                                                       |
| ------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **TTL**                   | Rows older than `WALLE_MEMORY_TTL_HOURS` (default **168** hours = 7 days, clamped 1–8760) are **pruned** on the next `load`/`upsert`.                          |
| **Reset (Clear chat)**    | Deletes the persisted row for the current `walle_session_id`, clears chat messages, and assigns a **new** UUID so the next visit does not inherit the old row. |
| **CLI / no `session_id`** | `Agent.run_turn(..., session_id=None)` skips load/save; no anonymous key is minted.                                                                            |


## G2 / allowlist

Only normalized `ORD_[digits]`, `CASE-…`, `RET-…`, and `topic_coarse` ∈ {`order_status`, `return_refund`, `shipping`, `support`, `unknown`} are written to disk. Raw customer sentences are **not** persisted.

## Latency

Each ReAct turn adds **one** planner completion before `AgentExecutor` runs. Expect slightly higher time-to-first-token versus Phase 5 only; keep planner prompts short (as implemented).

## Multi-turn example (before vs after)

**Scenario:** Turn 1: user sends `Where is ORD_0000001?`. Turn 2: user sends `Please cancel it` (no order id in turn 2).


| Aspect                     | Phase 5 alone                                                                                                 | Phase 6                                                                                                                                                                                                          |
| -------------------------- | ------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Order id for grounding** | ReAct `chat_history` still contains turn 1; prompt rules require `get_order` when any Human line has `ORD_*`. | Same, plus **memory block** explicitly lists `Last order id mentioned or active: ORD_0000001` after merge + persist.                                                                                             |
| **Planner**                | Implicit in ReAct only.                                                                                       | **Plan** may list subgoals such as confirm intent → `create_support_case` with `order_id` from memory; steers the model toward HITL for cancel/refund language without re-reading full status as the sole reply. |


**After** a successful `create_support_case`, the next load merges `**last_case_id`** into memory so follow-ups can reference the ticket without the customer retyping it.

## Tests

See `src/walle/tests/test_phase6.py` (TTL prune, delete, merge precedence, invalid case id rejected, planner JSON + fallback, logging record shape).

## Return follow-ups (related to Phase 5 routing)

When the customer asks about **returns** in an earlier user turn and later sends only an `**ORD_…`** id, Phase 6 `chat_tail` still carries return language for the planner, but the decisive fix for OMS-vs-returns answers is in `**run_react_turn**`: return-intent detection over recent user lines, programmatic `**list_returns_for_order**`, and a forced summarizer that includes `**chat_history**` plus return JSON when present (see [phase5_findings.md](phase5_findings.md) §5).

## Post–architecture-review remediation

- **Single runtime:** Legacy “chat-only” `Agent` path was removed; Streamlit, CLI, and tests share the **ReAct + wm_api** stack. Unit tests inject `FakeAgentExecutor` + `StubPlannerCompleter` instead of calling OpenAI.
- **Mandatory RAG:** Policy retrieval is always executed (degraded states `index_missing` / `no_relevant_policy` / `error` still inject context). Evidence script `compare_retrieval.py` uses an injected `_DisabledPolicyRetriever` only for the A/B “off” column.
- **Planner:** Kept as a first-class pass (not removed); the senior review’s “expensive stub” concern is acknowledged—**measure planner–ReAct agreement** before any future removal.
- **Compensatory `get_order`:** Retained but extended to **up to three** `ORD_*` ids on the current turn; LangChain iteration-limit strings are mapped to `**REACT_ITERATION_LIMIT`** for customers.
- **Persistence:** `PersistentMemoryStore` uses a **threading lock** and copies corrupt JSON to `*.corrupt.<pid>.bak` before resetting.
- **I/O:** `WmApiClient` reuses one `httpx.Client`; `LangChainPolicyRetriever` caches the Chroma client; tool observations are **clipped** before entering the scratchpad.

