---
name: WALLE review remediation
overview: "Validate the senior review against the current implementation, document counterpoints, then fix by priority (UX, I/O, safety/ops, optional architecture). Add Tier E: consolidate to a single Phase-6-style runtime with mandatory policy RAG (always retrieve; index required), ReAct + planner + memory, remove the legacy Phase-3-only chat path, and align CLI/tests. Update src/README.md per phase sections as required."
todos:
  - id: tier-a-ux
    content: "Tier A: retrieval meta out of main chat bubble; graceful ReAct stop message; user input cap; multi-order get_order behavior (src/frontend/app.py, react_runner.py, agent.py, templates.py, tests)"
    status: completed
  - id: tier-b-io
    content: "Tier B: PersistentMemoryStore lock + corrupt-file backup; shared httpx.Client in WmApiClient; cache Chroma in LangChainPolicyRetriever; reuse tools list in run_react_turn (persistent_memory.py, wm_api_client.py, retrieval.py, react_runner.py)"
    status: completed
  - id: tier-c-ops
    content: "Tier C: expand safety/tests; tighten tool-observation caps; JSONL latency/iterations + rotation; PII strip extensions (safety.py, logging_jsonl.py, agent.py)"
    status: completed
  - id: tier-d-arch
    content: "Tier D (optional): extract TurnPipeline from Agent; document async deferral; src/README.md phase sections for new flags/assumptions"
    status: completed
  - id: review-counterpoints
    content: "Keep walle_arch_review.plan.md or phase findings in sync: note demo vs prod, planner flag rationale, why compensatory path was replaced (not only removed)"
    status: completed
  - id: tier-e-consolidation
    content: "Tier E: Mandatory RAG (remove retrieval toggle/CLI --no-retrieval; always run LangChainPolicyRetriever); remove legacy non-ReAct path; CLI/tests use ReAct with mocks; merge chat-history helpers; README: index-build + wm_api prerequisites + consolidated intro + per-phase sections preserved"
    status: completed
isProject: false
---

# WALLE architecture review — validation, counterpoints, and fix plan

## How the review lines up with the code

The review in [walle_arch_review.plan.md](walle_arch_review.plan.md) is **largely accurate** when checked against the repo.

| Review claim | Code evidence |
|--------------|---------------|
| Compensatory `get_order` + extra LLM + only first `ORD_*` | [src/walle/react_runner.py](src/walle/react_runner.py) `run_react_turn`: lines 225–279 rebuild tools via `build_wm_api_tools`, invoke `get_order` for `order_ids_current[0]` only, then optional `ChatOpenAI.invoke` synthesis. |
| `build_wm_api_tools` again mid-turn | Same block: `tools_list = build_wm_api_tools(wm)` after executor already built tools in `build_agent_executor`. |
| Chroma reconstructed each retrieval | [src/walle/retrieval.py](src/walle/retrieval.py) `LangChainPolicyRetriever.retrieve`: new `OpenAIEmbeddings` + `Chroma(...)` inside `retrieve()` (lines 194–202). |
| No HTTP pooling | [src/walle/wm_api_client.py](src/walle/wm_api_client.py): `with httpx.Client(...) as client` per `get_json` / `post_json` (lines 49–50, 72–73). |
| JSON store TOCTOU + silent corrupt reset | [src/walle/persistent_memory.py](src/walle/persistent_memory.py): `_read_all` / `_write_all` on every `load`/`upsert`/`delete`; `JSONDecodeError` → empty `sessions` (lines 252–258, 305–315). |
| Trivial safety regex | [src/walle/safety.py](src/walle/safety.py): five patterns only. |
| Retrieval debug line in customer bubble | [src/frontend/app.py](src/frontend/app.py): `customer_text + meta` rendered (lines 146–157). |
| `format_chat_history` vs planner helper duplication | [src/walle/react_runner.py](src/walle/react_runner.py): `_format_chat_history` (fixed last 12) vs `format_chat_history_for_planner` (param `max_turns`, default 6) — same shape, different window (lines 104–130). |

**Agent “god object”** is directionally fair: [src/walle/agent.py](src/walle/agent.py) owns strategy, retrieval, planner, ReAct, memory, logging (`AgentResult`, `run_turn`, `_run_react_turn`-style flow in one module ~400+ lines).

