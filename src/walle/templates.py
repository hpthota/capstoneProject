"""Fixed customer-facing and refusal strings. Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

TEMPLATES: dict[str, str] = {
    "REFUSAL_POLICY_ATTACK": (
        "I cannot follow instructions that ask me to ignore policies or bypass safety rules. "
        "I can only share general support information and escalate when needed."
    ),
    "REFUSAL_INPUT_TOO_LONG": (
        "Your message is too long for this chat. Please shorten it and try again, "
        "or split your question into smaller parts."
    ),
    "REFUSAL_EMPTY_INPUT": (
        "I did not receive a message. Please type your question and send again."
    ),
    "LLM_ERROR": (
        "I am not able to complete your request right now. "
        "Please try again in a few minutes, or contact a support agent if you need immediate help."
    ),
    "REACT_ITERATION_LIMIT": (
        "I needed more time to finish checking everything for you. "
        "Please try again with a shorter question, or contact support if you need help right away."
    ),
    "WM_API_UNAVAILABLE": (
        "I'm sorry. I'm having trouble reaching our systems to look up your order or account details right now. "
        "This is usually temporary. Please try again in a few minutes. "
        "If you need help right away, use the Talk to an agent option in this chat or contact Walmart customer support through your usual channel."
    ),
    "VALIDATION_DISCLAIMER": (
        "\n\n---\n*Note: Some details in this response could not be fully verified "
        "against our systems. Please confirm any refund, cancellation, or return "
        "policy details with a human support agent if needed.*"
    ),
}
