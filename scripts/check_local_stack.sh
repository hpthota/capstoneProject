#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "Checking wm_api health..."
curl -fsS "http://127.0.0.1:8000/health" >/dev/null
echo "wm_api is healthy."

echo "Checking Streamlit app endpoint..."
curl -fsS "http://127.0.0.1:8501/" >/dev/null
echo "Streamlit endpoint reachable."

echo "All local stack checks passed."
