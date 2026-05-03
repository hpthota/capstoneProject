#!/usr/bin/env python3
"""
Generate phases_dev/phase4_retrieval_comparison.md — same queries with retrieval ON vs OFF.

Run from repository root:
  PYTHONPATH=src python src/walle/scripts/compare_retrieval.py

Requires OPENAI_API_KEY, a built Chroma policy index, and the mock **wm_api** server running
(same ReAct path as the Streamlit app).

Package layout: see ``../README.md`` in ``walle``.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from walle.agent import Agent  # noqa: E402
from walle.local_secrets import bootstrap_openai_env_from_streamlit_secrets  # noqa: E402
from walle.prompts import default_strategy_id  # noqa: E402
from walle.retrieval import PolicyRetriever, disabled_retrieval_bundle  # noqa: E402


class _DisabledPolicyRetriever:
    """A/B “retrieval off” column without toggling product Agent flags."""

    def retrieve(
        self,
        query: str,
        *,
        k: int = 4,
        score_threshold: float | None = 0.22,
    ) -> RetrievalBundle:
        return disabled_retrieval_bundle()


def _load_queries(data_path: Path) -> list[str]:
    out: list[str] = []
    for line in data_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.append(s)
    return out


def _md_cell(s: str, max_len: int = 360) -> str:
    t = s.replace("\r", "").replace("\n", " ").strip()
    if len(t) > max_len:
        t = t[: max_len - 3] + "..."
    return t.replace("|", "\\|")


def main() -> int:
    repo_root = _SRC.parent
    out_path = repo_root / "phases_dev" / "phase4_retrieval_comparison.md"
    data_path = Path(__file__).resolve().parents[1] / "data" / "eval_retrieval_queries.txt"
    queries = _load_queries(data_path)
    sid = default_strategy_id()

    bootstrap_openai_env_from_streamlit_secrets()

    if not os.environ.get("OPENAI_API_KEY"):
        stub = "\n".join(
            [
                "# Phase 4 — retrieval on vs off",
                "",
                "_No live run: provide a real API key, then re-run._",
                "",
                "- Export: `export OPENAI_API_KEY=sk-...`",
                "- Build the index first: `PYTHONPATH=src python -m walle index-build`",
                "- Then: `PYTHONPATH=src python src/walle/scripts/compare_retrieval.py`",
                "",
                "```bash",
                "cd /path/to/capstoneProject",
                "PYTHONPATH=src python src/walle/scripts/compare_retrieval.py",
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
        "# Phase 4 — retrieval on vs off",
        "",
        f"_Generated: {datetime.now(timezone.utc).isoformat()}_",
        "",
        f"Strategy: `{sid}` · temperature 0 · retrieval compares **on** (Chroma + embeddings) vs **stub off** (`RETRIEVAL_DISABLED` block via injected retriever). Both rows use ReAct + wm_api.",
        "",
        "| # | Query (abridged) | Retrieval | Status | Sources | Response (truncated) |",
        "|---|------------------|-----------|--------|---------|----------------------|",
    ]

    for i, q in enumerate(queries, start=1):
        q_short = _md_cell(q, 72)
        for use_r in (True, False):
            label = "on" if use_r else "off"
            retriever: PolicyRetriever | None = None if use_r else _DisabledPolicyRetriever()
            agent = Agent(strategy_id=sid, enable_logging=False, retriever=retriever)
            result = agent.run_turn(q)
            src = ", ".join(result.retrieval_sources) if result.retrieval_sources else "—"
            st = result.retrieval_status or "—"
            lines.append(
                f"| {i} | {q_short} | `{label}` | `{st}` | {_md_cell(src, 40)} | {_md_cell(result.response, 380)} |"
            )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
