"""Test doubles for LangChain ReAct / AgentExecutor (no live OpenAI or wm_api)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any


class StubPlannerCompleter:
    """Valid planner JSON for offline Agent tests."""

    def complete(self, *, messages, model, temperature):
        return (
            '{"subgoals": ["Answer"], "info_needed": [], "suggested_tools": [], "notes": "stub"}'
        )


class SteppingPlannerCompleter:
    """Returns successive planner JSON strings (last entry repeats if the list is exhausted)."""

    def __init__(self, payloads: Sequence[str]) -> None:
        self._payloads = list(payloads)
        self._i = 0

    def complete(self, *, messages, model, temperature) -> str:
        if not self._payloads:
            return '{"subgoals": [], "info_needed": [], "suggested_tools": [], "notes": "empty"}'
        idx = min(self._i, len(self._payloads) - 1)
        out = self._payloads[idx]
        self._i += 1
        return out


class FakeAgentExecutor:
    """Minimal stand-in for ``AgentExecutor`` with ``invoke`` returning a fixed or per-call payload."""

    def __init__(
        self,
        *,
        output: str = "SYNTHETIC_REPLY",
        intermediate_steps: list[tuple[Any, str]] | None = None,
        capture_payload: dict[str, str] | None = None,
        invoke_sequence: list[dict[str, Any]] | None = None,
        invoke_fn: Callable[[int, dict[str, str]], dict[str, Any]] | None = None,
    ) -> None:
        self._output = output
        self._steps = intermediate_steps or []
        self._capture_payload = capture_payload
        self._invoke_sequence = invoke_sequence
        self._invoke_fn = invoke_fn
        self._call_idx = 0
        self.last_invoke_config: Any = None
        self.invoke_count = 0

    def invoke(self, payload: dict[str, str], config: Any = None) -> dict[str, Any]:
        self.invoke_count += 1
        self.last_invoke_config = config
        if self._capture_payload is not None:
            self._capture_payload.clear()
            self._capture_payload.update(payload)
        if self._invoke_fn is not None:
            result = self._invoke_fn(self._call_idx, payload)
            self._call_idx += 1
            return result
        if self._invoke_sequence is not None:
            if not self._invoke_sequence:
                return {"output": self._output, "intermediate_steps": list(self._steps)}
            idx = min(self._call_idx, len(self._invoke_sequence) - 1)
            result = dict(self._invoke_sequence[idx])
            self._call_idx += 1
            return result
        return {"output": self._output, "intermediate_steps": list(self._steps)}
