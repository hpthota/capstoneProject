---
name: Walle Phase 6 test strategy
overview: "Map [walle_phase_6_test_cases.md](walle_phase_6_test_cases.md) and [src/phases.md](src/phases.md) Phase 6 requirements to a three-tier test strategy: extend deterministic unit/integration tests around [src/walle/agent.py](src/walle/agent.py) and memory/planner modules, add scenario harness tests with fakes, and optionally add marked live evals for LLM-only behaviors. Align with existing suites in [src/walle/tests/test_phase6.py](src/walle/tests/test_phase6.py), [src/walle/tests/test_agent.py](src/walle/tests/test_agent.py), and [src/walle/tests/test_phase5.py](src/walle/tests/test_phase5.py)."
todos:
  - id: trace-matrix
    content: Author TC-01..TC-12 → Phase 6/5/4 requirement matrix + note MemorySlice limits (single last_order_id)
    status: completed
  - id: tier-a-planner-memory-rag
    content: "Tier A: extend unittest for planner edge cases, merge_memory multi-turn sequences, RAG threshold/INDEX_MISSING via fake retriever"
    status: completed
  - id: tier-b-fakes
    content: Extend react_test_utils (callable/stepped FakeAgentExecutor) and add Agent multi-turn scenario tests with system_context capture + store assertions
    status: completed
  - id: tier-c-live
    content: "Optional: env-gated live transcript runner + golden RAG queries; document in src/README.md Phase 6 Testing section"
    status: completed
isProject: false
---

# Walle Phase 6 and cross-phase compliance testing plan

## Requirements traceability (what “compliant” means)

**From [src/phases.md](src/phases.md) — Phase 6**

| Task | Implementation anchor | What to verify |
|------|------------------------|----------------|
| Multi-step reasoning / planning | [src/walle/planner.py](src/walle/planner.py) `run_planner` / `parse_plan_json`; injected via [src/walle/agent.py](src/walle/agent.py) `_run_react_turn` into `system_context` | Planner JSON parsed or fallback; `plan_summary` / `planner_ok` in logs and `AgentResult`; plan block non-empty and present in ReAct `system_context` when using a capture double |
| Short/long memory | [src/walle/persistent_memory.py](src/walle/persistent_memory.py) `MemorySlice`, `merge_memory_slice`, `PersistentMemoryStore`, TTL | Allowlisted IDs only, merge order (conversation vs persisted), TTL prune, `upsert` after successful turn |
| Retention / reset | `WALLE_MEMORY_TTL_HOURS`, `clear_session_memory`, new `session_id` | TC-05: no `session_id` ⇒ no persistence; different `session_id` ⇒ empty load; TTL removes stale rows; Streamlit “clear” path calls delete (already tested for delete API) |
| Multi-turn quality | Agent + ReAct + memory block + `chat_history` | Scenario tests: memory block reflects prior turns; tools not called without `ORD_*` on current turn where applicable ([src/walle/react_runner.py](src/walle/react_runner.py) — already covered in [src/walle/tests/test_phase5.py](src/walle/tests/test_phase5.py)) |

**Cross-phase checks (still in scope for “Walle” quality)**

- **Phase 5 — tools / routing:** `tool_names_used`, forced `get_order` when `ORD_*` appears on current user line, `create_support_case` / `create_return` metadata — extend via `FakeAgentExecutor(intermediate_steps=...)` on multi-turn flows ([src/walle/tests/react_test_utils.py](src/walle/tests/react_test_utils.py)).
- **Guardrails / safety:** [src/walle/safety.py](src/walle/safety.py) — already in [src/walle/tests/test_agent.py](src/walle/tests/test_agent.py); add cases only if TC-10 needs explicit “compensation” phrasing mapped to escalation vs refusal (product decision).
- **Error handling:** ReAct `LLM_ERROR` path — covered; add planner failure + successful ReAct if you want explicit assertion that turns still complete when `planner_ok` is false.
- **Phase 4 — RAG:** mandatory retrieval path [src/walle/turn_pipeline.py](src/walle/turn_pipeline.py); injection tests exist — add **retrieval-quality** tests with a fake retriever returning variable `top_score` / empty sources to assert threshold behavior and `retrieval_status` values on `AgentResult`.

## Reality check: [walle_phase_6_test_cases.md](walle_phase_6_test_cases.md) vs current memory model

`MemorySlice` stores **one** `last_order_id`, `last_case_id`, `last_return_id`, and `topic_coarse` — not a list of orders, not arbitrary user constraints (budget, color). Therefore:

- **TC-01, TC-04, TC-07, TC-09, TC-10, TC-11:** Partly enforceable via **injected context** (memory + RAG + plan block) and tool usage; final wording still depends on the LLM unless you add golden assertions on structure (e.g. must contain “order id” when memory empty).
- **TC-03 (constraints), TC-08 (two orders + “second one”), TC-12 (topic switch):** Cannot be fully guaranteed by today’s persistence layer alone. Plan options: (a) document as **LLM/eval** scenarios; (b) future product change (e.g. multi-order list in memory — out of scope unless you explicitly want it).

```mermaid
flowchart LR
  subgraph tierA [Tier_A_Offline_unit]
    mem[persistent_memory]
    planner[planner]
    react_helpers[react_runner_helpers]
  end
  subgraph tierB [Tier_B_Agent_scenarios]
    agent[Agent_with_fakes]
    capture[system_context_capture]
    store[PersistentMemoryStore]
  end
  subgraph tierC [Tier_C_Live_eval]
    openai[OpenAI_plus_wm_api]
    rubric[TC_rubric_or_judge]
  end
  tierA --> tierB
  tierB --> tierC
```

