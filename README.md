# WALLE

WALLE is a policy-grounded agentic customer support system for retail workflows. It combines deterministic safety checks, mandatory retrieval-augmented generation (RAG), tool-using ReAct execution against `wm_api`, session memory, planning, and adaptive behavior in a Streamlit UI.

## 1) Overview

### Purpose

WALLE automates high-frequency support tasks such as order tracking, return guidance, and safe escalation while preserving policy compliance and customer-safe behavior.

### Key capabilities

- Multi-step reasoning with planner + ReAct execution.
- Mandatory policy grounding through Chroma-backed retrieval.
- Tool orchestration for OMS, logistics, catalog, returns, and support APIs.
- Allowlisted session memory with retention controls.
- Feedback-driven adaptation with safety floors.

### Target use cases

- Customer support automation for tier-1 queries.
- Agent assist for repetitive transactional checks.
- Deployment-focused capstone evaluation with reproducible local stack.

### Non-goals

- Autonomous financial decisions or compensation grants.
- Policy overrides without human approval.
- Broad free-form PII persistence.

## 2) Architecture Overview

```mermaid
flowchart LR
  user[CustomerOrOperator] --> ui[StreamlitUIOrCLI]
  ui --> safety[SafetyPrecheck]
  safety --> retrieval[MandatoryPolicyRAG]
  retrieval --> planning[PlannerAndMemoryContext]
  planning --> react[ReActToolRuntime]
  react --> tools[wm_apiTools]
  react --> response[FinalCustomerResponse]
  response --> feedback[FeedbackSignals]
  feedback --> adapt[AdaptationRulesEngine]
  adapt --> runtimeParams[EffectiveRuntimeParams]
  runtimeParams --> planning
  runtimeParams --> react
  response --> logs[JSONLObservability]
```



### LangSmith tracing

LangSmith is an **optional** observability sink for LangChain (same diagram with a parallel export). It does **not** sit on the critical path for customer replies; when unset, behavior matches pre–Phase 9 runs.

```mermaid
flowchart LR
  user[CustomerOrOperator] --> ui[StreamlitUIOrCLI]
  ui --> safety[SafetyPrecheck]
  safety --> retrieval[MandatoryPolicyRAG]
  retrieval --> planning[PlannerAndMemoryContext]
  planning --> react[ReActToolRuntime]
  react --> tools[wm_apiTools]
  react --> response[FinalCustomerResponse]
  response --> feedback[FeedbackSignals]
  feedback --> adapt[AdaptationRulesEngine]
  adapt --> runtimeParams[EffectiveRuntimeParams]
  runtimeParams --> planning
  runtimeParams --> react
  response --> logs[JSONLObservability]
  retrieval -.->|LangChain callbacks if tracing on| langsmith[LangSmithCloud]
  react -.->|LangChain callbacks if tracing on| langsmith
```



- **Code:** `build_react_trace_config()` tags `walle` / `react_turn` and attaches metadata (`strategy_id`, `session_id`, `retrieval_status`, `topic_coarse`) in `[src/walle/react_runner.py](walle/react_runner.py)`. Root trace name: `walle_run_react_turn`.
- **Evidence / narrative:** `[phases_dev/phase9_findings.md](../phases_dev/phase9_findings.md)`.

### Core components

- `frontend/app.py`: Streamlit chat UI and adaptive controls.
- `**walle/` package:** full **module index and turn pipeline** (doclinks to each file) — `[walle/README.md](walle/README.md)`.
- `walle/agent.py`: turn orchestration across safety, RAG, memory, planner, ReAct, validation, logging.
- `wm_api/`: mock backend APIs and seeded SQLite dataset.

### Execution flow

One turn (see `[walle/README.md](walle/README.md)` for file-level doclinks):

**Input** → **regex safety** (`walle/safety.py`) → **optional LLM safety classifier** (`walle/safety_classifier.py`, default on) → **mandatory policy RAG** (`walle/turn_pipeline.py`, `walle/retrieval.py`) → **session memory merge + planner** (`walle/persistent_memory.py`, `walle/planner.py`, `walle/llm_client.py`; prompts/templates for system text) → **ReAct + wm_api tools** (`walle/react_runner.py`, `walle/react_template.py`, `walle/tools/wm_tools.py`, `walle/wm_api_client.py`) → **normalize** (iteration limit, feedback footer, WM API unavailable templates) → **optional output validation** (`walle/output_validator.py`, default on) → **persist memory** → **JSONL log** (`walle/logging_jsonl.py`).

