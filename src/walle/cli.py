"""Console CLI for WALLE (chat smoke, index-build). See ``README.md`` in this package."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agent import Agent
from .prompts import all_strategies, default_strategy_id
from .retrieval import build_index_main


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="WALLE — LLM customer support (OpenAI + mandatory policy RAG + ReAct + wm_api tools).",
    )
    p.add_argument(
        "--prompt",
        type=str,
        default=None,
        help="Single user message, print reply, then exit.",
    )
    p.add_argument(
        "--strategy",
        type=str,
        default=default_strategy_id(),
        help=f"Prompt strategy id (default: {default_strategy_id()}).",
    )
    p.add_argument(
        "--list-strategies",
        action="store_true",
        help="Print strategy ids and exit.",
    )
    p.add_argument(
        "--log-path",
        type=Path,
        default=None,
        help="JSONL log file (default: src/walle/logs/interactions.jsonl).",
    )
    p.add_argument(
        "--no-log",
        action="store_true",
        help="Disable interaction logging.",
    )
    p.add_argument(
        "--retriever-k",
        type=int,
        default=4,
        help="Top-k policy chunks (default: 4).",
    )
    p.add_argument(
        "--retrieval-threshold",
        type=float,
        default=0.22,
        help="Minimum relevance score (0–1) for a chunk to be used (default: 0.22).",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    from .local_secrets import load_repo_dotenv

    load_repo_dotenv()
    argv = argv if argv is not None else sys.argv[1:]
    if argv and argv[0] == "index-build":
        return build_index_main(argv[1:])

    args = _build_arg_parser().parse_args(argv)
    if args.list_strategies:
        for s in all_strategies():
            print(f"{s.strategy_id}\t{s.version_note}")
        return 0

    agent = Agent(
        strategy_id=args.strategy,
        log_path=args.log_path,
        enable_logging=not args.no_log,
        retriever_k=args.retriever_k,
        retrieval_score_threshold=args.retrieval_threshold,
    )

    if args.prompt is not None:
        r = agent.run_turn(args.prompt)
        print(r.response)
        return 0

    print("WALLE REPL — empty line exits. Ctrl-D EOF exits.")
    print("Requires OPENAI_API_KEY, built policy index (`python -m walle index-build`), and wm_api for tools.")
    history: list[dict[str, str]] = []
    while True:
        try:
            line = input("you> ").strip()
        except EOFError:
            print()
            break
        if not line:
            break
        r = agent.run_turn(line, conversation=history)
        print(f"walle> {r.response}\n")
        history.append({"role": "user", "content": line})
        history.append({"role": "assistant", "content": r.response})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
