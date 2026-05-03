# WALLE – Agentic AI Customer Support System

## 1. Overview

Introducing WALLE - Walmart's Agentic AI for Customer Support Automation. WALLE is a scalable, policy-driven **Agentic AI system** designed to automate high-volume customer support workflows in a retail environment. It functions as a **decision engine**, not just a reactive chatbot, combining reasoning, tool usage, retrieval, and strict safety enforcement.

**Motto:** Customer First Always

---

## 2. Problem Statement

Walmart’s customer support operations face inefficiencies due to a large volume of repetitive, low-complexity queries such as:

- Order status checks  
- Shipping delays  
- Product information requests  
- Return and refund queries

These are predominantly handled by human agents, leading to:

- High operational costs (~$5 per interaction)  
- Increased wait times  
- Poor utilization of human expertise

At scale (~10M contacts/month), this results in:

- **$30–35M/month in support costs**
- Majority driven by automatable Tier-1 queries

---

## 3. Objectives

WALLE is designed to:

- Autonomously resolve routine queries where safe  
- Reduce human intervention and operational cost  
- Improve response speed and consistency  
- Enable agents to focus on complex/high-emotion cases  
- Ensure **policy-compliant, safe, and explainable decisions**

---

## 4. Business Impact

### Financial

- 30–40% automation → **$9–14M/month savings**

### Operational

- Reduced agent workload  
- Lower Average Handle Time (AHT)  
- Improved scalability during peak events  
- More consistent customer experience

---

## 5. User Personas

### Primary: Retail Customer

- Uses Walmart e-commerce  
- Expects fast, accurate, 24/7 support  
- Low tolerance for errors or delays

### Secondary: Support Agent

- Handles escalations and complex issues  
- Currently overloaded with repetitive queries

---

## 6. Scope of MVP

### In Scope

- Order tracking  
- Shipping delays and ETA  
- Product/SKU information  
- Return eligibility  
- Refund status

### Out of Scope

- Voice support  
- Legal or financial decision-making  
- Compensation / goodwill decisions  
- Complex disputes

---

## 7. System Architecture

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



WALLE runs a deterministic turn pipeline that combines safety, retrieval grounding, planning, tool execution, and post-processing before returning a customer-safe reply. Adaptive feedback then tunes runtime parameters for later turns while preserving safety floors.

### Optional LangSmith tracing (not in critical path)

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
  retrieval -.->|"LangChainCallbacksWhenEnabled"| langsmith[LangSmithCloud]
  react -.->|"LangChainCallbacksWhenEnabled"| langsmith