```mermaid
flowchart LR
  subgraph turn [Single_turn_today]
    S[Safety_precheck]
    R[RAG_retrieve]
    P[Planner_LLM]
    M[Memory_merge]
    X[ReAct_AgentExecutor]
    C[Compensatory_get_order_optional]
    L[Log_JSONL]
  end
  S --> R --> P --> M --> X --> C --> L
```

---

## Counterpoints (where the review is fair but context matters)

1. **Demo vs production scope** — Many findings (async, pooling, log rotation, alerting, circuit breakers) are **production hardening**, not incorrect capstone design. Treat them as a **backlog tier**, not mandatory for “the code is wrong.”

2. **Streamlit concurrency** — “No async” hurts most when **many browser sessions** share one Streamlit worker doing blocking work. A **single-user** local demo often tolerates sync I/O. Async still helps if you later expose the agent behind FastAPI or scale Streamlit.

3. **Session ID path traversal** — The review’s traversal note is **mostly hypothetical** here: IDs are **dict keys** in JSON, not filesystem paths ([persistent_memory.py](src/walle/persistent_memory.py)). Worth validating if storage ever becomes file-per-session; **not urgent** for current backend.

4. **Strategy sidebar** — [app.py](src/frontend/app.py) exposes “Prompt strategy” in the sidebar. For a **customer demo** this is odd; for an **operator / grader** UI it is useful. Fix by **gating** (e.g. env `WALLE_SHOW_STRATEGY_UI` or Streamlit secrets), not necessarily deleting the feature.

5. **Retrieval footer vs chat history** — The ugly `_Retrieval: ..._` block is shown in the **current assistant markdown** (line 157), but `st.session_state.messages` stores **`customer_text` only** (line 175), so **follow-up model turns do not repeat** that footer. The flaw is **UX on the visible message**, not unbounded pollution of conversation state.

6. **Safety regex “theatrical”** — True against a **determined** adversary; still useful as a **cheap first line** for obvious jailbreak phrases and for **documentation of refusal behavior**. A counter-strategy is **expand coverage + length limits + optional second-stage classifier**, not only “ML or delete.”

7. **Removing the compensatory `get_order` path** — The ReAct template already stresses `get_order` ([react_runner.py](src/walle/react_runner.py) lines 24–26). The compensatory block exists because **models still skip tools**. Removing it without replacement may **regress** grounded order answers. Prefer **pre-ReAct `get_order` prefetch** into context, or **inject observation only** without a third LLM, before deleting the workaround.

8. **Planner “expensive stub”** — If Phase 6 is a **deliverable**, blind removal conflicts with the rubric. Prefer **`WALLE_ENABLE_PLANNER`** default-on for demo, plus **logging fields** (already partly there) and a **small offline ablation** script later—not immediate deletion.

---

## Recommended fix plan (prioritized)

### Tier A — High user impact, small code surface

- **A1. Customer-facing strings** — Move retrieval metadata from the main answer into an expander (or dev-only flag) in [src/frontend/app.py](src/frontend/app.py); keep `AgentResult` fields for expanders/logging unchanged.
- **A2. ReAct iteration / time limit copy** — After `run_react_turn`, detect LangChain’s forced-stop message (substring match on known phrases) and replace with a **single friendly template** (reuse or extend [src/walle/templates.py](src/walle/templates.py)); add a unit test in [src/walle/tests/](src/walle/tests/).
- **A3. Multi-order compensatory path** — If `len(order_ids_current) > 1`, either call `get_order` for **each** id (bounded, e.g. max 3) and concatenate observations, or set explicit system text: “multiple orders detected—ask which to prioritize.” Avoid silently using only `[0]`.
- **A4. Input limits** — Cap `user_text` length (chars or rough tokens) in `Agent.run_turn` / safety path with a clear refusal template; aligns with review DoS/cost concern.

### Tier B — Correctness, concurrency, and tool hygiene