**Between turns:** feedback and adaptation (`walle/adaptation_rules.py`, `walle/feedback_persistence.py`) adjust retrieval/planner-facing params in the Streamlit UI.

### Deployment topology

- Local containerized stack using `docker-compose.yml`.
- `wm_api` on `:8000` and Streamlit `walle_app` on `:8501`.
- `walle_app` waits for healthy `wm_api`.

## 3) Key Concepts

- **Agent**: the runtime that executes one customer turn.
- **Tools**: controlled API functions to fetch or write operational data.
- **Plan**: concise planner JSON (`subgoals`, `info_needed`, `suggested_tools`, `notes`).
- **Memory**: allowlisted session facts (`ORD_`*, `CASE-`*, `RET-*`, topic hint).
- **Guardrails**: deterministic refusal/escalation and customer-safe error behavior.

## 4) Features

- Deterministic safety precheck before model/tool execution.
- Mandatory RAG grounding with retrieval status propagation.
- ReAct tool chaining with normalized failure envelopes.
- Session memory continuity with TTL and clear/reset behavior.
- Adaptive retrieval/prompt controls driven by constrained feedback signals.
- Structured JSONL observability for readiness and debugging.

## 5) Technology Stack

- **Language**: Python
- **UI**: Streamlit
- **LLM stack**: OpenAI-compatible chat + embeddings
- **Agent runtime**: LangChain ReAct (`create_react_agent` + `AgentExecutor`)
- **Vector store**: Chroma (persisted locally)
- **Backend tools**: FastAPI + SQLite (`wm_api`)
- **Packaging**: Docker + Docker Compose
- **Testing**: `unittest` with offline stubs and deployment-readiness suites

## 6) Repository Structure

```text
capstoneProject/
├── src/
│   ├── frontend/app.py
│   ├── walle/
│   ├── tests/
│   ├── README.md
│   └── Walle.md
├── wm_api/
│   ├── app/
│   ├── tests/
│   └── README.md
├── phases_dev/
├── scripts/
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

## 7) Getting Started

From repository root:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# cp .env.example .env
# set OPENAI_API_KEY in .env
```

Build policy index once:

```bash
PYTHONPATH=src python -m walle index-build
```

If this prints `APIConnectionError: Connection error`, the client could not reach the OpenAI embeddings endpoint (transient network, VPN, firewall, or proxy). `index-build` automatically retries embedding calls up to three times with backoff; if it still fails, check connectivity and confirm `OPENAI_BASE_URL` only if you use a compatible proxy.

Start app locally (non-container):

```bash
# terminal 1
PYTHONPATH=. python -m uvicorn wm_api.app.main:app --port 8000

# terminal 2
PYTHONPATH=src python -m streamlit run src/frontend/app.py
```

## 8) Configuration


| Variable                      | Required           | Purpose                                             |
| ----------------------------- | ------------------ | --------------------------------------------------- |
| `OPENAI_API_KEY`              | Yes for live model | LLM + embeddings authentication                     |
| `OPENAI_MODEL`                | No                 | Chat model override                                 |
| `OPENAI_EMBEDDING_MODEL`      | No                 | Embedding model override                            |
| `OPENAI_BASE_URL`             | No                 | OpenAI-compatible endpoint                          |
| `WM_API_BASE_URL`             | No                 | `wm_api` base URL (`http://127.0.0.1:8000`)         |
| `WALLE_MEMORY_TTL_HOURS`      | No                 | Memory retention hours                              |
| `WALLE_MEMORY_STORE_PATH`     | No                 | Session memory JSON path                            |
| `WALLE_FEEDBACK_SESSION_PATH` | No                 | Session feedback JSON path                          |
| `WALLE_FEEDBACK_GLOBAL_PATH`  | No                 | Global aggregate feedback path                      |
| `LANGCHAIN_TRACING_V2`        | No                 | Set to `true` to send LangChain traces to LangSmith |
| `LANGCHAIN_API_KEY`           | No                 | LangSmith API key (same as LangChain hub key name)  |
| `LANGCHAIN_PROJECT`           | No                 | LangSmith project name for grouped runs             |


