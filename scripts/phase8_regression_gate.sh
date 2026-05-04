#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Deterministic offline gate env: avoid live API/tracing side effects in unit tests.
export OPENAI_API_KEY=""
export LANGCHAIN_TRACING_V2="false"
export LANGCHAIN_API_KEY=""
export LANGSMITH_API_KEY=""

if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
  PY_BIN="$ROOT_DIR/.venv/bin/python"
else
  PY_BIN="python3"
fi

echo "==> Running baseline app tests"
PYTHONPATH=src "$PY_BIN" -m unittest discover -s src/tests -p 'test_*.py' -v

echo "==> Running wm_api backend tests"
(
  cd wm_api
  PYTHONPATH=. "$PY_BIN" -m unittest discover -s tests -p 'test_*.py' -v
)

echo "==> Running Phase 3-6 smoke regression suite"
PYTHONPATH=src "$PY_BIN" -m unittest src.tests.test_phase3to6_regression_smoke -v

echo "==> Running Phase 8 readiness suite"
PYTHONPATH=src "$PY_BIN" -m unittest src.tests.test_phase8_deployment_readiness -v

echo "Phase 8 regression gate passed."
