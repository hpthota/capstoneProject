#!/usr/bin/env python3
"""
Generate phases_dev/phase3_prompt_comparison.md — grid of eval_prompts × prompt strategies.

Run from repository root (recommended):
  PYTHONPATH=src python src/walle/scripts/compare_prompts.py

Requires OPENAI_API_KEY (and optional OPENAI_MODEL). Uses one-shot chat + mandatory policy RAG
(same retrieval path as the product) without wm_api / ReAct so prompt differences stay visible.

Package layout: see ``../README.md`` in ``walle``.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# Ensure `import walle` works when executed as a file path.
_SRC = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from walle.llm_client import OpenAIChatClient  # noqa: E402
from walle.local_secrets import bootstrap_openai_env_from_streamlit_secrets  # noqa: E402
from walle.prompts import all_strategies, strategy_by_id  # noqa: E402
from walle.retrieval import LangChainPolicyRetriever  # noqa: E402


def _load_queries(data_path: Path) -> list[str]:
    out: list[str] = []
    for line in data_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.append(s)
    return out


def _md_cell(s: str, max_len: int = 320) -> str:
    t = s.replace("\r", "").replace("\n", " ").strip()
    if len(t) > max_len:
        t = t[: max_len - 3] + "..."
    return t.replace("|", "\\|")


def _one_shot(strategy_id: str, user_q: str) -> str:
    strat = strategy_by_id(strategy_id)
    bundle = LangChainPolicyRetriever().retrieve(user_q, k=4, score_threshold=0.22)
    messages = [
        {"role": "system", "content": strat.system_prompt + "\n\n" + bundle.context_block},
        {"role": "user", "content": user_q},
    ]
    return OpenAIChatClient().complete(messages=messages, temperature=0.0)


def main() -> int:
    repo_root = _SRC.parent
    out_path = repo_root / "phases_dev" / "phase3_prompt_comparison.md"
    data_path = Path(__file__).resolve().parents[1] / "data" / "eval_prompts.txt"
    queries = _load_queries(data_path)
    strategies = [s.strategy_id for s in all_strategies()]

    bootstrap_openai_env_from_streamlit_secrets()

    if not os.environ.get("OPENAI_API_KEY"):
        stub = "\n".join(
            [
                "# Phase 3 — prompt strategy comparison",
                "",
                "_No live run: provide a real API key, then re-run._",
                "",
                "- Export: `export OPENAI_API_KEY=sk-...`",
                "- Or edit `.streamlit/secrets.toml` and replace the `sk-...` placeholder (the compare script reads the same file).",
                "",
                "```bash",
                "cd /path/to/capstoneProject",
                "PYTHONPATH=src python src/walle/scripts/compare_prompts.py",
                "```",
                "",
                f"_Stub written: {datetime.now(timezone.utc).isoformat()}_",
                "",
            ]
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(stub, encoding="utf-8")
        print(f"No OPENAI_API_KEY — wrote stub to {out_path}")
        return 0

    lines: list[str] = [
        "# Phase 3 — prompt strategy comparison",
        "",
        f"_Generated: {datetime.now(timezone.utc).isoformat()}_",
        "",
        "Each cell is the assistant reply (truncated) for one `(query, strategy)` pair at temperature 0. "
        "Mandatory policy RAG (Chroma) is applied before the completion (no wm_api / ReAct in this script).",
        "",
        "| # | Query (abridged) | Strategy | Response |",
        "|---|------------------|----------|----------|",
    ]

    for i, q in enumerate(queries, start=1):
        q_short = _md_cell(q, 80)
        for sid in strategies:
            reply = _one_shot(sid, q)
            lines.append(
                f"| {i} | {q_short} | `{sid}` | {_md_cell(reply, 400)} |"
            )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
