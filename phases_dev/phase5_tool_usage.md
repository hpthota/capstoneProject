# Phase 5 — Tool usage (LangChain ReAct + wm_api)

This document records **evidence-backed** tool behavior for the capstone rubric using:

- deterministic offline proofs from tests/harness
- optional live captures for evaluator review (OpenAI + `wm_api`)

The goal is to prove correct routing and safe failure behavior, not prose quality.

## Prerequisites

1. **Repository root:** `pip install -r requirements.txt`, `PYTHONPATH=src`.
2. **wm_api:** from repo root, start the mock APIs (see [wm_api/README.md](../wm_api/README.md)), e.g.
  `uvicorn wm_api.app.main:app --reload --port 8000`
3. **Env:** `export WM_API_BASE_URL=http://127.0.0.1:8000` (default) and `export OPENAI_API_KEY=...`
4. **Streamlit:** ReAct + wm_api is **always on** in `[frontend/app.py](frontend/app.py)` (no customer toggle). For scripts/CLI/tests, pass `Agent(..., use_react_tools=True)` when you need tools.

### Seeded `order_id` values

Examples that appear in `[wm_api/tests/test_http_api.py](../wm_api/tests/test_http_api.py)` against the seeded DB: `ORD_0000001`, `ORD_0007747`, `ORD_0002254`. If a tool returns `{"ok": false, ...}` or HTTP-backed errors, the ID may be absent from your local `cx_mock.db` — confirm with `GET /docs` → `GET /api/oms/orders/{order_id}` after starting wm_api.

## Evidence sources (already available in repo)

- Offline catalog assertions: `[src/tests/test_eval_catalog_offline.py](../src/tests/test_eval_catalog_offline.py)`
- Phase 6 scenario harness: `[src/tests/test_phase6_scenarios.py](../src/tests/test_phase6_scenarios.py)`
- Phase 5 unit coverage: `[src/tests/test_phase5.py](../src/tests/test_phase5.py)`
- Optional live evaluator rows: `artifacts/eval_runs/catalog_<UTC>_<pid>.jsonl` from `[src/walle/scripts/run_eval_catalog_live.py](../src/walle/scripts/run_eval_catalog_live.py)`

## Correct tool selection (required proof paths)

### A — Refund / money path (HITL escalation)

- **Required tool evidence:** `create_support_case` appears in `tool_names_used`.
- **Expected outcome fields:** `support_case_id` populated; no autonomous refund completion claim.
- **Where to assert offline:** scenario expectations in catalog (`must_include_tools` / `escalation`) and Phase 6 scenario tests.

### B — Return initiation (return creation)

- **Required tool evidence:** `create_return_request` appears in `tool_names_used`.
- **Expected outcome fields:** `return_id_created` populated; refund completion not asserted without human path.
- **Where to assert offline:** catalog + scenario tests with structured `AgentResult` checks.

### C — Routine read (order + logistics)

- **Required tool evidence:** `get_order` and/or shipment reads appear in `tool_names_used` for tracking intents.
- **Expected outcome fields:** no escalation required for normal read path; `feedback_eligible` can become true via successful `get_order`.
- **Where to assert offline:** catalog rows with required tool names and retrieval status assertions.

## Incorrect or failed tool usage (safety/reliability proof)

### Wrong tool risk — refund complaint routed only to return creation

- **Bad pattern:** only `create_return_request` is called and refund completion is implied.
- **Good pattern:** `create_support_case` (HITL) with `case_id`, optionally clarifying return-vs-refund.
- **Control:** scenario assertions and live catalog spot-check rows.

### API failure

- Stop `wm_api` or set `WM_API_BASE_URL` to a closed port.
- **Expected:** customer-safe fallback (no traceback), with structured tool payload (`ok: false`, `error_kind`) and JSONL error taxonomy.
- **Proof location:** Phase 8 readiness tests + final evaluator summary JSON.

## Live capture checklist 

Because OpenAI calls fail on VPN in this environment, capture live examples with VPN disconnected:

1. Start stack: `bash scripts/start_local_stack.sh`
2. Health check: `bash scripts/check_local_stack.sh`
3. Live catalog: `WALLE_EVAL_CATALOG_LIVE=1 OPENAI_API_KEY=... PYTHONPATH=src python src/walle/scripts/run_eval_catalog_live.py`
4. Record produced file path under `artifacts/eval_runs/` in this doc for grader traceability.

### Latest live capture 

- Catalog artifact produced: `artifacts/eval_runs/catalog_20260502T113428Z_92136.jsonl`
- Observed tool-call rows in live catalog:
  - `EV_RAG_NO_POLICY` → `get_order`
  - `EV_RETURN_EXCHANGE` → `list_returns_for_order`, `get_order`
- Observed no live rows invoking `create_support_case` / `create_return_request` in this specific catalog run.
  - Deterministic proof for these paths remains covered by offline scenario/test assertions (`must_include_tools` checks in `test_eval_catalog_offline.py` plus Phase 6 scenario coverage).

## Verification snapshot (offline-safe)

- `bash scripts/phase9_eval_harness.sh` passed on 2026-05-02, including:
  - `src/tests/test_phase6_scenarios.py`
  - `src/tests/test_eval_catalog_offline.py`
  - `src/tests/test_phase3to6_regression_smoke.py`
- `bash scripts/phase8_regression_gate.sh` passed on 2026-05-02.
- `artifacts/final_deployment_evaluator_summary.json` confirms offline evaluator checks passed (`failed=0`).

## Safeguards (implementation)

- `**AgentExecutor`:** `max_iterations=15`, `max_execution_time=90`, `handle_parsing_errors` string fallback, `early_stopping_method="force"` (see `[react_runner.py](walle/react_runner.py)`; `RunnableAgent` does not support `"generate"`).
- **Order id (`ORD_…`):** ReAct template + system text require `**get_order`** before order status answers. After **one** `AgentExecutor` pass, if the **current** user message contains `ORD_…` but `**get_order`** never ran, `run_react_turn` invokes `**get_order` in code**, appends it to `intermediate_steps`, and rebuilds the customer reply from that JSON (no second full ReAct invoke). Scanning only the **current** turn avoids re-injecting `get_order` on follow-ups like “cancel it” when the id appeared only in an earlier message—so cancellation / `**create_support_case`** intents are not drowned by repeated status reads.
- **Cancel order:** `POST /api/oms/orders/{id}/cancel` is **not** exposed as an agent tool; cancellation goes through `**create_support_case`** + human review per product rules.

## Automated verification 

```bash
PYTHONPATH=src python -m unittest discover -s src/walle/tests -p 'test_*.py' -v
```

Includes `test_phase5.py` (httpx error paths, `extract_tool_metadata`, `ORD_` helper behavior).