```

LangSmith export is optional and only active when tracing environment variables are configured. Customer reply generation does not depend on LangSmith availability.

### Core components

- `frontend/app.py`: Streamlit chat interface, prompt intake, and adaptive controls.
- `walle/agent.py`: authoritative turn orchestrator (`run_turn`) that wires safety, retrieval, planning, ReAct, validation, persistence, and logging.
- `walle/` package modules: safety checks, retrieval, memory, planner client, prompts/templates, ReAct runtime, tool wrappers, validators, and observability helpers.
- `wm_api/`: mock backend service for OMS, logistics, catalog, returns, and support case operations used by tools.

### Execution flow (single turn)

1. Input enters through Streamlit or CLI boundary.
2. Regex safety precheck runs first; optional LLM classifier adds a second safety layer.
3. Mandatory policy RAG executes and contributes retrieval status and grounding snippets.
4. Session memory is merged and planner output is generated for structured intent/action hints.
5. ReAct runtime executes tools through `wm_api` wrappers and builds the customer-facing answer.
6. Post-processing normalizes iteration/time-limit replies, footer handling, and transport-safe fallbacks.
7. Optional output validation runs before final response emission.
8. Session memory is persisted and a structured JSONL record is written.

### Between turns (adaptation loop)

- Feedback signals are stored in constrained session/global stores (non-PII).
- Adaptation rules compute effective retrieval and prompt strategy parameters for the next turn.
- Updated parameters are fed back into planner and ReAct stages while guardrails remain fixed.

### Deployment topology (architecture context)

- Local stack commonly runs as `walle_app` (Streamlit) plus `wm_api` (FastAPI backend).
- `walle_app` depends on healthy `wm_api` before serving full tool-backed interactions.
- Host-run and Compose-run environments use different base URL resolution, but architecture remains the same: UI/agent runtime calling backend tools over HTTP.

### Observability (implementation)

- **JSONL (Phase 8):** structured per-turn logs for evaluator and debugging workflows.
- **LangSmith (Phase 9, optional):** LangChain callback tracing for mandatory RAG, ReAct executor/tool spans, and the programmatic sync summarizer path when enabled.
- **Eval scenario catalog (Phase 9):** structured scenario expectations in `[walle/data/eval_scenarios.yaml](walle/data/eval_scenarios.yaml)` with offline verification in `[tests/test_eval_catalog_offline.py](tests/test_eval_catalog_offline.py)` and optional live run support in `[walle/scripts/run_eval_catalog_live.py](walle/scripts/run_eval_catalog_live.py)`.
- **ReAct reliability fast path:** a bare `ORD_*` input can bypass full ReAct invocation in `walle/react_runner.py` and use programmatic order lookup plus summarization to reduce iteration-limit failures on short follow-ups.
- **Vague-affirmation reliability fix:** bare follow-ups (`yes`, `ok`, `sure`, `please`, `no thanks`, `that's all`) are classified pre-ReAct. Explicit action confirmations route deterministically to `create_support_case` / `create_return_request`; neutral close/ack turns bypass tool loops and return safe non-empty text.
- **Transport-failure normalization:** `walle/wm_api_client.py` emits stable failure kinds (`unreachable`, `timeout`), and `walle/agent.py` can map unresolved transport-only turns to `WM_API_UNAVAILABLE` for customer-safe messaging.
- **Module deep-dive (optional):** detailed per-file stage mapping remains documented in `[walle/README.md](walle/README.md)`.

---

## 8. Interaction & Decision Flow

```mermaid
flowchart TD
A[Query] --> B[Intent Detection]
B --> C[Retrieve Data]
C --> D[Apply Policy Rules]
D --> E{Confidence Check}

E -->|High| F[Tool Execution + Response]
E -->|Low| G[Clarify or Escalate]

F --> H[Safety Check]
H -->|Pass| I[Respond]
H -->|Fail| J[Escalate]
```



---

## 9. Core Principles

- **Customer First** → Minimize friction  
- **Ownership** → Ensure continuity  
- **Transparency** → Build trust  
- **Speed + Accuracy** → Reduce repeat contacts

---

## 10. Safety & Guardrails

### Hard Rules

- No hallucination  
- No guessing  
- No policy violations  
- Always escalate uncertainty

**Fallback Response:**

> “I don’t have enough information. Let me escalate this.”

### Mandatory Escalations

- Financial disputes  
- Legal complaints  
- High-value orders  
- Emotional distress  
- Repeated failures

### PII Protection

Never store:

- Phone numbers  
- Emails  
- Addresses  
- Payment details

---

## 11. Capabilities & Restrictions

### Allowed

- Order tracking  
- Returns/refunds guidance  
- Product information  
- Policy explanation  
- Basic troubleshooting

### Restricted

- Policy overrides  
- Manual refunds without validation  
- Legal advice  
- Fraud decisions

---

## 12. Tool Usage

### Approved Tools

- Order lookup API  
- Return eligibility checker  
- Refund status system

### Rules

- Use only when required  
- Validate outputs  
- Never guess on failure

---

## 13. Knowledge & Retrieval

### Sources of Truth

- Internal policies  
- FAQs  
- Product catalog  
- Order systems

### Rules

- Responses must be grounded in retrieved data  
- If unavailable:
  > “I couldn’t find the exact policy—connecting you to support.”

---

## 14. Workflow (Current vs Future)

### Current

- Human-driven  
- Manual data retrieval  
- High latency

### Future (Agentic AI)

- Intent detection  
- Planning + tool calls  
- Confidence-based response vs escalation

---

## 15. Inputs, Outputs & Constraints

### Inputs

- OMS  
- Logistics APIs  
- Catalog  
- Returns system

### Outputs

- Natural language response  
- Structured logs (intent, confidence, action)

### Constraints

