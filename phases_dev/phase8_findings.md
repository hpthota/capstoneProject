# Phase 8 Findings — Deployment Readiness

## Scope delivered

- Packaging and reproducibility for local + cloud-ready workflows (service-agnostic).
- Structured latency/error observability without external APM dependency.
- Graceful runtime failure handling across tool client, agent runtime, and Streamlit wrapper.
- Regression gate to protect Phase 3-7 capabilities while introducing Phase 8 changes.

## Deployment artifacts

- App image: `Dockerfile`
- Mock API image: `wm_api/Dockerfile`
- Two-service stack: `docker-compose.yml`
- Environment template: `.env.example`
- Local startup script: `scripts/start_local_stack.sh`
- Health-check script: `scripts/check_local_stack.sh`
- Regression gate script: `scripts/phase8_regression_gate.sh`

## Reproducible local run

```bash
cp .env.example .env
# Set OPENAI_API_KEY in .env
bash scripts/start_local_stack.sh
bash scripts/check_local_stack.sh
```

Streamlit and the WALLE CLI load repo-root `.env` via **`python-dotenv`** (`load_repo_dotenv()` in `src/walle/local_secrets.py`, `override=False`) so evaluators are not required to `export` variables manually for local runs; Docker Compose still injects the same keys through `env_file`.

Expected endpoints:

- Streamlit: `http://127.0.0.1:8501`
- wm_api health: `http://127.0.0.1:8000/health`

## Structured logging additions

`src/walle/logging_jsonl.py` now supports:

- `error_stage` — broad failure location classification (`react`, `tool_http`, `ui_wrapper`).
- `error_kind` — normalized failure type (`runtime_error`, `unexpected_exception`, `iteration_or_time_limit`, `frontend_exception`, etc.).
- `wm_api_status_code` — extracted status code from tool observations where available.

Existing metrics retained:

- `turn_latency_ms`
- `react_iteration_count`
- `feedback_eligible`
- retrieval/planner metadata and allowlisted session context signals.

## Graceful failure scenarios demonstrated

1. **wm_api API failure with status code**
   - Observation includes `{"ok": false, "status_code": 503, ...}`
   - Agent logs `error_stage=tool_http`, `error_kind=wm_api_http_error`, `wm_api_status_code=503`
   - User still receives a stable response path.

2. **Agent runtime exception**
   - ReAct invocation raises `RuntimeError`
   - Agent returns `LLM_ERROR` safe template
   - JSONL captures `error_stage=react`, `error_kind=runtime_error`.

3. **Frontend wrapper exception**
   - Streamlit catches unexpected exception from `run_turn`
   - User sees safe fallback text (no raw traceback)
   - JSONL captures `intent_id=UI_RUNTIME_ERROR`, `error_stage=ui_wrapper`, `error_kind=frontend_exception`.

4. **wm_api client transport/protocol failures**
   - Standardized payload now includes `error_kind` values:
     - `timeout`
     - `unreachable`
     - `non_json_response`
     - `http_error`

## Regression gate (Phase 3-7 protection)

Run end-to-end gate:

```bash
bash scripts/phase8_regression_gate.sh
```

It executes:

1. Existing app tests in `src/tests`
2. Existing backend tests in `wm_api/tests`
3. New Phase 3-6 smoke suite (`src/tests/test_phase3to6_regression_smoke.py`)
4. New Phase 8 readiness suite (`src/tests/test_phase8_deployment_readiness.py`)

## Assumptions and limitations

- Docker/Compose must be installed locally.
- `OPENAI_API_KEY` is still required for live model-backed behavior.
- Cloud deployment remains service-agnostic at this phase (no provider-specific IaC committed).
- `wm_api` remains a mock system and is not production-authenticated.
- JSONL logs remain local-file based; no centralized log collector is configured in Phase 8.