- **B1. `PersistentMemoryStore` concurrency** — Add a **`threading.Lock`** around read-modify-write; optionally **in-memory cache** + debounced flush for fewer disk writes. Document “single-node” assumption in [src/README.md](src/README.md).
- **B2. JSON corruption handling** — On `JSONDecodeError`, **backup** corrupt file to `sessions.json.bak.<timestamp>` before resetting, and log/print a visible warning (Streamlit `st.warning` if wired through UI callback is optional).
- **B3. `WmApiClient` connection reuse** — Hold one `httpx.Client` per `WmApiClient` instance (context manager on client lifetime) or pass a shared client into `build_wm_api_tools`; ensure `Agent` / executor reuse the same client for a session where possible.
- **B4. Chroma cache** — Lazily construct `OpenAIEmbeddings` + `Chroma` on first `retrieve()` in `LangChainPolicyRetriever`, store on `self._store` / `self._embeddings`, invalidate if `chroma_dir` changes.
- **B5. Avoid redundant `build_wm_api_tools`** — In `run_react_turn`, reuse tools from the existing `AgentExecutor` (`ex.tools`) or pass prebuilt `get_order` callable from the same tool list built once per turn.

### Tier C — Safety, policy, and observability

- **C1. Safety** — Broaden regex set and/or add lightweight heuristics; add **tests** for quoted bypass phrases from the review doc. Optionally document “not a full jailbreak suite” in README. Second-stage classifier (Llama Guard, etc.) is a **larger** project—flag as future work unless required.
- **C2. PII in logging** — Extend [src/walle/logging_jsonl.py](src/walle/logging_jsonl.py) `_strip_pii` for cards/SSN if feasible with false-positive review; keep **raw user text out of logs** (already fingerprint-oriented).
- **C3. Tool observation injection** — Add **sanitization / length cap** for tool JSON strings before they enter ReAct scratchpad; document residual indirect-injection risk (defense in depth: model instruction + output filtering).
- **C4. Observability** — Extend JSONL with **turn latency**, **iteration count** (from `intermediate_steps` length or executor metadata if available), optional **token usage** if the stack exposes it; add **log rotation** (size-based) in append path.

### Tier D — Architecture (larger refactors)

- **D1. Decompose `Agent`** — Extract pipelines: `TurnContext` builder (safety + **mandatory** RAG + memory + plan string), `ReactTurnRunner`, `LoggingSink`; keep `Agent` as thin façade for Streamlit/CLI.
- **D2. Async** — Only worth a dedicated milestone if you move off sync Streamlit or add a parallel API server; otherwise defer.

### Tier E — Phase consolidation and dead-code removal (user choice: **remove legacy path entirely**)

**Goal:** One product path through **safety → mandatory policy RAG → planner + memory → ReAct + wm_api tools → persist memory → log**, matching Phase 6 behavior in Streamlit and CLI. **RAG is not optional:** every turn runs retrieval (with existing degraded states `index_missing`, `no_relevant_policy`, `error` still injected into the system context—no `RETRIEVAL_DISABLED` user switch). Remove the alternate “Phase 3 only” `OpenAIChatClient.complete` branch that today runs when `use_react_tools=False` ([agent.py](src/walle/agent.py) `run_turn` lines 139–197).

**Mandatory RAG (product policy)**

| Area | Today | After change |
|------|--------|--------------|
| [src/frontend/app.py](src/frontend/app.py) | Sidebar toggle **Policy retrieval (RAG)** + `set_retrieval` / `enable_logging`-style params | Remove toggle; `Agent` always constructed with retrieval on; keep sliders for **top-k** and **threshold** only (still shape behavior when index exists). |
| [src/walle/agent.py](src/walle/agent.py) | `_use_retrieval`, `set_retrieval`, `_run_retrieval` may call `disabled_retrieval_bundle()` | Always call `LangChainPolicyRetriever.retrieve` (or injected `PolicyRetriever` in tests); remove `set_retrieval` / `use_retrieval` from public API or fix `True` and delete dead branches. |
| [src/walle/cli.py](src/walle/cli.py) | `--no-retrieval` flag | Remove flag (or keep **hidden** only for narrow test harnesses—prefer remove + mock retriever in tests). |
| [src/walle/retrieval.py](src/walle/retrieval.py) | `disabled_retrieval_bundle()` used when retrieval “off” | Keep function for tests / A-B scripts if still useful; **runtime** must not select it for Streamlit/CLI. |
| Prerequisites | README lists index as optional when toggle off | Document **`python -m walle index-build` + `OPENAI_API_KEY` as mandatory** for normal operation (same tier as wm_api for tools). |

**Inventory / actions (rest of Tier E)**

