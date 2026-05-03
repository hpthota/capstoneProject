# Capstone project detail — WALLE

WALLE is a self-contained customer-support agent (safety pre-check, policy RAG, ReAct + wm_api tools, planner + session memory, Streamlit UI). Source of truth for architecture: [`src/Walle.md`](src/Walle.md) and [`src/README.md`](src/README.md). **Pipeline + module doclinks:** [`src/walle/README.md`](src/walle/README.md).

**Streamlit:** Welcome quick-action chips inject `walle_pending_prompt`; the UI always calls `st.chat_input` each run and then prefers the popped pending value so the chat composer is not dropped on chip-triggered turns (see [`src/README.md`](src/README.md) — *UI Customer Experience Refresh*).

## Phase 7 — feedback gating (hybrid)

- Thumbs and allowlisted tags appear only on **conclusion-eligible** assistant turns and only on the **latest** such message in the chat.
- **Eligibility:** `support_case_id` or `return_id_created` from tools; a **successful `get_order`** step (parseable OMS JSON with `order_id`, `ok` not false); safety **refusal** pre-check; else a final-line footer `WALLE_FEEDBACK_JSON:{"eligible":true}` parsed and removed in [`src/walle/react_runner.py`](src/walle/react_runner.py) before the customer sees the reply.
- **Excluded:** ReAct iteration/time-limit replies (including the customer-facing iteration-limit template), and generic `LLM_ERROR` customer text.
- **Telemetry:** JSONL rows may include `feedback_eligible` ([`src/walle/logging_jsonl.py`](src/walle/logging_jsonl.py)).

## Phase 8 — deployment readiness

- **Packaging artifacts:** [`Dockerfile`](Dockerfile), [`wm_api/Dockerfile`](wm_api/Dockerfile), [`docker-compose.yml`](docker-compose.yml), and [`.env.example`](.env.example).
- **Local API keys:** `python-dotenv` loads repo-root `.env` (copy from `.env.example`; never commit real keys). See [`src/README.md`](src/README.md) — *Capstone evaluator quickstart* and *API key resolution*.
- **Startup + health checks:** [`scripts/start_local_stack.sh`](scripts/start_local_stack.sh), [`scripts/check_local_stack.sh`](scripts/check_local_stack.sh).
- **Observability extensions:** JSONL now supports `error_stage`, `error_kind`, and `wm_api_status_code` fields in addition to latency metrics.
- **Graceful failures:** `wm_api` transport/protocol/API failures now map to normalized `error_kind` values in tool payloads; Streamlit UI shows a stable customer-safe fallback instead of raw exception text.
- **Regression protection:** single gate command [`scripts/phase8_regression_gate.sh`](scripts/phase8_regression_gate.sh) runs baseline tests + `wm_api` tests + Phase 3-6 smoke tests + Phase 8 reliability tests.
- **Deployment-focused evaluator:** [`scripts/final_deployment_evaluator.sh`](scripts/final_deployment_evaluator.sh) orchestrates the gate plus a structured JSON summary from [`src/tests/final_deployment_evaluator.py`](src/tests/final_deployment_evaluator.py).
- **Evidence:** [`phases_dev/phase8_findings.md`](phases_dev/phase8_findings.md).

## Corrective roadmap (senior review follow-up)

- **Roadmap doc (in repo):** [`phases_dev/walle_corrective_roadmap.md`](phases_dev/walle_corrective_roadmap.md) — waves A–C, deferred backlog, link to findings and optional Cursor plan path.
- **Policy on sync path:** `run_react_turn` summarizer (after programmatic `get_order` / returns sync) receives `retrieval_context_block` from mandatory RAG; `POLICY_GROUNDING_RULES` split from feedback-footer rules in [`src/walle/prompts.py`](src/walle/prompts.py).
- **Preserve ReAct on failed sync:** When every injected sync chunk is failed tool JSON and ReAct output was already non-empty (and not an iteration-limit message), the summarizer replacement is skipped.
- **Other small fixes:** empty/whitespace input → `REFUSAL_EMPTY_INPUT`; clearer `_clip_tool_text` truncation suffix; cached `OpenAI` SDK in [`src/walle/llm_client.py`](src/walle/llm_client.py); ReAct template helpers moved to [`src/walle/react_template.py`](src/walle/react_template.py).

