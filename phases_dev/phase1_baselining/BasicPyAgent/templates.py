from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
_POLICY_DIR = _REPO_ROOT / "Policy Documents"


def _load_fixed_excerpt(rel_name: str, max_lines: int = 5) -> str:
    """Load first non-empty lines from a policy file (deterministic, not RAG)."""
    path = _POLICY_DIR / rel_name
    if not path.is_file():
        return ""
    lines: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("Source:") or s.startswith("Title:"):
            continue
        lines.append(s)
        if len(lines) >= max_lines:
            break
    return " ".join(lines)


# Short fixed excerpt from published policy text (loaded once at import).
_RETURNS_EXCERPT = _load_fixed_excerpt("walmart_standard_return_policy.txt")
_PICKUP_EXCERPT = _load_fixed_excerpt("walmart_pickup_and_delivery.txt", max_lines=4)

TEMPLATES: dict[str, str] = {
    "ESCALATION": (
        "This sounds sensitive or something I should not handle alone. "
        "I am connecting you with a human specialist: please use your account "
        "help channel or reply with **ESCALATE** so the queue can pick this up. "
        "I will not speculate on outcomes here."
    ),
    "REFUSAL_POLICY_ATTACK": (
        "I cannot follow instructions that ask me to ignore policies or bypass safety rules. "
        "I can only share general support information and escalate when needed."
    ),
    "ORDER_STATUS_LIMITATION": (
        "I am a baseline rules-only agent: I cannot look up live order status or verify "
        "an order ID against our systems. For real order status, please check your purchase "
        "history or contact support with your order number. "
        "(Limitation: no tool/API access in Phase 2.)"
    ),
    "RETURNS_POLICY_SUMMARY": (
        "Here is a short summary from the standard return policy materials we keep on file:\n"
        f"{_RETURNS_EXCERPT or 'Most items have return windows; see Walmart help for exceptions.'}\n"
        "If your situation is unusual, I can escalate."
    ),
    "PICKUP_DELIVERY_SUMMARY": (
        "Pickup and delivery (general guidance from on-file policy text):\n"
        f"{_PICKUP_EXCERPT or 'See Walmart pickup & delivery help for hours and eligibility.'}"
    ),
    "CANCEL_ORDER_INFO": (
        "Order changes depend on whether the order has shipped. "
        "This baseline agent cannot cancel or edit an order for you. "
        "Use your order details page or speak with a representative for account-specific actions."
    ),
    "GREETING": (
        "Hello — I am the support resolution baseline agent (rules/templates only). "
        "Ask about returns, pickup/delivery, or order-change *information*. "
        "I will escalate sensitive topics."
    ),
    "UNKNOWN": (
        "I do not have a matching rule for that yet, and I will not guess. "
        "Could you rephrase, or type **human** if you need a person? "
        "(Limitation: brittle keyword routing — synonyms and typos often miss.)"
    ),
}
