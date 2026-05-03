# Phase 5 — tool usage findings (vs Phase 4)

## ReAct stack and tools

| Parameter | Value |
|-----------|-------|
| Agent pattern | LangChain `create_react_agent` + `AgentExecutor` ([`walle/react_runner.py`](walle/react_runner.py)) |
| LLM | `ChatOpenAI` — model from `OPENAI_MODEL` (default `gpt-4o-mini`), temperature `0.0` |
| `max_iterations` | 15 |
| `max_execution_time` | 90 seconds |
| `handle_parsing_errors` | User-facing string (no raw parse dump) |
| `early_stopping_method` | `"force"` — `RunnableAgent` (from `create_react_agent`) does not implement `"generate"`; using `"generate"` raises `ValueError` at iteration/time limit |
| HTTP client | [`walle/wm_api_client.py`](walle/wm_api_client.py) (httpx) |
| Base URL | `WM_API_BASE_URL` (default `http://127.0.0.1:8000`) |
| Tool definitions | [`walle/tools/wm_tools.py`](walle/tools/wm_tools.py) — `get_order`, `list_orders_for_customer`, `list_order_shipments`, `get_shipment_detail`, `get_product`, `list_products`, `list_returns_for_order`, `get_return`, `create_return_request`, `get_support_case`, `create_support_case` |

**Intentionally not a tool:** order cancel (`POST /api/oms/orders/{id}/cancel`) — cancellations and money/refund paths go through **`create_support_case`** (HITL), per module docstring in `wm_tools.py`.

## Relationship to Phase 4 (additive, not a replacement)

Phase 4 injects **static policy** snippets (Chroma + embeddings) into the system message. Phase 5 **keeps that path**: in [`walle/agent.py`](walle/agent.py), `_run_react_turn` sets `system_context` to the strategy prompt **plus** `retrieval_bundle.context_block` **plus** explicit **tool grounding** text. So RAG thresholds, `NO_RELEVANT_POLICY`, and retrieval failure modes from [phase4_findings.md](phase4_findings.md) still apply when policy retrieval is enabled.

## Advantages of Phase 5 over Phase 4 alone (with evidence)

1. **Live transactional facts (orders, shipments, returns, catalog)**  
   Phase 4 RAG reads **fixed** policy files; it cannot call OMS or logistics. In the generated Phase 4 A/B table, a “delivered but not received” style query with retrieval **on** still yields `no_relevant_policy` / no live tracking — see row 4 in [phase4_retrieval_comparison.md](phase4_retrieval_comparison.md). With Phase 5, the rubric expects **`get_order`** and, for tracking, **`list_order_shipments`** so answers follow **tool JSON**, not invented carrier data — [phase5_tool_usage.md](phase5_tool_usage.md) (sections B and C).

2. **Auditable side effects and references**  
   **`create_support_case`** returns a **`case_id`**; **`create_return_request`** returns a **`return_id`**. `AgentResult` surfaces `support_case_id`, `return_id_created`, `tool_names_used`, and `intermediate_steps_summary` ([`walle/agent.py`](walle/agent.py), [`walle/react_runner.py`](walle/react_runner.py) `extract_tool_metadata`). That is evidence customers (and graders) can verify — something pure RAG cannot produce.

3. **Explicit product routing (refund vs return vs read)**  
   Refund / money complaints → **`create_support_case`** (HITL); return initiation → **`create_return_request`**; routine status → reads. Wrong pattern (e.g. refund request handled only by **`create_return_request`**) is documented as **incorrect** in [phase5_tool_usage.md](phase5_tool_usage.md). Tool docstrings in `wm_tools.py` reinforce the same boundaries.

4. **Guardrails beyond prompt text**  
   ReAct template requires **`get_order`** before stating **specific** order facts when `ORD_` + digits appear ([`react_runner.py`](walle/react_runner.py) `_REACT_TEMPLATE`). After one executor pass, if the **current** user message contains `ORD_…` but **`get_order`** never ran, `run_react_turn` invokes **`get_order` in code**, appends the observation, and rebuilds the reply — avoiding a second full ReAct invoke and scanning only the **current** turn so follow-ups like “cancel it” are not drowned by repeated status reads (see comment in `run_react_turn`).

5. **Return vs order routing (post-2026 remediation)**  
   A transcript like “Tell me about my return” then a bare `ORD_…` line used to bias the **forced summarizer** toward **OMS `get_order` JSON only**, because that path passed **current-turn text** without `chat_history`, so return intent disappeared. The stack now: (a) `_REACT_TEMPLATE` + `tool_grounding` require **`list_returns_for_order`** when the dialogue is return/RMA–oriented and an order id is known; (b) programmatic **`list_returns_for_order`** runs when return intent is detected from recent **user** lines and the tool was not used; (c) the forced summarizer receives **recent conversation + current message + a combined tool bundle** (returns and/or order), and uses a return-first system prompt when return JSON is present.

## Failure modes to watch

1. **wm_api unreachable** — tools return `{"ok": false, "error": ...}`; UI should stay safe (no stack traces). See failure rubric in [phase5_tool_usage.md](phase5_tool_usage.md) and timeout handling tests in [`walle/tests/test_phase5.py`](walle/tests/test_phase5.py).
2. **Wrong tool choice** — model may pick return creation for a refund-only intent; document real runs under “Incorrect or failed tool usage” in [phase5_tool_usage.md](phase5_tool_usage.md).
3. **RAG still noisy or empty** — embedding errors, threshold too high/low, or `NO_RELEVANT_POLICY` behave as in Phase 4; tools do not fix bad policy chunks, they add a second grounding channel.
4. **ReAct limits** — hit `max_iterations` or `max_execution_time`; with `"force"` the customer may see LangChain’s generic iteration-limit message if the loop never reaches `AgentFinish` (rare when tools and parsing behave).
5. **Seeded data mismatch** — `order_id` must exist in local `wm_api` seed DB; see [phase5_tool_usage.md](phase5_tool_usage.md) and [`wm_api/tests/test_http_api.py`](../wm_api/tests/test_http_api.py) for example IDs.
6. **Return intent wording** — `return_intent_in_recent_user_messages` in [`react_runner.py`](walle/react_runner.py) keys off phrases like “my return”, “return status”, “RMA”, “exchange”, “eligible”; very generic messages may still need the customer to say “return” explicitly.

## Evidence index

| Artifact | What it proves |
|----------|----------------|
| [phase4_retrieval_comparison.md](phase4_retrieval_comparison.md) | Boundary of Phase 4: policy-grounded vs generic answers; row 4 illustrates lack of **live** order/shipment data even with RAG on. |
| [phase5_tool_usage.md](phase5_tool_usage.md) | Expected vs incorrect tool traces; prerequisites (`wm_api`, env vars). |
| [`walle/tests/test_phase5.py`](walle/tests/test_phase5.py) | httpx error JSON, `extract_tool_metadata`, ORD\_ extraction, `intermediate_steps_used_tool`, stale-id / current-turn behavior. |

Run all unit tests:

```bash
PYTHONPATH=src python -m unittest discover -s src/walle/tests -p 'test_*.py' -v
```

A future **generated** table (Phase 5 tools on vs `use_react_tools=False` on identical prompts) could mirror [`walle/scripts/compare_retrieval.py`](walle/scripts/compare_retrieval.py); the items above are sufficient evidence for the Phase 4 vs Phase 5 distinction without that script.