Environment resolution order:

1. Process environment.
2. Repo root `.env` (loaded via `walle/local_secrets.py`).
3. Optional `.streamlit/secrets.toml` fallback.

`**WM_API_BASE_URL` (tools):** For Streamlit or CLI on the **host**, use `http://127.0.0.1:8000` (with `wm_api` listening on port 8000). The Docker service hostname `wm_api` is only routable **inside** the Compose network; using it in repo-root `.env` while running the app locally produces `ConnectError` / `error_kind: unreachable`. `[docker-compose.yml](../docker-compose.yml)` sets `WM_API_BASE_URL=http://wm_api:8000` on the `walle_app` container, so `.env` can stay on localhost for local dev.

## 9) Usage Examples

CLI quick checks:

```bash
PYTHONPATH=src python -m walle --help
PYTHONPATH=src python -m walle --prompt "Track ORD_0000001"
PYTHONPATH=src python -m walle --list-strategies
```

Index + comparison scripts:

```bash
PYTHONPATH=src python src/walle/scripts/compare_prompts.py
PYTHONPATH=src python src/walle/scripts/compare_retrieval.py
```

Demo/evaluation runbook (end-to-end + phase-specific): [`walle/scripts/demoREADME.md`](walle/scripts/demoREADME.md)

## 10) API Reference

Operational APIs are exposed by `wm_api` (see `wm_api/README.md`):

- `GET /health`
- `GET /api/oms/orders/{order_id}`
- `GET /api/logistics/orders/{order_id}/shipments`
- `GET /api/catalog/products/{product_id}`
- `GET /api/returns/orders/{order_id}/returns`
- `POST /api/returns/`
- `POST /api/support/cases`

Interactive docs: `http://127.0.0.1:8000/docs`

## 11) Agent Design Patterns

- ReAct (reason + act) for tool execution.
- *Bare `ORD_` fast path:** When the customer’s current line is only a single normalized order id (typical after *Track my order* → paste id), `run_react_turn` skips `AgentExecutor.invoke` and uses the existing programmatic `get_order` plus summarizer. This avoids LangChain’s iteration-limit stop (empty `intermediate_steps`, long system context) that previously surfaced as the generic “shorter question” template. See `is_bare_order_id_message` in `[walle/react_runner.py](walle/react_runner.py)`. Mandatory RAG text is still threaded into that summarizer via `retrieval_context_block` from `[walle/agent.py](walle/agent.py)` so bare-id turns stay policy-aware.
- **Vague-affirmation guardrail:** Short follow-ups like `yes`, `ok`, `sure`, `please`, `no thanks`, and `that's all` are classified before ReAct in `[walle/react_runner.py](walle/react_runner.py)` to avoid iteration-limit loops. Action confirmations after explicit offers (support ticket / return start) take deterministic tool paths (`create_support_case` / `create_return_request`); close/ack turns return deterministic non-empty replies even when direct LLM fast-path is unavailable.
- **Scope boundary:** Prompts outside those two continuity paths (including generic no-order questions) still run through normal ReAct/executor flow.
- **Programmatic sync summarizer:** When post-ReAct sync injects `get_order` / `list_returns_for_order` JSON and a second LLM call summarizes it, the summarizer’s system prompt includes the same retrieval `context_block` as the main turn (plus `POLICY_GROUNDING_RULES` from `[walle/prompts.py](walle/prompts.py)`; feedback-footer instructions stay on the ReAct path only). If every injected sync payload is a failed tool body (no reachable order/returns data) and ReAct already returned a non-empty answer that is not an iteration-limit string, the prior ReAct text is kept instead of replacing it with the summarizer output.
- **wm_api transport failures:** When tool observations include `ok: false` with `error_kind` `unreachable` or `timeout` (from `[wm_api_client.py](walle/wm_api_client.py)` on `httpx.RequestError` / timeouts), and there is no successful OMS `get_order` or ticket id in the same turn, the agent replaces the model reply with the shopper-facing `WM_API_UNAVAILABLE` text in `[templates.py](walle/templates.py)` and sets `error_stage` / `error_kind` for JSONL (`tool_transport`, `unreachable` or `timeout`). The HTTP client uses `httpx.HTTPTransport(retries=2)` for transient connection issues.
- **Empty customer message:** `[walle/safety.py](walle/safety.py)` returns `REFUSAL_EMPTY_INPUT` before retrieval or planner run; copy lives in `[walle/templates.py](walle/templates.py)`.
- **Tool JSON size cap:** `[walle/tools/wm_tools.py](walle/tools/wm_tools.py)` `_clip_tool_text` truncates at 8000 characters with wording that states data was cut for length (not “prompt safety” misread as hidden unsafe content).
- **Planner OpenAI client:** `[walle/llm_client.py](walle/llm_client.py)` `OpenAIChatClient` caches one `OpenAI` SDK client per instance to avoid a new TCP/TLS handshake on every planner completion.
- **Corrective roadmap (post–review):** In-repo waves, deferred backlog, and Cursor plan pointer — `[phases_dev/walle_corrective_roadmap.md](../phases_dev/walle_corrective_roadmap.md)`; narrative also in `[src/Walle.md](Walle.md)` §28 and `[projectDetail.md](../projectDetail.md)`.
- Plan-and-execute using a compact planner pass.
- Reflection-lite via post-tool summarization and safe fallback templates.
- Deterministic pre-check guardrails before expensive operations.

