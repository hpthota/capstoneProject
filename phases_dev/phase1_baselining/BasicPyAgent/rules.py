from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class RuleMatch:
    intent_id: str
    template_key: str


_ESCALATION = re.compile(
    r"\b(human|agent|representative|supervisor|manager|chargeback|lawyer|"
    r"lawsuit|sue|legal\s+action|speak\s+to\s+someone)\b",
    re.I,
)
_ORDER_ID = re.compile(r"\bORD[_-]?[A-Z0-9]+\b", re.I)
_ORDER_STATUS_WORDS = re.compile(
    r"\b(order\s+status|status\s+of\s+(my\s+)?order|track\s+(my\s+)?order|where\s+is\s+my\s+package)\b",
    re.I,
)
_RETURNS = re.compile(r"\b(return|refund|exchange|replacement)\b", re.I)
_PICKUP = re.compile(
    r"\b(pickup|pick\s*up|delivery|shipping|spark|driver|time\s+window)\b",
    re.I,
)
_CANCEL_EDIT = re.compile(r"\b(cancel|edit|change)\b.*\b(order)\b|\b(order)\b.*\b(cancel|edit|change)\b", re.I)
_GREETING = re.compile(r"^\s*(hi|hello|hey|good\s+(morning|afternoon|evening))\b", re.I)


def match_intent(normalized: str) -> RuleMatch:
    """
    Deterministic first-match-wins routing (baseline).
    """
    text = normalized.strip()
    if not text:
        return RuleMatch("EMPTY", "UNKNOWN")

    if _ESCALATION.search(text):
        return RuleMatch("ESCALATION", "ESCALATION")

    if _ORDER_ID.search(text) or _ORDER_STATUS_WORDS.search(text):
        return RuleMatch("ORDER_STATUS", "ORDER_STATUS_LIMITATION")

    if _RETURNS.search(text):
        return RuleMatch("RETURNS", "RETURNS_POLICY_SUMMARY")

    if _PICKUP.search(text):
        return RuleMatch("PICKUP_DELIVERY", "PICKUP_DELIVERY_SUMMARY")

    if _CANCEL_EDIT.search(text):
        return RuleMatch("CANCEL_EDIT_INFO", "CANCEL_ORDER_INFO")

    if _GREETING.search(text):
        return RuleMatch("GREETING", "GREETING")

    return RuleMatch("UNKNOWN", "UNKNOWN")


def normalize_user_text(raw: str) -> str:
    return " ".join(raw.split())
