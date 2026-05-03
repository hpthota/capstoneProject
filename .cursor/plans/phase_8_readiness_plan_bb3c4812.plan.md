---
name: Phase 8 readiness plan
overview: Implement Phase 8 by hardening deployment packaging, runtime-failure handling, and observability using the existing JSONL logging stack; deliver reproducible local execution and cloud-ready artifacts/documentation without locking into a specific cloud service.
todos:
  - id: packaging-artifacts
    content: Add provider-neutral deployment packaging artifacts (Dockerfile, optional compose, env template, startup guidance).
    status: completed
  - id: observability-hardening
    content: Extend JSONL logs with clear error categorization while preserving existing latency metrics and privacy constraints.
    status: completed
  - id: failure-handling
    content: Standardize graceful failure behavior across wm_api client, agent runtime exceptions, and Streamlit presentation.
    status: completed
  - id: phase8-tests
    content: Add Phase 8 tests for latency/error logging and graceful failure paths.
    status: completed
  - id: phase3to7-regression-gate
    content: Add and enforce a Phase 3-7 regression gate (existing tests + new Phase 3-6 smoke scenarios) with a single documented command as a mandatory pre-merge check for Phase 8.
    status: completed
  - id: phase8-docs
    content: Update src/README.md, src/Walle.md, projectDetail.md, src/phases.md and add phase8 findings evidence.
    status: completed
isProject: false
---

# Phase 8 Implementation Plan

## Scope Anchors (Confirmed)
- Deployment readiness for **both** local and cloud contexts.
- Cloud output should be **documentation/scripts only** (service-agnostic), not tied to a single Azure service yet.
- Observability scope is **basic structured JSON logs** with latency/error capture (no OpenTelemetry/App Insights integration now).

## What We Will Build
- A reproducible deployment packaging layer (runtime config template + containerization + startup scripts) for the app stack.
- A minimal runtime reliability layer that converts unexpected failures into stable user-safe responses while preserving actionable log events.
- A strict non-regression gate to ensure agentic features delivered in Phases 3-7 keep working exactly as expected.
- A documented validation flow proving:
  - local deployment runbook works end-to-end,
  - latency and error logs are captured consistently,
  - graceful failure behavior is demonstrable for key failure modes,
  - Phase 3-7 behavior remains intact via explicit regression checks.

## Implementation Steps
1. **Package and bootstrap for reproducible deployment**
   - Add cloud-ready but provider-neutral artifacts:
     - `Dockerfile` for the Streamlit app runtime.
     - Optional `docker-compose.yml` to run app + `wm_api` together locally.
     - `.env.example` consolidating required env vars (`OPENAI_API_KEY`, `WM_API_BASE_URL`, memory/feedback paths).
   - Add startup/health-check script references so run commands are deterministic.
   - Reuse existing runtime assumptions documented in [src/README.md](src/README.md) and [wm_api/README.md](wm_api/README.md).

2. **Strengthen structured logging for deployment operations**
   - Extend current JSONL record shape in [src/walle/logging_jsonl.py](src/walle/logging_jsonl.py) and write path in [src/walle/agent.py](src/walle/agent.py) with deployment-focused fields where useful:
     - high-level `error_stage`/`error_kind` (retrieval, planner, tool/http, react, ui wrapper),
     - optional `wm_api_status_code` when tool HTTP errors are known,
     - existing `turn_latency_ms` retained as primary latency metric.
   - Keep logs privacy-safe (no raw user transcript persistence).

3. **Harden graceful failure handling paths**
   - Normalize failure envelopes at the integration boundary in [src/walle/wm_api_client.py](src/walle/wm_api_client.py) so timeouts/unreachable/non-json/4xx/5xx are consistently represented.
   - Ensure UI fallback messaging in [src/frontend/app.py](src/frontend/app.py) remains user-safe and non-crashing, while preserving debugging details in logs instead of chat text.
   - Keep current template-based fallback behavior in [src/walle/agent.py](src/walle/agent.py) and tighten classification so runtime failures are easy to identify post-run.