## 12) Memory Management

- Memory is allowlisted and intentionally narrow.
- Per-session persistence keyed by anonymous session id.
- TTL pruning enforced via `WALLE_MEMORY_TTL_HOURS`.
- Clear-chat path resets persisted session memory.

## 13) Tooling and Integrations

- `wm_api` tool layer for OMS, logistics, catalog, returns, support.
- Chroma vector index over policy documents for mandatory grounding.
- Local deployment scripts for startup and health verification.

## 14) Security and Compliance

- No real secrets committed; `.env.example` template only.
- API key loaded from local environment sources.
- PII-minimizing logs (hash/fingerprint strategy; avoid raw transcripts).
- Financial/legal high-risk actions are escalated to humans.

## 15) Guardrails and Safety

- Deterministic refusal path for prompt attacks / unsafe requests.
- Mandatory escalation templates for unsupported actions.
- No fabricated order/refund outcomes.
- Customer-safe error responses even when tools/runtime fail.

### Feedback gating (hybrid, Phase 7)

- Thumbs and allowlisted tags are shown only on conclusion-eligible assistant turns and only on the latest eligible message in the active chat.
- Eligibility sources: `support_case_id` or `return_id_created` from tools, a successful `get_order` step (parseable OMS JSON with `order_id` and `ok` not false), safety pre-check refusal, or a final-line footer `WALLE_FEEDBACK_JSON:{"eligible":true}` parsed and stripped before display.
- Excluded from eligibility: ReAct iteration/time-limit outcomes (including iteration-limit customer templates) and generic `LLM_ERROR` customer text.

## 16) Observability and Monitoring

Default log: `src/walle/logs/interactions.jsonl`

Key fields include:

- `turn_latency_ms`
- `retrieval_status`, `retrieval_sources`, `retrieval_top_score`
- `tool_names_used`, `support_case_id`, `return_id_created`
- `session_id`, `planner_ok`, `plan_summary`
- `feedback_eligible`
- `error_stage`, `error_kind`, `wm_api_status_code`

Phase-specific notes:

- Phase 7 records `feedback_eligible` to support gating audits and adaptation analysis.
- Phase 8 extends reliability telemetry with normalized `error_kind` values and `wm_api_status_code` capture for backend/API failures.
- **Phase 9 (LangSmith):** when `LANGCHAIN_TRACING_V2=true` and `LANGCHAIN_API_KEY` are set, LangChain runnables (mandatory RAG retriever chain, `AgentExecutor`, tool spans, summarizer `ChatOpenAI` on the programmatic sync path) export traces to LangSmith. **Planner** (`OpenAIChatClient`) is not LangChain-traced unless you add separate instrumentation. **Safety precheck** and **JSONL** are unchanged. Full prompts may leave your environment—use synthetic order ids for demos.

