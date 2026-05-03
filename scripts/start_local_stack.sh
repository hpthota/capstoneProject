#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f ".env" ]]; then
  echo "Missing .env. Copy .env.example to .env and set OPENAI_API_KEY."
  exit 1
fi

docker compose up --build -d
echo "Stack started. Run scripts/check_local_stack.sh to validate health."