## Tier A — Extend deterministic unit tests (no API keys)

**Planner (Phase 6 + TC-04 signal)**

- Add tests for `parse_plan_json` edge cases: empty string, malformed JSON, wrong schema (missing keys) — expect `raw_ok` false and safe `PlanResult` consumption in `to_plan_block` / `plan_summary_for_log`.
- Optionally stub `StubPlannerCompleter` variant returning **invalid** JSON and assert `Agent.run_turn` still returns a customer reply with `planner_ok=False` on `AgentResult`.

**Memory (map from markdown + [src/phases.md](src/phases.md))**

- **TC-01 / TC-02 (IDs in chat):** `merge_memory_slice` when conversation has `ORD_*` on turn 2 and turn 3 user text has no new `ORD_*` — assert `last_order_id` carries from conversation (already partially covered; add explicit multi-message user sequence).
- **TC-05:** Two `Agent.run_turn` calls with **different** `session_id`, same store path: second session’s `system_context` memory section should show “none yet” for order id; first session’s persisted row unchanged.
- **TC-06:** Clarify in tests: only **allowlisted** corrections (e.g. new `ORD_*` in later user line wins via `last_order_id_from_conversation`) — not free-text “two weeks ago” unless you add new fields later.
- **TC-08 (limited):** Conversation `ORD_111` then `ORD_222` then user “status?” — assert merged memory shows **last** `ORD_222` per current algorithm; document that disambiguating “second one” is ReAct/LLM responsibility.

**RAG “quality” without Chroma**

- New tests: `_FakeRetriever` returns `top_score` below `retrieval_score_threshold` and assert `retrieval_status` / empty sources behavior matches [src/walle/retrieval.py](src/walle/retrieval.py) (read that module once to align expectations).
- Separate test: `INDEX_MISSING` or degraded bundle if applicable from `LangChainPolicyRetriever` when index absent (may already be implicit — confirm and test if missing).

## Tier B — Multi-turn scenario tests (still offline)

Use **`Agent`** with `FakeAgentExecutor`, `StubPlannerCompleter` (or a small **callable completer** class in tests that returns JSON per scenario step), `_FakeRetriever`, temp `PersistentMemoryStore`, and `capture_payload` to assert:

| Doc ID | Scenario | Primary assertions |
|--------|----------|---------------------|
| TC-01 | Three user lines in `conversation` + final turn | `system_context` contains `Last order id` from merged memory; optional fake steps include `get_order` only when final user text includes `ORD_*` or you simulate tool use |
| TC-07 | “refund status” with empty memory | Memory block shows no order id; optionally assert planner stub lists `info_needed` if you upgrade stub per turn |
| TC-09 | Prior turn simulated assistant text suggesting action; user “do that” | Assert **tool** in fake steps (e.g. `create_support_case`) when executor is configured to simulate that policy — documents expected wiring, not open-ended NLU |
| TC-10 | User message triggers **only** `create_support_case` in fake steps | `AgentResult.escalation` True, `support_case_id` set, memory `last_case_id` after upsert |
| TC-11 | Retriever returns policy snippet about return window + memory mentions item/order | `system_context` includes both retrieval header and memory lines |

**Implementation detail:** Enhance [src/walle/tests/react_test_utils.py](src/walle/tests/react_test_utils.py) minimally — e.g. `FakeAgentExecutor` accepting a **callable** `invoke_fn` or step-indexed outputs — so a single test method can simulate changing tool behavior across sequential `run_turn` calls without a real LLM.

## Tier C — Live / integration evaluation (optional, marked)

- Add `pytest` markers **or** documented script (repo currently uses `unittest` — either stay consistent with `unittest` + `SKIP` env, or introduce `pytest` only if the team agrees).
- **Harness:** For each TC-01–TC-12 row in the markdown table, fixed `session_id`, real `wm_api`, run N-turn transcript; capture `AgentResult` fields + final assistant string.
- **Pass criteria:** Automate only **structural** checks (tools called, escalation flag, case id pattern); use human checklist or LLM-as-judge for subjective items (TC-03, TC-12).
- **RAG quality in live mode:** Small curated set of queries against built index; log `retrieval_top_score` and sources; compare to expected source filenames from a golden file.

## Execution and docs

- **CI default:** `PYTHONPATH=src python -m unittest discover -s src/walle/tests -p 'test_*.py' -v` (per [src/README.md](src/README.md)) — keep Tier A + B fast and offline.
- **README:** Per workspace rule, add/update a **Phase 6 — Testing** subsection in [src/README.md](src/README.md) describing the traceability matrix (phases + markdown TCs), the three tiers, and how to run optional live evals.

## Suggested file layout (after implementation)

- Keep expanding [src/walle/tests/test_phase6.py](src/walle/tests/test_phase6.py) **or** split into `test_phase6_scenarios.py` if it grows large — group tests with docstring references `TC-0N` for auditability.
- Avoid duplicating Phase 5 tool parsing tests; import helpers from existing tests or shared `react_test_utils`.

## Open product decision (no blocker for the plan)

- **Escalation definition:** Today `escalation = bool(support_id)` ([src/walle/agent.py](src/walle/agent.py)). TC-10 “compensation” may need a support case even if the fake executor must simulate it — align expected tool with `wm_api` capabilities from [wm_api/README.md](wm_api/README.md).
