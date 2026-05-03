#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
  PY_BIN="$ROOT_DIR/.venv/bin/python"
else
  PY_BIN="python3"
fi

REPORT_PATH="${FINAL_EVAL_REPORT_PATH:-artifacts/final_deployment_evaluator_summary.json}"
WITH_STACK_CHECKS="${WALLE_EVAL_WITH_STACK:-0}"
FULL_MODE="${WALLE_EVAL_FULL:-0}"

echo "==> Final deployment evaluator starting"
echo "    python: $PY_BIN"
echo "    report: $REPORT_PATH"

if [[ ! -f "$ROOT_DIR/.env" && -z "${OPENAI_API_KEY:-}" ]]; then
  echo "Warning: neither .env nor OPENAI_API_KEY is set."
  echo "Proceeding with offline-safe test suites."
fi

if [[ "$WITH_STACK_CHECKS" == "1" ]]; then
  echo "==> Running local stack health checks"
  bash "$ROOT_DIR/scripts/check_local_stack.sh"
fi

echo "==> Running baseline regression gate"
bash "$ROOT_DIR/scripts/phase8_regression_gate.sh"

echo "==> Running structured deployment evaluator summary"
if [[ "$FULL_MODE" == "1" ]]; then
  PYTHONPATH=src "$PY_BIN" src/tests/final_deployment_evaluator.py \
    --full \
    --check-live-endpoints \
    --report "$REPORT_PATH"
else
  PYTHONPATH=src "$PY_BIN" src/tests/final_deployment_evaluator.py \
    --report "$REPORT_PATH"
fi

echo "Final deployment evaluator passed."