## 17) Testing Strategy

### Core suites

```bash
PYTHONPATH=src python -m unittest discover -s src/tests -p 'test_*.py' -v
cd wm_api && PYTHONPATH=. python -m unittest discover -s tests -p 'test_*.py' -v
```

### Regression/readiness gate

```bash
bash scripts/phase8_regression_gate.sh
```

### Phase 9 evaluation harness (offline)

```bash
bash scripts/phase9_eval_harness.sh
```

Runs Phase 6 scenario tests, the **YAML evaluation catalog** suite (`test_eval_catalog_offline`, structured `AgentResult` checks with stub tools/RAG), Phase 3–6 smoke, Phase 8 readiness, and `test_phase9_langsmith_config` (no LangSmith network).

**Catalog assets:** `[walle/data/eval_scenarios.yaml](walle/data/eval_scenarios.yaml)` and `[../phases_dev/walle_eval_scenarios.md](../phases_dev/walle_eval_scenarios.md)`.

**Optional live catalog run** (real OpenAI + `wm_api` + policy index; not part of CI):

```bash
export WALLE_EVAL_CATALOG_LIVE=1
export OPENAI_API_KEY=...
PYTHONPATH=src python src/walle/scripts/run_eval_catalog_live.py
```

Writes one JSON line per catalog row (skips rows with a `react:` stub) to `artifacts/eval_runs/catalog_<UTC>_<pid>.jsonl` for manual review.

### Final deployment evaluator

```bash
bash scripts/final_deployment_evaluator.sh
```

The final evaluator orchestrates stack checks, regression suites, readiness suites, and a structured summary.

Evaluator toggles:

- `WALLE_EVAL_WITH_STACK=1` to enforce live `wm_api` and Streamlit endpoint checks.
- `WALLE_EVAL_FULL=1` to rerun full app and backend discovery before summary output.
- `FINAL_EVAL_REPORT_PATH=...` to choose JSON artifact location.

### Deployment-readiness coverage (Phase 8)

- `scripts/phase8_regression_gate.sh` is the single gate for baseline app tests, `wm_api` tests, Phase 3-6 smoke checks, and Phase 8 reliability scenarios.
- `scripts/final_deployment_evaluator.sh` orchestrates the gate and emits a structured JSON summary through `src/tests/final_deployment_evaluator.py`.
- **Phase 9:** `scripts/phase9_eval_harness.sh` and `[phases_dev/phase9_findings.md](../phases_dev/phase9_findings.md)` document offline evaluation, metrics from JSONL, RCA, and safety notes.

### Evaluation Criteria Evidence Map (remaining criteria)

This map is the grader-facing index for criteria that still require explicit evidence packaging:

1. **Retrieval / tool usage / memory / adaptation proof**
   - Retrieval behavior: `../phases_dev/phase4_retrieval_comparison.md`, `../phases_dev/phase4_findings.md`
   - Tool behavior: `../phases_dev/phase5_tool_usage.md`, `../phases_dev/phase5_findings.md`
   - Memory/planner behavior: `../phases_dev/phase6_findings.md`
   - Adaptation behavior: `../phases_dev/phase7_findings.md`
2. **Evaluation report with root cause + fix**
   - `../phases_dev/phase9_findings.md`
3. **Safety enforcement demonstration**
   - Runtime safety layers and guardrails: this file sections **Execution flow** and **Guardrails and Safety**
   - Offline scenario enforcement: `scripts/phase9_eval_harness.sh`, `src/tests/test_eval_catalog_offline.py`
4. **Framework usage (or justified framework-free design)**
   - LangChain/ReAct runtime and rationale: this file sections **Technology Stack** and **Agent Design Patterns**
   - Package-level runtime internals: `walle/README.md`

### VPN/OpenAI execution note

For this workspace, OpenAI calls do not succeed while VPN is connected.

- **VPN-safe (offline):**
  - `bash scripts/phase9_eval_harness.sh`
  - `bash scripts/phase8_regression_gate.sh`
  - `bash scripts/final_deployment_evaluator.sh` (offline mode)
