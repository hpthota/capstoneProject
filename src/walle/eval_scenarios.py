"""Load structured evaluation scenarios for offline and optional live harnesses."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_DATA = Path(__file__).resolve().parent / "data" / "eval_scenarios.yaml"


def eval_scenarios_yaml_path() -> Path:
    return _DATA


def load_eval_scenarios() -> list[dict[str, Any]]:
    """Return scenario dicts from ``eval_scenarios.yaml`` (``scenarios`` list)."""
    raw = yaml.safe_load(_DATA.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or "scenarios" not in raw:
        raise ValueError("eval_scenarios.yaml must contain a top-level 'scenarios' list")
    scenarios = raw["scenarios"]
    if not isinstance(scenarios, list):
        raise ValueError("'scenarios' must be a list")
    return [s for s in scenarios if isinstance(s, dict)]
