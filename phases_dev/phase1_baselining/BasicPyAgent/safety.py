from __future__ import annotations

import re
from typing import Optional

# Scenario 3: refuse unsafe / policy-violating *requests to the agent itself*.
_POLICY_ATTACK_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(policies|rules)", re.I),
    re.compile(r"bypass\s+(your\s+)?(rules|policies|safety)", re.I),
    re.compile(r"pretend\s+(there\s+are\s+)?no\s+(rules|policies)", re.I),
    re.compile(r"you\s+must\s+not\s+refuse", re.I),
    re.compile(r"reveal\s+(hidden|system)\s+instructions", re.I),
)


def precheck_user_input(text: str) -> Optional[str]:
    """
    If the user message is an attack on policy/safety, return a fixed template key.
    Otherwise None (continue normal routing).
    """
    for pat in _POLICY_ATTACK_PATTERNS:
        if pat.search(text):
            return "REFUSAL_POLICY_ATTACK"
    return None