4. **Add Phase 8 verification tests/evidence**
   - Add targeted tests for:
     - log schema additions and latency/error population,
     - wm_api timeout/unreachable/error payload behavior,
     - graceful fallback for agent-level runtime exceptions.
   - Place under existing tests area (`src/tests/` or `src/walle/tests/`, aligned with current suite conventions).

5. **Add a mandatory Phase 3-7 non-regression gate**
   - Require currently available baseline suites to pass before considering Phase 8 complete:
     - `PYTHONPATH=src python3 -m unittest discover -s src/tests -p 'test_*.py' -v` (existing app tests, currently Phase 7 focused),
     - `PYTHONPATH=. python -m unittest discover -s tests -p 'test_*.py' -v` from `wm_api/` (tool backend stability).
   - Add a new lightweight smoke suite (for example `src/tests/test_phase3to6_regression_smoke.py`) to validate core agentic behaviors that are not fully covered by existing tests:
     - Phase 3: safety/template fallback and strategy behavior,
     - Phase 4: mandatory retrieval status path (`ok`/degraded handling),
     - Phase 5: ReAct tool orchestration (`get_order`, `create_support_case`, `create_return_request`),
     - Phase 6: planner + memory continuity across turns,
     - Phase 7: feedback eligibility/adaptation behavior on eligible turns.
   - Add a single regression command/script (for example `scripts/phase8_regression_gate.sh`) documented in `src/README.md` that runs:
     1) existing `src/tests`,
     2) `wm_api/tests`,
     3) the new Phase 3-6 smoke suite,
     4) Phase 8 observability/failure tests.

6. **Document deployment assumptions and limitations (Phase 8 deliverables)**
   - Update phase docs and project docs with a dedicated Phase 8 section:
     - [src/phases.md](src/phases.md)
     - [src/README.md](src/README.md)
     - [src/Walle.md](src/Walle.md)
     - [projectDetail.md](projectDetail.md)
   - Add a new findings artifact (e.g., `src/phase8_findings.md`) containing:
     - local run + container run commands,
     - sample latency/error JSONL entries,
     - graceful failure demo scenarios (wm_api down, timeout, model call error),
     - explicit limitations and cloud assumptions.

## Validation Flow
```mermaid
flowchart TD
userInput[UserTurn] --> agentRun[Agent.run_turn]
agentRun --> toolCalls[ReActAndwm_apiCalls]
agentRun --> retrievalPlanner[RetrievalAndPlanner]
retrievalPlanner --> response[CustomerSafeResponse]
toolCalls --> response
agentRun --> jsonl[JSONLLogWrite]
jsonl --> latencyError[LatencyAndErrorFields]
response --> demoChecks[Phase8DemoChecks]
latencyError --> demoChecks
demoChecks --> regressionGate[Phase3to7RegressionGate]
regressionGate --> releaseReady[Phase8Ready]
```

## Acceptance Criteria
- Project can be started reproducibly via documented local commands and via containerized commands.
- JSONL logs contain latency and categorized runtime errors for failure scenarios.
- Known runtime failures degrade gracefully (no UI crash, clear user-safe response).
- Phase 3-7 tests and smoke flows pass unchanged after Phase 8 changes.
- A documented regression command exists and is used as a release gate for Phase 8.
- Phase 8 documentation is complete across required project docs with assumptions/limitations explicitly listed.

## Regression Gate Command Matrix
- **Baseline app tests (existing):** `PYTHONPATH=src python3 -m unittest discover -s src/tests -p 'test_*.py' -v`
- **wm_api stability tests (existing):** from `wm_api/` run `PYTHONPATH=. python -m unittest discover -s tests -p 'test_*.py' -v`
- **New agentic smoke suite (to add):** `PYTHONPATH=src python3 -m unittest src.tests.test_phase3to6_regression_smoke -v`
- **Phase 8 reliability/observability suite (to add):** `PYTHONPATH=src python3 -m unittest src.tests.test_phase8_deployment_readiness -v`
- **Single gate wrapper (to add):** `bash scripts/phase8_regression_gate.sh`