- No fabricated data  
- No PII storage  
- Escalate only via `create_support_case` + `case_id` when human intervention is needed  
- Do not claim cancellation/refund completion unless confirmed by tool output  
- Latency target: < 2 seconds (best effort)

---

## 16. Escalation Model

WALLE uses a **single-step human handoff model** (not a multi-tier routing tree in code).
### Operational Definition (as implemented)
- A turn is marked as escalated when WALLE successfully creates a support case (`create_support_case`) and receives a `case_id`.  
- In logs/metrics, this is represented by `escalation = true`.  
- If no support case is created, escalation remains `false` (including safety refusals and generic system errors).
### Typical Escalation Triggers
- Cancellation requests (no self-service cancel tool in this stack)  
- Refund/payment-impacting actions requiring human confirmation  
- Compensation/dispute-style requests
### Customer-Facing Behavior
- Clearly state WALLE is an automated assistant.  
- Explain that a human agent will handle the request.  
- Share the generated `case_id`.  
- Never claim cancellation/refund is completed unless tool output confirms it.

---

## 17. Error Handling

### Failure Types

- Missing order identifiers / missing required context  
- Tool transport/API failures  
- Ambiguous or incomplete customer requests  
- ReAct iteration/time-limit exhaustion

### Strategy

- Acknowledge limitation clearly  
- Avoid guessing or inventing facts  
- Ask concise clarification when recoverable  
- Escalate to human support only by creating a support case (`create_support_case`)  
- If escalation occurs, provide `case_id` and set clear expectations


---

## 18. Risks & Edge Cases

### Risks

- Hallucination → mitigated via grounding  
- API failures → retry + fallback  
- Ambiguity → clarification  
- Emotional cases → escalate  
- Policy violations → refusal

### Edge Cases

- Multiple orders  
- Conflicting shipment statuses  
- Expired returns  
- Partial refunds  
- Lost/delayed shipments

---

## 19. Metrics & Evaluation

### Metrics

- Resolution rate  
- Escalation rate  
- Accuracy (≥ 90%)  
- Escalation precision (≥ 95%)  
- Latency (<2s)  
- CSAT  
- Hallucination rate (~0)

### Evaluation Approach

- 100–200 test queries  
- Prompt comparisons  
- Tool-call correctness  
- Failure root cause analysis

---

## 20. Logging

### Log

- Query type  
- Response type  
- Tool usage  
- Outcome

### Do NOT Log

- Any PII or payment data

---

## 21. Adaptive Feedback

- Collect thumbs up/down + tags only when a turn is **conclusion-eligible** (support case / return created, **successful `get_order`** OMS observation in the turn’s tool steps, safety refusal, or model footer `WALLE_FEEDBACK_JSON:{"eligible":true}` stripped before display; not on iteration-limit template, LangChain iteration/time-limit wording, or generic error replies). Only the **latest** eligible assistant bubble shows controls.
- Store only non-PII signals  
- Dynamically adjust:
  - Retrieval parameters  
  - Prompt strategies
- Maintain strict safety floor regardless of feedback
- **Streamlit UI:** effective `Top-k`, threshold, and strategy are bound to widget `session_state` keys; after feedback, the app queues the next effective params and applies them at the **beginning** of the following script run (before widgets), which matches Streamlit’s rule that widget-backed keys cannot be reassigned later in the same run.

---

## 22. Response Standards

### Tone

- Clear, neutral, helpful  
- No speculation  
- No overpromising

### Structure

1. Acknowledge
2. Answer with facts
3. Provide next step or escalation

---

## 23. Compliance & Ethics

- Consumer protection laws  
- Data privacy laws  
- No bias or manipulation

---

## 24. Implementation Checklist

- Refusal logic implemented  
- Escalation triggers configured  
- Tool usage validated  
- Retrieval grounding enabled  
- No PII logging  
- Prompt testing completed

---

## 25. Summary

WALLE enables scalable, safe, and efficient customer support automation by combining:

- Tool-based reasoning  
- Structured decision-making  
- Strong guardrails  
- Continuous learning

It transforms support operations into a **proactive, intelligent decision system** capable of handling enterprise-scale workloads reliably.

---

