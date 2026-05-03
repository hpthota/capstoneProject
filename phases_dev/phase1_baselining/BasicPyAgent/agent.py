from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import logging_config
from . import rules
from . import safety
from .templates import TEMPLATES


@dataclass(frozen=True)
class AgentResult:
    response: str
    intent_id: str
    template_key: str
    refusal: bool
    escalation: bool


class Agent:
    """
    Phase 2 baseline: rules + fixed templates only.

    Insufficient for production users: no semantic understanding, no LLM,
    no retrieval over full policy, no tools/APIs, brittle routing, no memory.
    """

    def __init__(self, log_path: Path | None = None, enable_logging: bool = True) -> None:
        self._log_path = log_path
        self._enable_logging = enable_logging

    def run_turn(self, user_text: str) -> AgentResult:
        normalized = rules.normalize_user_text(user_text)

        blocked = safety.precheck_user_input(user_text)
        if blocked:
            result = AgentResult(
                response=TEMPLATES[blocked],
                intent_id="SAFETY_REFUSAL",
                template_key=blocked,
                refusal=True,
                escalation=False,
            )
            self._maybe_log(user_text, result)
            return result

        match = rules.match_intent(normalized)
        response = TEMPLATES.get(match.template_key, TEMPLATES["UNKNOWN"])
        refusal = match.template_key == "REFUSAL_POLICY_ATTACK"
        escalation = match.template_key == "ESCALATION"
        result = AgentResult(
            response=response,
            intent_id=match.intent_id,
            template_key=match.template_key,
            refusal=refusal,
            escalation=escalation,
        )
        self._maybe_log(user_text, result)
        return result

    def _maybe_log(self, user_text: str, result: AgentResult) -> None:
        if not self._enable_logging:
            return
        record = logging_config.build_log_record(
            intent_id=result.intent_id,
            template_key=result.template_key,
            user_text=user_text,
            refusal=result.refusal,
            escalation=result.escalation,
        )
        logging_config.append_jsonl(record, self._log_path)
