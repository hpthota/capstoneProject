"""Phase 6 — explicit planner JSON pass before ReAct. Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Protocol

from .llm_client import OpenAIChatClient


class PlannerCompleter(Protocol):
    def complete(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
    ) -> str: ...


@dataclass(frozen=True)
class PlanResult:
    subgoals: tuple[str, ...]
    info_needed: tuple[str, ...]
    suggested_tools: tuple[str, ...]
    notes: str
    raw_ok: bool

    def to_plan_block(self, *, max_chars: int = 1200) -> str:
        lines = [
            "## Plan (structured)",
            f"- Subgoals: {list(self.subgoals) if self.subgoals else ['(none)']}",
            f"- Info still needed: {list(self.info_needed) if self.info_needed else ['(none)']}",
            f"- Suggested tools (hints only): {list(self.suggested_tools) if self.suggested_tools else ['(none)']}",
        ]
        if self.notes:
            lines.append(f"- Notes: {self.notes}")
        text = "\n".join(lines)
        if len(text) > max_chars:
            return text[:max_chars] + "…"
        return text


_FALLBACK = PlanResult(
    subgoals=(),
    info_needed=(),
    suggested_tools=(),
    notes="Planner unavailable; follow system rules and tools.",
    raw_ok=False,
)

_JSON_FENCE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def _extract_json_object(text: str) -> dict[str, Any] | None:
    s = (text or "").strip()
    if not s:
        return None
    m = _JSON_FENCE.search(s)
    if m:
        s = m.group(1).strip()
    try:
        data = json.loads(s)
    except json.JSONDecodeError:
        # Try first {...} substring
        start = s.find("{")
        end = s.rfind("}")
        if start >= 0 and end > start:
            try:
                data = json.loads(s[start : end + 1])
            except json.JSONDecodeError:
                return None
        else:
            return None
    return data if isinstance(data, dict) else None


def _as_str_tuple(v: Any, *, max_items: int = 8, max_len: int = 120) -> tuple[str, ...]:
    if v is None:
        return ()
    if isinstance(v, str):
        s = v.strip()[:max_len]
        return (s,) if s else ()
    if isinstance(v, list):
        out: list[str] = []
        for x in v[:max_items]:
            if isinstance(x, str) and x.strip():
                out.append(x.strip()[:max_len])
        return tuple(out)
    return ()


def parse_plan_json(text: str) -> PlanResult | None:
    data = _extract_json_object(text)
    if not data:
        return None
    subgoals = _as_str_tuple(data.get("subgoals"))
    info_needed = _as_str_tuple(data.get("info_needed"))
    suggested = _as_str_tuple(data.get("suggested_tools"))
    notes = data.get("notes")
    notes_s = (str(notes).strip()[:400] if notes is not None else "") or ""
    return PlanResult(
        subgoals=subgoals,
        info_needed=info_needed,
        suggested_tools=suggested,
        notes=notes_s,
        raw_ok=True,
    )


_PLANNER_SYSTEM = """You are a planning component for WALLE (Walmart-style customer support demo).
Output a single JSON object ONLY, no markdown outside JSON. Schema:
{
  "subgoals": ["string", ...],
  "info_needed": ["string", ...],
  "suggested_tools": ["string", ...],
  "notes": "string"
}
Rules:
- subgoals: 1–5 short steps (what to verify or do), not the final customer reply.
- info_needed: explicit gaps (e.g. missing order id) if any.
- suggested_tools: optional hints from this fixed set only when relevant: get_order, list_orders_for_customer, list_order_shipments, get_shipment_detail, get_product, list_products, list_returns_for_order, get_return, create_return_request, create_support_case, get_support_case — exact names only.
- notes: one short sentence; no PII, no invented order facts.
"""


def run_planner(
    *,
    user_text: str,
    memory_block: str,
    chat_tail: str,
    completer: PlannerCompleter | None = None,
    model: str | None = None,
) -> PlanResult:
    """One LLM call; on failure returns safe fallback."""
    c = completer or OpenAIChatClient()
    human = (
        f"Customer message (current turn):\n{user_text.strip()}\n\n"
        f"Context (memory block):\n{memory_block.strip() or '(empty)'}\n\n"
        f"Recent dialogue (may be truncated):\n{chat_tail.strip() or '(none)'}\n"
    )
    messages = [
        {"role": "system", "content": _PLANNER_SYSTEM},
        {"role": "user", "content": human},
    ]
    try:
        raw = c.complete(messages=messages, model=model, temperature=0.0)
    except Exception:
        return _FALLBACK
    parsed = parse_plan_json(raw)
    if parsed is None:
        return _FALLBACK
    return parsed


def plan_summary_for_log(plan: PlanResult, *, max_len: int = 200) -> str:
    """Compact, low-PII-risk summary for JSONL (no full user echo)."""
    parts = [
        f"goals={len(plan.subgoals)}",
        f"need={len(plan.info_needed)}",
        f"tools={len(plan.suggested_tools)}",
        f"ok={plan.raw_ok}",
    ]
    s = "|".join(parts)
    return s[:max_len]