## Phase 9 — evaluation and LangSmith tracing

- **ReAct / quick-action reliability:** A customer line that is only a normalized `ORD_*` id skips `AgentExecutor.invoke` and uses programmatic `get_order` + summarizer (same module), avoiding LangSmith’s “Agent stopped due to iteration limit or time limit” on that shape after *Track my order* → order id.
- **wm_api down / ConnectError:** Tool JSON with `error_kind` `unreachable` or `timeout` maps to a shopper-facing template (`WM_API_UNAVAILABLE` in `templates.py`) and `tool_transport` in turn logs when no successful order/ticket outcome exists; `httpx` transport retries soften brief connection drops. A common local misconfiguration is `WM_API_BASE_URL=http://wm_api:8000` in `.env` while running Streamlit on the host—use `http://127.0.0.1:8000` unless the app runs inside Compose (which overrides the URL for the container).
- **LangSmith (opt-in):** LangChain traces with parent run `walle_run_react_turn`; `RunnableConfig` tags/metadata (`strategy_id`, `session_id`, `retrieval_status`, `topic_coarse`) on ReAct executor and summarizer invokes. [`src/walle/react_runner.py`](src/walle/react_runner.py), [`src/walle/agent.py`](src/walle/agent.py). Env vars in [`.env.example`](.env.example); pin [`requirements.txt`](requirements.txt) `langsmith`.
- **Offline harness:** [`scripts/phase9_eval_harness.sh`](scripts/phase9_eval_harness.sh) (Phase 6 scenarios, **YAML eval catalog** offline tests in [`src/tests/test_eval_catalog_offline.py`](src/tests/test_eval_catalog_offline.py), smoke, Phase 8, Phase 9 config tests).
- **Eval catalog:** [`src/walle/data/eval_scenarios.yaml`](src/walle/data/eval_scenarios.yaml), [`phases_dev/walle_eval_scenarios.md`](phases_dev/walle_eval_scenarios.md); optional live run [`src/walle/scripts/run_eval_catalog_live.py`](src/walle/scripts/run_eval_catalog_live.py) with `WALLE_EVAL_CATALOG_LIVE=1` → `artifacts/eval_runs/*.jsonl`.
- **Evidence:** [`phases_dev/phase9_findings.md`](phases_dev/phase9_findings.md) (JSONL-based metrics, RCA, safety/ethics, roadmap, coverage matrix).

## Evaluation criteria evidence map (remaining)

- **Retrieval/tool/memory/adaptation proof:** [`phases_dev/phase4_retrieval_comparison.md`](phases_dev/phase4_retrieval_comparison.md), [`phases_dev/phase5_tool_usage.md`](phases_dev/phase5_tool_usage.md), [`phases_dev/phase6_findings.md`](phases_dev/phase6_findings.md), [`phases_dev/phase7_findings.md`](phases_dev/phase7_findings.md)
- **Evaluation report with RCA + fix:** [`phases_dev/phase9_findings.md`](phases_dev/phase9_findings.md)
- **Safety enforcement demo:** [`src/tests/test_eval_catalog_offline.py`](src/tests/test_eval_catalog_offline.py), [`scripts/phase9_eval_harness.sh`](scripts/phase9_eval_harness.sh), safety layers in [`src/walle/safety.py`](src/walle/safety.py) and [`src/walle/safety_classifier.py`](src/walle/safety_classifier.py)
- **Framework usage justification:** LangChain ReAct runtime in [`src/walle/react_runner.py`](src/walle/react_runner.py) and module map in [`src/walle/README.md`](src/walle/README.md)

## VPN/OpenAI note

In this setup, OpenAI-backed commands should be run with VPN disconnected; offline harnesses and evaluator gates can run while VPN is connected.

## License

This repository is for capstone and educational evaluation use unless otherwise specified by project owners.

Project owner and copyright holder: Hari Prasad Thota.
