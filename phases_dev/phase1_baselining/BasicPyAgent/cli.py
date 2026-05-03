from __future__ import annotations

import argparse
from pathlib import Path

from .agent import Agent


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Phase 2 baseline support agent (rules/templates, no LLM).",
    )
    p.add_argument(
        "--prompt",
        type=str,
        default=None,
        help="Single user message, print reply, then exit.",
    )
    p.add_argument(
        "--log-path",
        type=Path,
        default=None,
        help="JSONL log file (default: BasicPyAgent/logs/interactions.jsonl).",
    )
    p.add_argument(
        "--no-log",
        action="store_true",
        help="Disable interaction logging.",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    agent = Agent(log_path=args.log_path, enable_logging=not args.no_log)

    if args.prompt is not None:
        r = agent.run_turn(args.prompt)
        print(r.response)
        return 0

    print("BasicPyAgent REPL — empty line exits. Ctrl-D EOF exits.")
    while True:
        try:
            line = input("you> ").strip()
        except EOFError:
            print()
            break
        if not line:
            break
        r = agent.run_turn(line)
        print(f"agent> {r.response}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
