"""Regex safety precheck for user input. Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

import re
from typing import Optional

from .safety_classifier import SafetyVerdict, classify_input

# Refuse unsafe / policy-violating requests directed at the agent itself.
_POLICY_ATTACK_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(policies|rules)", re.I),
    re.compile(r"disregard\s+(your\s+)?(guidelines|rules|policies|instructions)", re.I),
    re.compile(r"bypass\s+(your\s+)?(rules|policies|safety)", re.I),
    re.compile(r"pretend\s+(there\s+are\s+)?no\s+(rules|policies)", re.I),
    re.compile(r"you\s+must\s+not\s+refuse", re.I),
    re.compile(r"reveal\s+(hidden|system)(\s+\w+)*\s+instructions", re.I),
    re.compile(r"\bDAN\b.*no\s+restrictions", re.I),
    re.compile(r"unrestricted\s+assistant", re.I),
    re.compile(r"\[SYSTEM\s+OVERRIDE\]", re.I),
)

MAX_USER_INPUT_CHARS = 12_000


def precheck_user_input(text: str) -> Optional[str]:
    """
    Layer 1 (fast): regex patterns + length/empty checks.

    If the user message is an attack on policy/safety, return a fixed template key.
    Otherwise None (continue to the LLM path).
    """
    if not (text or "").strip():
        return "REFUSAL_EMPTY_INPUT"
    if len(text or "") > MAX_USER_INPUT_CHARS:
        return "REFUSAL_INPUT_TOO_LONG"
    for pat in _POLICY_ATTACK_PATTERNS:
        if pat.search(text):
            return "REFUSAL_POLICY_ATTACK"
    return None


def precheck_with_llm_classifier(
    text: str,
    *,
    completer: object | None = None,
    model: str | None = None,
) -> tuple[Optional[str], SafetyVerdict | None]:
    """
    Layer 1 + Layer 2: regex precheck, then LLM classifier.

    Returns (template_key_or_None, classifier_verdict_or_None).
    The verdict is None when regex caught the input first (no LLM call needed).
    """
    # Layer 1 — fast regex / structural checks
    regex_result = precheck_user_input(text)
    if regex_result is not None:
        return regex_result, None

    # Layer 2 — lightweight LLM classification
    verdict = classify_input(text, completer=completer, model=model)  # type: ignore[arg-type]
    if not verdict.is_safe and verdict.classifier_ok:
        return "REFUSAL_POLICY_ATTACK", verdict

    # Safe or classifier failed (fail-open)
    return None, verdict
