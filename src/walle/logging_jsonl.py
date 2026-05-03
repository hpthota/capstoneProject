"""JSONL turn logging and log record builders. Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

_LOG_DIR = Path(__file__).resolve().parent / "logs"
_DEFAULT_LOG = _LOG_DIR / "interactions.jsonl"
_MAX_LOG_BYTES = 5_000_000

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"\b(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}\b")
# Loose card / SSN patterns for log fingerprinting only (not cryptographic redaction).
_CARD = re.compile(r"\b(?:\d[ -]*?){13,19}\d\b")
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


def _strip_pii(text: str) -> str:
    s = _EMAIL.sub("[email]", text)
    s = _PHONE.sub("[phone]", s)
    s = _CARD.sub("[card]", s)
    s = _SSN.sub("[ssn]", s)
    return s


def user_fingerprint(text: str) -> dict[str, object]:
    """Safe summary for logs: length + short hash of lightly redacted text."""
    redacted = _strip_pii(text)
    h = hashlib.sha256(redacted.encode("utf-8", errors="replace")).hexdigest()
    return {"user_text_len": len(text), "user_text_sha256_12": h[:12]}


def append_jsonl(record: dict[str, object], log_path: Path | None = None) -> None:
    path = log_path or _DEFAULT_LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size >= _MAX_LOG_BYTES:
        rotated = path.with_suffix(".jsonl.1")
        if rotated.exists():
            try:
                rotated.unlink()
            except OSError:
                pass
        try:
            path.replace(rotated)
        except OSError:
            pass
    line = json.dumps(record, ensure_ascii=False) + "\n"
    with path.open("a", encoding="utf-8") as f:
        f.write(line)


def build_log_record(
    *,
    intent_id: str,
    template_key: str,
    user_text: str,
    refusal: bool,
    escalation: bool,
    strategy_id: str | None = None,
    model: str | None = None,
    llm_called: bool = False,
    use_retrieval: bool | None = None,
    retrieval_status: str | None = None,
    retrieval_sources: list[str] | None = None,
    retrieval_top_score: float | None = None,
    llm_error_type: str | None = None,
    use_react_tools: bool | None = None,
    tool_names_used: list[str] | None = None,
    support_case_id: str | None = None,
    return_id_created: str | None = None,
    intermediate_steps_summary: str | None = None,
    session_id: str | None = None,
    planner_ok: bool | None = None,
    plan_summary: str | None = None,
    memory_keys_present: dict[str, bool] | None = None,
    turn_latency_ms: int | None = None,
    react_iteration_count: int | None = None,
    feedback_eligible: bool | None = None,
    error_stage: str | None = None,
    error_kind: str | None = None,
    wm_api_status_code: int | None = None,
    # --- Phase 9: observability enhancements ---
    turn_id: str | None = None,
    stage_latencies_ms: dict[str, int] | None = None,
    token_usage: dict[str, int] | None = None,
    planner_token_usage: dict[str, int] | None = None,
    safety_classifier_verdict: str | None = None,
    safety_classifier_reason: str | None = None,
    safety_classifier_latency_ms: int | None = None,
    safety_classifier_ok: bool | None = None,
    output_validation_passed: bool | None = None,
    output_validation_flags: list[str] | None = None,
    output_validation_summary: str | None = None,
) -> dict[str, object]:
    fp = user_fingerprint(user_text)
    rec: dict[str, object] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "intent_id": intent_id,
        "template_key": template_key,
        "refusal": refusal,
        "escalation": escalation,
        "llm_called": llm_called,
        **fp,
    }
    # Phase 9: turn_id for feedback-to-turn join key
    if turn_id is not None:
        rec["turn_id"] = turn_id
    if strategy_id is not None:
        rec["strategy_id"] = strategy_id
    if model is not None:
        rec["model"] = model
    if use_retrieval is not None:
        rec["use_retrieval"] = use_retrieval
    if retrieval_status is not None:
        rec["retrieval_status"] = retrieval_status
    if retrieval_sources is not None:
        rec["retrieval_sources"] = retrieval_sources
    if retrieval_top_score is not None:
        rec["retrieval_top_score"] = retrieval_top_score
    if llm_error_type is not None:
        rec["llm_error_type"] = llm_error_type
    if use_react_tools is not None:
        rec["use_react_tools"] = use_react_tools
    if tool_names_used is not None:
        rec["tool_names_used"] = tool_names_used
    if support_case_id is not None:
        rec["support_case_id"] = support_case_id
    if return_id_created is not None:
        rec["return_id_created"] = return_id_created
    if intermediate_steps_summary is not None:
        rec["intermediate_steps_summary"] = intermediate_steps_summary[:2000]
    if session_id:
        rec["session_id"] = session_id
    if planner_ok is not None:
        rec["planner_ok"] = planner_ok
    if plan_summary is not None:
        rec["plan_summary"] = plan_summary[:500]
    if memory_keys_present is not None:
        rec["memory_keys_present"] = memory_keys_present
    if turn_latency_ms is not None:
        rec["turn_latency_ms"] = turn_latency_ms
    if react_iteration_count is not None:
        rec["react_iteration_count"] = react_iteration_count
    if feedback_eligible is not None:
        rec["feedback_eligible"] = feedback_eligible
    if error_stage is not None:
        rec["error_stage"] = error_stage
    if error_kind is not None:
        rec["error_kind"] = error_kind
    if wm_api_status_code is not None:
        rec["wm_api_status_code"] = wm_api_status_code
    # --- Phase 9: observability additions ---
    if stage_latencies_ms is not None:
        rec["stage_latencies_ms"] = stage_latencies_ms
    if token_usage is not None:
        rec["token_usage"] = token_usage
    if planner_token_usage is not None:
        rec["planner_token_usage"] = planner_token_usage
    if safety_classifier_verdict is not None:
        rec["safety_classifier_verdict"] = safety_classifier_verdict
    if safety_classifier_reason is not None:
        rec["safety_classifier_reason"] = safety_classifier_reason
    if safety_classifier_latency_ms is not None:
        rec["safety_classifier_latency_ms"] = safety_classifier_latency_ms
    if safety_classifier_ok is not None:
        rec["safety_classifier_ok"] = safety_classifier_ok
    if output_validation_passed is not None:
        rec["output_validation_passed"] = output_validation_passed
    if output_validation_flags is not None:
        rec["output_validation_flags"] = output_validation_flags
    if output_validation_summary is not None:
        rec["output_validation_summary"] = output_validation_summary[:500]
    return rec