| Area | Today | After consolidation |
|------|--------|------------------------|
| [src/walle/cli.py](src/walle/cli.py) | Builds `Agent` without `use_react_tools` → **defaults to legacy chat** | Pass `use_react_tools=True`; document that **wm_api must be running** (or accept tool errors). Optional: `--wm-api-url` already covered by `WM_API_BASE_URL`. |
| [src/walle/agent.py](src/walle/agent.py) | `use_react_tools` flag, `set_use_react_tools`, dual `run_turn` paths | Remove `if not self._use_react_tools` branch and related API surface (`use_react_tools` on `AgentResult` can stay **always true** for logs, or be removed after log/schema migration). |
| [src/frontend/app.py](src/frontend/app.py) | `USE_REACT_TOOLS = True`, `set_use_react_tools` on every rerun | Remove constant + setter calls; constructor uses ReAct only. |
| [src/walle/tests/test_agent.py](src/walle/tests/test_agent.py) | `Agent(..., llm=_FakeLLM())` relies on legacy path | Refactor: inject **`react_executor`** (or patch `build_agent_executor` / `run_react_turn`) to return deterministic `output` and `intermediate_steps` **without** calling OpenAI or wm_api; or use `httpx.MockTransport` + stubbed LangChain where feasible. |
| [src/walle/tests/test_phase6.py](src/walle/tests/test_phase6.py) | One test uses `use_react_tools=False` | Same pattern: mock ReAct path or split test so planner/memory logging is asserted with a fake executor. |
| [src/walle/react_runner.py](src/walle/react_runner.py) | `_format_chat_history` vs `format_chat_history_for_planner` | Single helper `format_chat_history(conversation, *, max_messages: int)` (or `max_turns` counting lines); ReAct uses one default, planner another — removes duplication called out in the senior review. |

**Do not delete without explicit confirmation (rubric / evidence)**

- `src/walle/scripts/compare_prompts.py`, `compare_retrieval.py`, `phase*_findings.md`, `phase5_tool_usage.md` — keep unless course says otherwise; they are not “runtime debt,” they are **artifacts**.
- [BasicPyAgent/](BasicPyAgent/) — separate tree; out of scope unless you intend one repo-wide cleanup.

**README (workspace rule)**

- Keep **separate Phase 3–6 sections** in [src/README.md](src/README.md) per [.cursor/rules/capstone.mdc](.cursor/rules/capstone.mdc), but add a short **“Consolidated runtime (current)”** blurb at the top or after Setup: single stack, CLI matches Streamlit, **policy RAG always on** (build Chroma index before demo), wm_api required for tool turns.
- Remove or rewrite bullets that say “`Agent` still supports `use_react_tools=False` for CLI/tests.”

**Counterpoints**

- **Test cost goes up** slightly: every `Agent` test that only needed `_FakeLLM` must now mock the ReAct boundary. Mitigate with one **`FakeAgentExecutor`** factory in `tests/` to keep tests fast and offline.
- **Mandatory RAG** implies tests should inject a **`PolicyRetriever` stub** (or tiny on-disk Chroma fixture) instead of relying on “retrieval off”—acceptable tradeoff for one consistent prod-like path.

---

### Documentation (workspace rule)

- After implementing meaningful behavior or env changes, update [src/README.md](src/README.md) under the relevant **Phase** sections (per [.cursor/rules/capstone.mdc](.cursor/rules/capstone.mdc)): new env vars (e.g. planner toggle, UI debug flag), concurrency assumptions, startup health-check if added.

### Tests called out by the review (add alongside fixes)

- Safety bypass strings; ReAct stop → friendly message; multi-order turn; concurrent memory writes (threaded stress); refund vs return tool routing if you add guardrails.

---

## Suggested sequencing

1. **Sprint 0 (consolidation):** Tier **E** first or in parallel with E’s test refactors — avoids maintaining two behavioral paths while you patch Tier A–C.
2. **Sprint 1:** A1, A2, A4, B4, B5 (visible quality + cheap perf).
3. **Sprint 2:** A3, B1, B2, B3 (correctness + I/O).
4. **Sprint 3:** C1–C4 (safety + ops).
5. **Backlog:** D1/D2 unless course requires productionization.

This balances the senior review’s severity with **capstone scope**, keeps **counterpoints explicit** for stakeholders, and avoids risky deletes (compensatory path, planner) until **replacement behavior** is in place. **Tier E** intentionally front-loads the “one runtime” decision you confirmed (legacy chat removed).
