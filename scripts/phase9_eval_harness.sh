#!/usr/bin/env bash
# Phase 9 — offline evaluation harness (no LangSmith network required).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Deterministic offline harness env: no live LLM/tracing dependency.
export OPENAI_API_KEY=""
export LANGCHAIN_TRACING_V2="false"
export LANGCHAIN_API_KEY=""
export LANGSMITH_API_KEY=""

if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
  PY_BIN="$ROOT_DIR/.venv/bin/python"
else
  PY_BIN="python3"
fi

echo "==> Phase 9 eval harness: Phase 6 scenario tests (TC-* coverage)"
PYTHONPATH=src "$PY_BIN" -m unittest src.tests.test_phase6_scenarios -v

echo "==> Phase 9 eval harness: evaluation scenario catalog (YAML, offline)"
PYTHONPATH=src "$PY_BIN" -m unittest src.tests.test_eval_catalog_offline -v

echo "==> Phase 9 eval harness: Phase 3-6 smoke regression"
PYTHONPATH=src "$PY_BIN" -m unittest src.tests.test_phase3to6_regression_smoke -v

echo "==> Phase 9 eval harness: Phase 8 deployment readiness"
PYTHONPATH=src "$PY_BIN" -m unittest src.tests.test_phase8_deployment_readiness -v

echo "==> Phase 9 eval harness: LangSmith config wiring (offline)"
PYTHONPATH=src "$PY_BIN" -m unittest src.tests.test_phase9_langsmith_config -v

echo "Phase 9 eval harness passed."
