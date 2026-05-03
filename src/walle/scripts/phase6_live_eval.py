#!/usr/bin/env python3
"""
Tier C — optional live Phase 6 / cross-phase smoke eval.

Requires:
  export WALLE_PHASE6_LIVE_EVAL=1
  export OPENAI_API_KEY=..
  wm_api on WM_API_BASE_URL (default http://127.0.0.1:8000)
  Built policy index for meaningful RAG scores (see README Phase 4).

Prints one JSON object per transcript line to stdout (for piping / CI artifacts).

Package layout: see ``../README.md`` in ``walle``.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def _repo_src() -> Path:
    return Path(__file__).resolve().parents[2]


def main() -> int:
    src = _repo_src()
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))

    # Match app/CLI behavior: allow .env / .streamlit/secrets bootstrap.
    from walle.local_secrets import bootstrap_openai_env_from_streamlit_secrets

    bootstrap_openai_env_from_streamlit_secrets()

    if os.environ.get("WALLE_PHASE6_LIVE_EVAL", "").strip() not in ("1", "true", "yes"):
        print(
            "Set WALLE_PHASE6_LIVE_EVAL=1 and OPENAI_API_KEY to run live eval.",
            file=sys.stderr,
        )
        return 0

    if not os.environ.get("OPENAI_API_KEY", "").strip():
        print("OPENAI_API_KEY is required for live eval.", file=sys.stderr)
        return 1

    from walle.agent import Agent
    from walle.retrieval import LangChainPolicyRetriever

    retriever = LangChainPolicyRetriever()
    agent = Agent(strategy_id="safety_first", enable_logging=False, retriever=retriever)

    golden_queries = [
        ("rag_golden_return", "What is the return window for electronics?"),
        ("rag_golden_shipping", "How long does standard shipping usually take?"),
    ]
    for qid, qtext in golden_queries:
        r = agent.run_turn(qtext, conversation=[], session_id=None)
        print(
            json.dumps(
                {
                    "kind": "golden_rag",
                    "id": qid,
                    "retrieval_status": r.retrieval_status,
                    "retrieval_top_score": r.retrieval_top_score,
                    "retrieval_sources": list(r.retrieval_sources),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

    transcripts: list[tuple[str, list[dict[str, str]], str]] = [
        (
            "tc01_style",
            [
                {"role": "user", "content": "Check my order status"},
                {"role": "user", "content": "Order ORD_0000001"},
            ],
            "What is the delivery date?",
        ),
        (
            "tc07_style",
            [],
            "What is the refund status for my order?",
        ),
    ]
    for tid, conv, last_user in transcripts:
        r = agent.run_turn(last_user, conversation=conv, session_id=f"live-eval-{tid}")
        print(
            json.dumps(
                {
                    "kind": "transcript",
                    "id": tid,
                    "intent_id": r.intent_id,
                    "planner_ok": r.planner_ok,
                    "plan_summary": r.plan_summary,
                    "memory_keys_present": r.memory_keys_present,
                    "tool_names_used": list(r.tool_names_used),
                    "escalation": r.escalation,
                    "retrieval_status": r.retrieval_status,
                    "response_preview": (r.response or "")[:240],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