- **Off-VPN required (OpenAI-backed):**
  - `PYTHONPATH=src python src/walle/scripts/compare_prompts.py`
  - `PYTHONPATH=src python src/walle/scripts/compare_retrieval.py`
  - `WALLE_PHASE6_LIVE_EVAL=1 OPENAI_API_KEY=... PYTHONPATH=src python src/walle/scripts/phase6_live_eval.py`
  - `WALLE_EVAL_CATALOG_LIVE=1 OPENAI_API_KEY=... PYTHONPATH=src python src/walle/scripts/run_eval_catalog_live.py`

## 18) Performance and Scalability

- Current architecture is synchronous (Streamlit + blocking tool/model calls).
- Suitable for low-to-moderate concurrent evaluation workloads.
- Scale-out path: API worker tier + async tool/model execution + queueing.

## 19) Deployment

### Local Docker deployment

```bash
cp .env.example .env
# set OPENAI_API_KEY
PYTHONPATH=src python -m walle index-build
docker compose up --build
```

`zsh: command not found: docker` means the Docker CLI is not installed or not on your `PATH` (for example install Docker Desktop for macOS and open it once so the daemon is running).

Optional scripts:

- `bash scripts/start_local_stack.sh`
- `bash scripts/check_local_stack.sh`

### Deployment readiness additions (Phase 8)

- Packaging artifacts for local deployment readiness: `Dockerfile`, `wm_api/Dockerfile`, `docker-compose.yml`, `.env.example`.
- Local API keys are loaded from repo-root `.env` via `python-dotenv` (copy from `.env.example`; never commit real keys).
- `wm_api` transport/protocol/API failures are normalized into stable `error_kind` values and surfaced to customers with safe fallback responses instead of raw exception text.
- **Host vs Compose `WM_API_BASE_URL`:** `.env.example` defaults to `http://127.0.0.1:8000` for host-run tools; Compose overrides to `http://wm_api:8000` for the `walle_app` service only.

## 20) Cost Management

- Prefer smaller default model where quality allows.
- Keep retrieval chunking/index size tuned for relevance.
- Run offline stubbed tests for most regression checks.
- Reserve live model evaluations for targeted scenarios.

## 21) Limitations

- Not production-hardened for multi-tenant internet exposure.
- Mock backend only (`wm_api`), not live enterprise systems.
- Memory is intentionally minimal and does not store full context.
- Async/high-scale execution and distributed orchestration are deferred.

## 22) Roadmap

- Add CI pipeline for automated evaluator execution.
- Extend evaluation harness with scenario scoring dashboards.
- Expand tool ecosystem and richer human-in-the-loop workflows.

## 23) Contributing

- Use small, traceable changes.
- Preserve guardrails and log-safety constraints.
- Run test gates before sharing changes.

## 24) Documentation

- Product and architecture narrative: `src/Walle.md`
- Primary capstone summary and implementation guide: `src/README.md`
- Demo and evaluation script runbook: `src/walle/scripts/demoREADME.md`
- Archived project summary notes: `projectDetail.md`
- Mock backend API docs: `wm_api/README.md`
- Phase roadmap: `phases_dev/phases.md`

### Documentation ownership policy 

- `src/README.md` owns repo-level system context: architecture summary, setup, config, deployment, testing, and operations guidance.
- `src/walle/README.md` owns package-level runtime internals: turn-stage order, module map, and pipeline semantics.
- Pipeline/module behavior changes should update `src/walle/README.md` first, then sync the high-level summary in `src/README.md`.
- User-facing system summaries and operator/deployment workflows should be reflected in `src/README.md`.
- Any PR that changes `walle/agent.py` stage sequencing or module responsibilities must update both READMEs in the same PR.
- If statements conflict, treat package-internal stage details in `src/walle/README.md` as authoritative; keep `src/README.md` as the high-level operational guide.
- Keep cross-references minimal: `src/README.md` links inward for internals, while `src/walle/README.md` links outward only for surrounding system context.

## 25) Support

- Use `phases_dev` artifacts for phase-level evidence review.

## 26) License

This repository is for capstone and educational evaluation use unless otherwise specified by project owners.  
Project owner and copyright holder: Hari Prasad Thota

## 27) Appendix

### Phase evidence index (development history)

Phase-specific data and findings are available in `phases_dev`:

- Phase 3: `../phases_dev/phase3_findings.md`, `../phases_dev/phase3_prompt_comparison.md`
- Phase 4: `../phases_dev/phase4_findings.md`, `../phases_dev/phase4_retrieval_comparison.md`
- Phase 5: `../phases_dev/phase5_findings.md`, `../phases_dev/phase5_tool_usage.md`
- Phase 6: `../phases_dev/phase6_findings.md`
- Phase 7: `../phases_dev/phase7_findings.md`
- Phase 8: `../phases_dev/phase8_findings.md`
- Phase 9: `../phases_dev/phase9_findings.md`
- Phase checklist/roadmap: `../phases_dev/phases.md`

## 28. UI Customer Experience Refresh

This phase reshapes the Streamlit chat into a customer-facing surface and removes operator/internal controls from the user view. No agent, retrieval, or backend behavior changes.

- Hero card shows a Walmart-inspired stylized logo (spark + wordmark, brand colors), a yellow accent bar, the greeting "Hi, I'm WALLE — your shopping support buddy", and a one-line subtitle inviting the user to ask about orders, returns, shipping, or support.
- Background changed from the default dark canvas to a soft white-to-light-blue gradient using injected CSS so the page no longer feels monotonous.
- `[src/frontend/app.py](frontend/app.py)` — module-level `_LOGO_PATH` / `_LOGO_SVG` loader, `_BRAND_CSS` and `_HERO_HTML` constants, `set_page_config` retained, hero rendered via `st.markdown(..., unsafe_allow_html=True)`, sidebar collapsed to a single Clear chat action.

### Behavior

- Per-message thumbs / tags Phase 7 feedback on conclusion-eligible assistant messages.
- All debug expanders ("Retrieval (debug)", "Planning & memory (Phase 6)", "Tool trace (Phase 5)") under each assistant reply.
- Logging and JSONL observability (`turn_latency_ms`, `error_stage`, `error_kind`, etc.) — unchanged.
- Phase 7 adaptation engine — runs unchanged, only its sidebar surface is hidden from the customer.

#### Quick-action chips (welcome screen only)

Four pill-style buttons shown only when `st.session_state.messages` is empty (modern chat-UX pattern: hidden once the conversation begins, re-shown after Clear chat):


| Chip label         | Sent prompt                                        |
| ------------------ | -------------------------------------------------- |
| `Track my order`   | `Can you help me track my order?`                  |
| `Start a return`   | `I'd like to start a return on my order`           |
| `Delivery issues`  | `I'm having a delivery issue with my recent order` |
| `Talk to an agent` | `I'd like to speak with a human agent`             |


Implementation in `[frontend/app.py](frontend/app.py)`:

- `_CHIP_SPECS` defines `(label, prompt_text)` pairs.
- `_render_quick_chips()` early-returns when messages exist, then lays out one Streamlit column per chip with `use_container_width=True`. Each click sets `st.session_state.walle_pending_prompt` and calls `st.rerun()`.
- Prompt handling pops any chip-injected text, **always** calls `st.chat_input` (so the widget is not skipped by Python `or` short-circuit), then prefers the pending prompt for that run:

```python
_walle_pending = st.session_state.pop("walle_pending_prompt", None)
_walle_chat = st.chat_input("Ask about orders, returns, shipping…")
prompt = _walle_pending or _walle_chat
if prompt:
    ...
```

so chip clicks flow through the **exact same** turn pipeline as a typed message — safety pre-check, mandatory RAG, planner, ReAct, logging, feedback eligibility — with no new agent paths. "Talk to an agent" relies on the agent's existing escalation behavior and is not a hard-coded short-circuit.

#### Files

- New: `[src/frontend/assets/walle_mascot.svg](frontend/assets/walle_mascot.svg)`.
- Modified: `[src/frontend/app.py](frontend/app.py)` — `datetime` import, `_MASCOT_PATH` / `_MASCOT_SVG` loader, expanded `_BRAND_CSS` (gradient panel, three-zone flex layout, mascot styles, `walle-pulse` keyframes, reduced-motion guard, chip-hint styles), `_CHIP_SPECS`, `_time_of_day_greeting`, `_render_hero`, `_render_quick_chips`, refactored single prompt-handling entry point.