## 26. Deployment Readiness

### Packaging and reproducibility

- App container: `[../Dockerfile](../Dockerfile)`
- Mock API container: `[../wm_api/Dockerfile](../wm_api/Dockerfile)`
- Local multi-service stack: `[../docker-compose.yml](../docker-compose.yml)`
- Environment template: `[../.env.example](../.env.example)`
- Startup / health checks: `[../scripts/start_local_stack.sh](../scripts/start_local_stack.sh)`, `[../scripts/check_local_stack.sh](../scripts/check_local_stack.sh)`

### Secrets and local configuration

- **Submission:** do not ship a real `OPENAI_API_KEY` in the repository; use `[.env.example](../.env.example)` as a template only.
- **Evaluation:** capstone evaluators create **repo-root** `.env` from `.env.example` and set `OPENAI_API_KEY` there (gitignored). `[python-dotenv](https://pypi.org/project/python-dotenv/)` loads that file in `[src/walle/local_secrets.py](../src/walle/local_secrets.py)` with `override=False` before optional `.streamlit/secrets.toml` fallback.
- **Docker Compose:** `[../docker-compose.yml](../docker-compose.yml)` passes `.env` into `walle_app` via `env_file` and sets `WM_API_BASE_URL=http://wm_api:8000` on the app container so tools reach the mock API by service name. Host-run Streamlit should use `http://127.0.0.1:8000` in `.env` (see `[README.md](README.md)` configuration).
- **Local operators:** Building the policy index (`python -m walle index-build`) needs outbound HTTPS to the embeddings endpoint; `APIConnectionError` is usually transient network, VPN, or proxy—the CLI retries embedding calls a few times before failing. Running Compose requires a working `docker` CLI on `PATH` (for example Docker Desktop on macOS).

Full step-by-step for evaluators: `[src/README.md](README.md)` (Capstone evaluator quickstart).

### Observability additions

JSONL records in `src/walle/logs/interactions.jsonl` now include deployment-readiness fields:

- `turn_latency_ms` (existing latency metric)
- `error_stage` (e.g., `react`, `tool_http`, `ui_wrapper`)
- `error_kind` (e.g., `runtime_error`, `iteration_or_time_limit`, `frontend_exception`)
- `wm_api_status_code` when tool observations contain API status failures

### Graceful runtime failures

- `wm_api` tool client now emits normalized error envelopes (`error_kind`: timeout/unreachable/non_json_response/http_error) so downstream handling is deterministic.
- Agent runtime exceptions continue to fall back to safe customer templates and produce structured logs.
- Streamlit catches uncaught runtime exceptions and shows a stable customer-safe fallback message while preserving technical diagnostics in JSONL.

### Regression gate and final evaluator

Run:

```bash
bash scripts/phase8_regression_gate.sh
```

The regression gate runs:

1. Baseline app tests (`src/tests`)
2. `wm_api` backend tests
3. Phase 3-6 smoke regression checks
4. Phase 8 deployment-readiness tests

For deployment-focused evaluation with a structured JSON summary:

```bash
bash scripts/final_deployment_evaluator.sh
```

Optional modes:

- `WALLE_EVAL_WITH_STACK=1 bash scripts/final_deployment_evaluator.sh` (enforce live stack checks)
- `WALLE_EVAL_FULL=1 bash scripts/final_deployment_evaluator.sh` (includes full suite reruns + endpoint checks)

---

## 27. UI Customer Experience Refresh

The Streamlit surface is reshaped to be customer-facing rather than operator-facing.

### What the customer now sees

- A welcoming hero card with a Walmart-inspired stylized logo (spark + wordmark in brand blue/yellow), a friendly greeting ("Hi, I'm WALLE — your shopping support buddy"), and a single-line invitation to ask about orders, returns, shipping, or support.
- A soft light gradient background (white → light blue) replacing the previous dark canvas.
- A sidebar reduced to a single **Clear chat** button.

### What was hidden from the customer view

- Prompt strategy selectbox, Top-k chunks slider, and Relevance threshold slider.
- "Adaptive behaviour (Phase 7)" expander text.
- "API key", "Policy index", and "wm_api (tools)" operator help blocks.
- The "Demo assistant: policy RAG..." caption on the main page.

