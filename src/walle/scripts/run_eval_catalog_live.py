#!/usr/bin/env python3
"""
Optional live tier: run ``eval_scenarios.yaml`` rows end-to-end (real planner, RAG, ReAct, wm_api).

Requires:
  export WALLE_EVAL_CATALOG_LIVE=1   # or true / yes
  export OPENAI_API_KEY=...
  wm_api on ``WM_API_BASE_URL`` (default http://127.0.0.1:8000)
  Built policy index for meaningful RAG (see ``src/README.md`` Phase 4).

Skips scenarios that define a ``react:`` block (those are for offline stub tests only).

Appends one JSON object per line to ``artifacts/eval_runs/catalog_<UTC>_<pid>.jsonl`` under the repo root.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _src_dir() -> Path:
    return Path(__file__).resolve().parents[2]


def main() -> int:
    src = _src_dir()
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))

    # Match app/CLI behavior: allow .env / .streamlit/secrets bootstrap.
    from walle.local_secrets import bootstrap_openai_env_from_streamlit_secrets

    bootstrap_openai_env_from_streamlit_secrets()

    flag = os.environ.get("WALLE_EVAL_CATALOG_LIVE", "").strip().lower()
    if flag not in ("1", "true", "yes"):
        print(
            "Set WALLE_EVAL_CATALOG_LIVE=1 and OPENAI_API_KEY to run catalog live eval.",
            file=sys.stderr,
        )
        return 0

    if not os.environ.get("OPENAI_API_KEY", "").strip():
        print("OPENAI_API_KEY is required for catalog live eval.", file=sys.stderr)
        return 1

    from walle.agent import Agent
    from walle.eval_scenarios import load_eval_scenarios
    from walle.retrieval import LangChainPolicyRetriever

    root = _repo_root()
    out_dir = root / "artifacts" / "eval_runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = out_dir / f"catalog_{stamp}_{os.getpid()}.jsonl"

    retriever = LangChainPolicyRetriever()
    agent = Agent(strategy_id="safety_first", enable_logging=False, retriever=retriever)
    catalog = load_eval_scenarios()
    live_rows = [s for s in catalog if isinstance(s, dict) and not s.get("react")]

    with out_path.open("w", encoding="utf-8") as fh:
        for sc in live_rows:
            case_id = str(sc.get("id", ""))
            user_text = str(sc.get("user_text", ""))
            conv = sc.get("conversation") or []
            if not isinstance(conv, list):
                conv = []
            t0 = time.perf_counter()
            r = agent.run_turn(user_text, conversation=conv, session_id=f"eval-live-{case_id}")
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            rec = {
                "kind": "eval_catalog_live",
                "id": case_id,
                "tags": sc.get("tags"),
                "user_text": user_text,
                "intent_id": r.intent_id,
                "template_key": r.template_key,
                "refusal": r.refusal,
                "tool_names_used": list(r.tool_names_used),
                "retrieval_status": r.retrieval_status,
                "escalation": r.escalation,
                "error_stage": r.error_stage,
                "error_kind": r.error_kind,
                "planner_ok": r.planner_ok,
                "feedback_eligible": r.feedback_eligible,
                "latency_ms": elapsed_ms,
                "response_preview": (r.response or "")[:400],
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()

    print(str(out_path), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
