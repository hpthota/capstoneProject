"""
Phase 9 — deterministic output validation (no LLM).

Checks the assistant's final response text against tool observations to catch
the most damaging hallucination classes:
  1. "refund processed / cancelled" claims when no tool confirmed it.
  2. Fabricated tracking numbers not present in any tool observation.
  3. Invented return windows / refund timelines when retrieval status is not OK.
  4. Dollar amounts in the response that don't appear in tool observations.

Each check returns a list of ``ValidationFlag`` objects.  The caller decides
policy (log-only, append a disclaimer, or replace the response).

See ``README.md`` in this package for pipeline placement and links to other modules.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Sequence

# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ValidationFlag:
    """One detected inconsistency between response text and tool evidence."""

    code: str  # machine-readable tag, e.g. "UNCONFIRMED_REFUND"
    severity: str  # "high" | "medium" | "low"
    detail: str  # human-readable explanation for logs


@dataclass(frozen=True)
class ValidationResult:
    """Aggregated validation outcome for one turn."""

    flags: tuple[ValidationFlag, ...]
    passed: bool  # True when no high-severity flags
    disclaimer_needed: bool  # True when medium+ flags exist

    def summary(self, *, max_len: int = 500) -> str:
        if not self.flags:
            return "output_validation: PASS (no flags)"
        parts = [f"[{f.severity}] {f.code}: {f.detail}" for f in self.flags]
        text = "output_validation: " + "; ".join(parts)
        return text[:max_len]


# ---------------------------------------------------------------------------
# Regex patterns for claim detection
# ---------------------------------------------------------------------------

_REFUND_CLAIM_RE = re.compile(
    r"\b(refund\s+(has\s+been\s+)?(processed|issued|completed|approved|initiated)|"
    r"(your|the)\s+refund\s+is\s+(on\s+its\s+way|confirmed)|"
    r"(cancel+ed|cancel+ation)\s+(has\s+been\s+)?(processed|completed|confirmed|approved))\b",
    re.IGNORECASE,
)

_TRACKING_RE = re.compile(
    r"\b(1Z[A-Z0-9]{16,18}|"  # UPS
    r"\d{12,22}|"  # USPS / FedEx numeric
    r"[A-Z]{2}\d{9}[A-Z]{2}|"  # International
    r"TRK[-_]?[A-Z0-9]{6,20})\b",  # Demo tracking
    re.IGNORECASE,
)

_DOLLAR_RE = re.compile(r"\$\s*(\d{1,7}(?:\.\d{1,2})?)")

_RETURN_WINDOW_RE = re.compile(
    r"\b(\d{1,3})\s*[-]?\s*(day|business\s+day|week|hour)s?\s+"
    r"(return\s+window|return\s+period|to\s+return|refund\s+window|for\s+returns?)\b",
    re.IGNORECASE,
)

_REFUND_TIMELINE_RE = re.compile(
    r"\b(refund|credit)\s+(will\s+)?(take|within|in)\s+\d",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _flatten_tool_text(steps: Sequence[tuple[Any, str]] | None) -> str:
    """Concatenate all tool observation strings into one searchable blob."""
    if not steps:
        return ""
    parts: list[str] = []
    for _, obs in steps:
        s = obs if isinstance(obs, str) else str(obs)
        parts.append(s)
    return "\n".join(parts)


def _extract_tool_dollar_amounts(tool_blob: str) -> set[str]:
    """All dollar amounts mentioned in tool observations."""
    return {m.group(1) for m in _DOLLAR_RE.finditer(tool_blob)}


def _extract_tool_tracking_ids(tool_blob: str) -> set[str]:
    """All potential tracking numbers from tool observations."""
    return {m.group(0).upper() for m in _TRACKING_RE.finditer(tool_blob)}


def _any_tool_confirmed_refund(steps: Sequence[tuple[Any, str]] | None) -> bool:
    """True if any tool observation contains explicit refund / cancellation confirmation."""
    import json

    for _, obs in steps or []:
        s = obs if isinstance(obs, str) else str(obs)
        try:
            data = json.loads(s)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(data, dict):
            continue
        status = str(data.get("status", "")).lower()
        if status in ("refunded", "cancelled", "canceled", "refund_issued"):
            return True
        # Check nested items
        for item in data.get("items", []):
            if isinstance(item, dict):
                ist = str(item.get("status", "")).lower()
                if ist in ("refunded", "cancelled", "canceled", "refund_issued"):
                    return True
    return False


def _any_tool_confirmed_cancellation(steps: Sequence[tuple[Any, str]] | None) -> bool:
    """True if any tool observation shows a cancelled / cancellation-confirmed state."""
    import json

    for _, obs in steps or []:
        s = obs if isinstance(obs, str) else str(obs)
        try:
            data = json.loads(s)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(data, dict):
            continue
        status = str(data.get("status", "")).lower()
        if status in ("cancelled", "canceled", "cancellation_confirmed"):
            return True
    return False


# ---------------------------------------------------------------------------
# Core validator
# ---------------------------------------------------------------------------


def validate_output(
    response_text: str,
    *,
    intermediate_steps: Sequence[tuple[Any, str]] | None = None,
    support_case_id: str | None = None,
    return_id_created: str | None = None,
    retrieval_status: str | None = None,
) -> ValidationResult:
    """
    Run all deterministic checks against the assistant's response.

    Parameters
    ----------
    response_text : str
        The final customer-facing text.
    intermediate_steps : list of (AgentAction, observation_str)
        Tool call trace from the ReAct agent + programmatic sync.
    support_case_id : str or None
        Non-None if ``create_support_case`` succeeded this turn.
    return_id_created : str or None
        Non-None if ``create_return_request`` succeeded this turn.
    retrieval_status : str or None
        RAG retrieval status ("ok", "no_relevant_policy", etc.).
    """
    flags: list[ValidationFlag] = []
    text = (response_text or "").strip()
    if not text:
        return ValidationResult(flags=(), passed=True, disclaimer_needed=False)

    tool_blob = _flatten_tool_text(intermediate_steps)

    # ------------------------------------------------------------------
    # Check 1: Unconfirmed refund / cancellation claims
    # ------------------------------------------------------------------
    if _REFUND_CLAIM_RE.search(text):
        refund_confirmed = _any_tool_confirmed_refund(intermediate_steps)
        cancel_confirmed = _any_tool_confirmed_cancellation(intermediate_steps)
        has_ticket = bool(support_case_id)
        if not refund_confirmed and not cancel_confirmed and not has_ticket:
            flags.append(
                ValidationFlag(
                    code="UNCONFIRMED_REFUND_OR_CANCEL",
                    severity="high",
                    detail=(
                        "Response claims refund/cancellation processed but no tool "
                        "observation confirms it and no support case was created."
                    ),
                )
            )

    # ------------------------------------------------------------------
    # Check 2: Tracking numbers not in tool observations
    # ------------------------------------------------------------------
    response_tracking = {m.group(0).upper() for m in _TRACKING_RE.finditer(text)}
    if response_tracking:
        tool_tracking = _extract_tool_tracking_ids(tool_blob)
        fabricated = response_tracking - tool_tracking
        # Filter out short numeric strings that may be order quantities / prices
        fabricated = {t for t in fabricated if len(t) >= 10 or not t.isdigit()}
        if fabricated:
            flags.append(
                ValidationFlag(
                    code="FABRICATED_TRACKING_NUMBER",
                    severity="high",
                    detail=f"Tracking IDs in response not found in tool data: {sorted(fabricated)[:3]}",
                )
            )

    # ------------------------------------------------------------------
    # Check 3: Dollar amounts not in tool observations
    # ------------------------------------------------------------------
    response_dollars = {m.group(1) for m in _DOLLAR_RE.finditer(text)}
    if response_dollars:
        tool_dollars = _extract_tool_dollar_amounts(tool_blob)
        fabricated_dollars = response_dollars - tool_dollars
        if fabricated_dollars:
            flags.append(
                ValidationFlag(
                    code="UNVERIFIED_DOLLAR_AMOUNT",
                    severity="medium",
                    detail=f"Dollar amounts in response not found in tool data: ${', $'.join(sorted(fabricated_dollars)[:3])}",
                )
            )

    # ------------------------------------------------------------------
    # Check 4: Return window / refund timeline when no policy retrieved
    # ------------------------------------------------------------------
    policy_available = retrieval_status in ("ok", None)
    if not policy_available:
        if _RETURN_WINDOW_RE.search(text):
            flags.append(
                ValidationFlag(
                    code="UNGROUNDED_RETURN_WINDOW",
                    severity="high",
                    detail=(
                        f"Response cites a return window but retrieval_status={retrieval_status!r} "
                        "(no policy context available to support the claim)."
                    ),
                )
            )
        if _REFUND_TIMELINE_RE.search(text):
            flags.append(
                ValidationFlag(
                    code="UNGROUNDED_REFUND_TIMELINE",
                    severity="medium",
                    detail=(
                        f"Response cites a refund timeline but retrieval_status={retrieval_status!r} "
                        "(no policy context available to support the claim)."
                    ),
                )
            )

    # ------------------------------------------------------------------
    # Aggregate
    # ------------------------------------------------------------------
    high_flags = [f for f in flags if f.severity == "high"]
    medium_plus = [f for f in flags if f.severity in ("high", "medium")]
    return ValidationResult(
        flags=tuple(flags),
        passed=len(high_flags) == 0,
        disclaimer_needed=len(medium_plus) > 0,
    )


# ---------------------------------------------------------------------------
# Disclaimer text (appended when disclaimer_needed and not passed)
# ---------------------------------------------------------------------------

VALIDATION_DISCLAIMER = (
    "\n\n---\n*Note: Some details in this response could not be fully verified "
    "against our systems. Please confirm any refund, cancellation, or return "
    "policy details with a human support agent if needed.*"
)