### What is unchanged

- Phase 7 adaptation logic — `walle_strategy_id`, `walle_retriever_k`, `walle_retrieval_threshold` are still seeded from global feedback and updated by deferred adaptation; the agent still receives proper params each turn.
- Per-message thumbs / tags feedback on conclusion-eligible turns.
- All debug expanders under each assistant reply.
- Logging / JSONL observability and graceful fallback behavior from Phase 8.

### Files

- New: `[frontend/assets/walmart_spark.svg](frontend/assets/walmart_spark.svg)`, `[../.streamlit/config.toml](../.streamlit/config.toml)`.
- Modified: `[frontend/app.py](frontend/app.py)`.

### Iteration 2 — Welcoming, conversational and proactive

Second iteration focused on warmth and removing friction on first contact.

- **Three-zone hero** with animated brand spark, dynamic greeting in the centre, and a friendly mascot on the right. Softer panel using a subtle white-to-light-blue gradient and a deeper shadow.
- **Dynamic time-of-day greeting** ("Good morning / afternoon / evening, friend — how can I help today?") — server-time based, suitable for the capstone demo.
- **Animated spark** — CSS `@keyframes` pulse on the yellow spark group, with a `prefers-reduced-motion` guard for accessibility.
- **Mascot** — new `[frontend/assets/walle_mascot.svg](frontend/assets/walle_mascot.svg)`, a smiley shopping cart in brand colors with a small yellow spark accent.
- **Quick-action chips** on the empty welcome screen only:
  - `Track my order` → `"Can you help me track my order?"`
  - `Start a return` → `"I'd like to start a return on my order"`
  - `Delivery issues` → `"I'm having a delivery issue with my recent order"`
  - `Talk to an agent` → `"I'd like to speak with a human agent"`
  Chip clicks set `st.session_state.walle_pending_prompt` and rerun; the prompt-handling block **always** invokes `st.chat_input` on every run, then uses `pop("walle_pending_prompt")` or the typed value so Streamlit never skips the composer when a chip supplies the turn text (Python `or` short-circuit would omit the widget for that run). The resolved prompt feeds the agent through the exact same turn pipeline (safety pre-check, mandatory RAG, planner, ReAct, logging, feedback eligibility). Chips disappear after the first turn and reappear after Clear chat.

#### Iteration 2 files

- New: `[frontend/assets/walle_mascot.svg](frontend/assets/walle_mascot.svg)`.
- Modified: `[frontend/app.py](frontend/app.py)` — dynamic greeting helper, `_render_hero` and `_render_quick_chips`, expanded brand CSS, single prompt-handling entry point.

---

## Evaluation criteria evidence map (remaining)

- **Retrieval/tool/memory/adaptation proof:** [`../phases_dev/phase4_retrieval_comparison.md`](../phases_dev/phase4_retrieval_comparison.md), [`../phases_dev/phase5_tool_usage.md`](../phases_dev/phase5_tool_usage.md), [`../phases_dev/phase6_findings.md`](../phases_dev/phase6_findings.md), [`../phases_dev/phase7_findings.md`](../phases_dev/phase7_findings.md)
- **Evaluation report with RCA + fix:** [`../phases_dev/phase9_findings.md`](../phases_dev/phase9_findings.md)
- **Safety enforcement demonstration:** [`tests/test_eval_catalog_offline.py`](tests/test_eval_catalog_offline.py), [`../scripts/phase9_eval_harness.sh`](../scripts/phase9_eval_harness.sh), [`walle/safety.py`](walle/safety.py), [`walle/safety_classifier.py`](walle/safety_classifier.py)
- **Framework usage justification:** ReAct runtime in [`walle/react_runner.py`](walle/react_runner.py), orchestrator in [`walle/agent.py`](walle/agent.py), and package map in [`walle/README.md`](walle/README.md)

### VPN/OpenAI note

OpenAI-backed scripts should be run with VPN disconnected in this setup; offline harnesses and evaluator gates remain VPN-safe.

---



---

## License

This repository is for capstone and educational evaluation use unless otherwise specified by project owners.

Project owner and copyright holder: Hari Prasad Thota.