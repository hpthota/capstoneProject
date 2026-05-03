---
name: Return vs order reply root cause
overview: The agent prioritized OMS **get_order** (and, when missing from ReAct steps, a **code-injected** get_order + follow-up summarizer) because routing and the forced path are built around order facts, not return records—so return data in **cx_mock.db** was never fetched for that turn.
todos:
  - id: analyze-forced-path
    content: Confirm run_react_turn forced summarizer uses current user_text only; document in phase5/6 findings if desired
    status: completed
  - id: prompt-return-routing
    content: Extend ReAct template + agent tool_grounding for return+ORD_* → list_returns_for_order
    status: completed
  - id: optional-sync-narrow
    content: Optionally gate or enrich programmatic get_order injection using chat_history / topic_coarse
    status: completed
  - id: regression-test
    content: "Add offline test: return intent + ORD id turn expects return tool or merged context"
    status: completed
isProject: false
---

# Why return details were skipped (ORD_0000011)

## What the DB and API support

Returns are exposed correctly by **wm_api**: list by order via `GET /api/returns/orders/{order_id}/returns` and single row via `GET /api/returns/{return_id}` ([wm_api/app/routers/returns.py](wm_api/app/routers/returns.py)). Walle binds these as **`list_returns_for_order`** and **`get_return`** in [src/walle/tools/wm_tools.py](src/walle/tools/wm_tools.py). So the data model is fine; the **agent pipeline** did not steer the model to those tools for this transcript.

## Root cause (behavioral + code)

### 1. Hard “order first” instructions

The ReAct template **requires** `get_order` whenever `ORD_*` appears in the question or prior **Human** lines before stating order status/items ([src/walle/react_runner.py](src/walle/react_runner.py) lines 24–26). System **tool_grounding** in [src/walle/agent.py](src/walle/agent.py) (lines 163–165) repeats: if `ORD_*` is present, call **`get_order`** before order status/existence—still **no** parallel rule for “return status → **list_returns_for_order**”.

So the LLM is trained by prompts to satisfy **OMS** first; return tools are optional hints.

### 2. Programmatic `get_order` sync + forced reply (main smoking gun)

After each ReAct pass, [src/walle/react_runner.py](src/walle/react_runner.py) `run_react_turn` (lines 220–292):

- If the **current** user message contains `ORD_*` and **`get_order` never ran**, the code **injects** a synthetic `get_order` step by invoking the tool, then may **replace** the customer-visible `output` using a small follow-up LLM whose messages are built from:

  - **`user_text` = current turn only** (e.g. literally `ORD_0000011`), and  
  - **`get_order` JSON only** (system text: “Use ONLY facts present in the get_order JSON below”).

So for your flow:

1. Turn 1: “Tell me about my return” → no `ORD_*` → no injection; bot asks for order id.  
2. Turn 2: user sends **`ORD_0000011` only** → `order_ids_current` is set; if ReAct did not call `get_order`, the sync runs.  
3. The **forced summarizer does not see** “Tell me about my return” in its `HumanMessage`—only the bare order id—so it quite naturally produces **order delivery / line items** from OMS JSON, not return rows.

Even if ReAct had called `list_returns_for_order` first, **any** path that ends without `get_order` in steps still triggers injection and this **get_order-only** summarization, which can **drown** return-focused behavior unless `get_order` is already present and the final answer still comes from the main ReAct path (behavior depends on model, but the bias remains).

```mermaid
sequenceDiagram
  participant User
  participant ReAct
  participant Sync as run_react_turn_sync
  participant Sum as forced_summarizer_llm
  User->>ReAct: ORD_0000011 only
  ReAct-->>Sync: steps without get_order
  Sync->>Sync: inject get_order observation
  Sync->>Sum: user_text current only plus get_order JSON
  Sum-->>User: order delivered items price
```

## Why this is not a schema gap

**cx_mock.db** can have `order_id` ↔ return mapping and status; the agent never **called** the returns endpoints for that turn because routing and the **forced OMS path** did not require or include return JSON in the final synthesis.

## Remediation directions (when you implement)

Pick one or combine (ordered by invasiveness):

1. **Prompt / grounding** — In `_REACT_TEMPLATE` and `tool_grounding` in [src/walle/agent.py](src/walle/agent.py): when the customer’s topic is **returns** (prior Human + current turn) and they supply `ORD_*`, require **`list_returns_for_order`** before or alongside answering return status; clarify that **`get_order`** alone is insufficient for “my return”.

2. **Fix forced summarization context** — In [src/walle/react_runner.py](src/walle/react_runner.py), if the sync path runs, pass **recent user intent** (e.g. last N user lines or full `user_text` + `chat_history` excerpt) into the summarizer system/human messages, and instruct it to prefer **return** tools’ JSON when the question is return-specific (may still need return tool observations in context).

3. **Conditional sync** — Narrow `order_ids_current` injection: e.g. skip or defer forced `get_order` when the dialogue (or `topic_coarse` from Phase 6 memory) is **`return_refund`** and return tools have not been consulted yet; optionally inject **`list_returns_for_order`** when `ORD_*` appears and return keywords appear in **chat tail** (careful with false positives).

4. **Tests** — Add a regression scenario: conversation “Tell me about my return” → user “ORD_xxx” → assert `list_returns_for_order` in intermediate steps or assert final answer cites return JSON (depending on chosen fix).

No changes are made in this plan-only response; the above references the current code paths that explain your transcript.
