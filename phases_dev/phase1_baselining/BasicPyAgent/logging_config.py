from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

_LOG_DIR = Path(__file__).resolve().parent / "logs"
_DEFAULT_LOG = _LOG_DIR / "interactions.jsonl"

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"\b(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}\b")


def _strip_pii(text: str) -> str:
    s = _EMAIL.sub("[email]", text)
    s = _PHONE.sub("[phone]", s)
    return s


def user_fingerprint(text: str) -> dict[str, object]:
    """Safe summary for logs: length + short hash of lightly redacted text."""
    redacted = _strip_pii(text)
    h = hashlib.sha256(redacted.encode("utf-8", errors="replace")).hexdigest()
    return {"user_text_len": len(text), "user_text_sha256_12": h[:12]}


def append_jsonl(record: dict[str, object], log_path: Path | None = None) -> None:
    path = log_path or _DEFAULT_LOG
    path.parent.mkdir(parents=True, exist_ok=True)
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
) -> dict[str, object]:
    fp = user_fingerprint(user_text)
    return {
        "ts": datetime.now(timezone.utc).isoformat(),
        "intent_id": intent_id,
        "template_key": template_key,
        "refusal": refusal,
        "escalation": escalation,
        **fp,
    }
