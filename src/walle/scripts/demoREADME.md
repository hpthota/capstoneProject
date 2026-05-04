# WALLE Demo Scripts Runbook

This runbook centralizes demo and evaluation commands for WALLE. It is designed for two execution styles:

- End-to-end demo flow (single operator run path).
- Phase-specific evaluation flow (Phase 3/4/6/8/9 checks).

Run all commands from repository root:

```bash
cd /path/to/capstoneProject
```

## 1) Prerequisites

- Python environment available (`python3` or `.venv/bin/python`).
- Repo `.env` present for local stack workflows:
  - `cp .env.example .env`
- `OPENAI_API_KEY` required for live model-backed scripts.
- For retrieval-backed demos, ensure policy index is built:

```bash
PYTHONPATH=src python -m walle index-build
```

- For local service checks and full stack demo, Docker must be available.

## 2) Quick Start: End-to-End Demo

Use this sequence for presentation-day or full readiness walkthroughs.

### Step A — Start local stack

```bash
bash scripts/start_local_stack.sh
```

What it does:
- Verifies `.env` exists.
- Starts `wm_api` + frontend via `docker compose up --build -d`.

### Step B — Validate stack health

```bash
bash scripts/check_local_stack.sh
```

Checks:
- `http://127.0.0.1:8000/health` (`wm_api`)
- `http://127.0.0.1:8501/` (Streamlit frontend)

### Step C — Run final evaluator

```bash
bash scripts/final_deployment_evaluator.sh
```

Default behavior:
- Runs Phase 8 regression gate.
- Produces summary JSON at `artifacts/final_deployment_evaluator_summary.json`.

Useful evaluator toggles:

```bash
WALLE_EVAL_WITH_STACK=1 bash scripts/final_deployment_evaluator.sh
WALLE_EVAL_FULL=1 bash scripts/final_deployment_evaluator.sh
FINAL_EVAL_REPORT_PATH=artifacts/custom_summary.json bash scripts/final_deployment_evaluator.sh
```

## 3) Phase-Specific Evaluation Commands

### Phase 3 — Prompt strategy comparison

```bash
PYTHONPATH=src python src/walle/scripts/compare_prompts.py
```

- Compares strategy outputs on `walle/data/eval_prompts.txt`.
- Writes report to `phases_dev/phase3_prompt_comparison.md`.
- Requires `OPENAI_API_KEY` for a live run.

### Phase 4 — Retrieval comparison (ON vs OFF)

```bash
PYTHONPATH=src python src/walle/scripts/compare_retrieval.py
```

- Runs the same queries with retrieval enabled and disabled.
- Uses ReAct + `wm_api` path for comparison behavior.
- Writes report to `phases_dev/phase4_retrieval_comparison.md`.
- Requires `OPENAI_API_KEY`; retrieval index should be built first.

### Phase 5 — Tool-runtime and wm_api client evaluation

```bash
PYTHONPATH=src python -m unittest src/tests/test_phase5.py -v

### Phase 6 — Optional live eval smoke

```bash
WALLE_PHASE6_LIVE_EVAL=1 OPENAI_API_KEY=... PYTHONPATH=src python src/walle/scripts/phase6_live_eval.py
```

- Executes optional live Tier-C checks (golden RAG + transcript-style turns).
- Emits JSON lines to stdout (can be redirected to an artifact file).

### Phase 8 — Regression/readiness gate

```bash
bash scripts/phase8_regression_gate.sh
```

Runs:
- App test discovery (`src/tests`)
- `wm_api` backend tests
- Phase 3-6 smoke regression
- Phase 8 readiness suite

### Phase 9 — Offline harness

```bash
bash scripts/phase9_eval_harness.sh
```

Runs offline-safe suites:
- Phase 6 scenarios
- YAML eval catalog offline tests
- Phase 3-6 smoke
- Phase 8 readiness
- Phase 9 LangSmith config tests (no network required)

Offline harness/gate scripts also force deterministic env:
- `OPENAI_API_KEY=""`
- `LANGCHAIN_TRACING_V2=false`
- empty `LANGCHAIN_API_KEY` and `LANGSMITH_API_KEY`

This keeps regressions stable and avoids unintended live fast-path behavior during evaluator runs.

### Phase 9 — Optional live catalog run

```bash
export WALLE_EVAL_CATALOG_LIVE=1
export OPENAI_API_KEY=...
PYTHONPATH=src python src/walle/scripts/run_eval_catalog_live.py
```

- Executes catalog rows end-to-end (skips `react:` stub-only rows).
- Writes JSONL output to `artifacts/eval_runs/catalog_<UTC>_<pid>.jsonl`.

## 4) Offline vs Live: Quick Decision Guide

- Use **offline harness/gates** when you need deterministic CI-safe checks:
  - `scripts/phase8_regression_gate.sh`
  - `scripts/phase9_eval_harness.sh`
  - `scripts/final_deployment_evaluator.sh` (without live toggles)
- Use **live scripts** when you need end-to-end behavior with actual model/API interactions:
  - `src/walle/scripts/phase6_live_eval.py`
  - `src/walle/scripts/run_eval_catalog_live.py`
  - `src/walle/scripts/compare_prompts.py`
  - `src/walle/scripts/compare_retrieval.py`

Fast-path scope note (for interpreting demo outcomes):
- ReAct bypass is intentionally limited to:
  - bare `ORD_*` continuity turn, and
  - bare vague follow-ups (`yes/ok/sure/please/no thanks/that's all`).
- Generic no-order prompts still execute via normal ReAct/executor flow.

## 5) Common Troubleshooting

- Missing `.env`:
  - `cp .env.example .env`
- Missing API key for live scripts:
  - `export OPENAI_API_KEY=...`
- `wm_api` unreachable on host runs:
  - For host-mode tools, keep `WM_API_BASE_URL=http://127.0.0.1:8000`.
- Stack health check fails:
  - Re-run `bash scripts/start_local_stack.sh`, then `bash scripts/check_local_stack.sh`.

## 6) Reference Docs

- Repo operations and testing guide: [`src/README.md`](../../README.md)
- WALLE package/module map: [`src/walle/README.md`](../README.md)
