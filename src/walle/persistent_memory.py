"""Phase 6 — allowlisted session memory with TTL and JSON persistence (no PII). Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .react_runner import extract_order_ids_from_text

_STORE_DIR = Path(__file__).resolve().parent / "memory_store"
_DEFAULT_FILE = _STORE_DIR / "sessions.json"

# Allowlisted id patterns only (G2 — no raw user message persistence).
_RE_ORD = re.compile(r"^ORD_[0-9]+$", re.IGNORECASE)
_RE_CASE = re.compile(r"^CASE-[A-Za-z0-9_-]{1,64}$")
_RE_RET = re.compile(r"^RET-[A-Za-z0-9_-]{1,64}$")
# Scan free text (assistant/user lines) for allowlisted tokens; each match is normalized.
_CASE_IN_TEXT = re.compile(r"\b(CASE-[A-Za-z0-9_-]{1,64})\b", re.IGNORECASE)
_RET_IN_TEXT = re.compile(r"\b(RET-[A-Za-z0-9_-]{1,64})\b", re.IGNORECASE)
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def memory_ttl_hours() -> float:
    raw = os.environ.get("WALLE_MEMORY_TTL_HOURS", "168")
    try:
        v = float(raw)
    except ValueError:
        v = 168.0
    return max(1.0, min(v, 8760.0))  # 1h .. 1y


def memory_store_path() -> Path:
    p = os.environ.get("WALLE_MEMORY_STORE_PATH")
    if p:
        return Path(p).expanduser()
    return _DEFAULT_FILE


@dataclass
class MemorySlice:
    """Non-PII fields only. Serialized under a random session UUID."""

    last_order_id: str | None = None
    last_case_id: str | None = None
    last_return_id: str | None = None
    topic_coarse: str | None = None  # order_status | return_refund | shipping | support | unknown

    def to_json_dict(self) -> dict[str, Any]:
        d = asdict(self)
        return {k: v for k, v in d.items() if v is not None}


def _norm_order(oid: str | None) -> str | None:
    if not oid:
        return None
    s = oid.strip().upper()
    if not s.startswith("ORD_"):
        return None
    suf = s[4:]
    if not suf.isdigit():
        return None
    return f"ORD_{suf}"


def _norm_case(cid: str | None) -> str | None:
    if not cid:
        return None
    s = cid.strip()
    if s.lower().startswith("case-"):
        s = "CASE-" + s[5:]
    return s if _RE_CASE.match(s) else None


def _norm_return(rid: str | None) -> str | None:
    if not rid:
        return None
    s = rid.strip()
    if s.lower().startswith("ret-"):
        s = "RET-" + s[4:]
    return s if _RE_RET.match(s) else None


def _norm_topic(t: str | None) -> str | None:
    if not t:
        return None
    s = str(t).strip().lower()
    allowed = frozenset({"order_status", "return_refund", "shipping", "support", "unknown"})
    return s if s in allowed else "unknown"


def user_turns_text_blob(user_text: str, conversation: list[dict[str, str]] | None) -> str:
    """Concatenate recent **user** lines (chronological) plus the current turn for topic heuristics."""
    parts: list[str] = []
    if conversation:
        for msg in conversation:
            if msg.get("role") != "user":
                continue
            c = (msg.get("content") or "").strip()
            if c:
                parts.append(c)
    u = (user_text or "").strip()
    if u:
        parts.append(u)
    return "\n".join(parts)


def _message_is_order_id_followup_only(user_text: str) -> bool:
    """True when the current line is only order id(s) and light punctuation/whitespace."""
    raw = (user_text or "").strip()
    if not raw:
        return False
    ids = extract_order_ids_from_text(raw)
    if not ids:
        return False
    remainder = raw
    for oid in ids:
        remainder = remainder.replace(oid, "")
    remainder = re.sub(r"[\s,;.]+", "", remainder, flags=re.UNICODE)
    return remainder == ""


def infer_topic_coarse(text: str) -> str:
    """Heuristic topic from free text; never persisted if it looks like an email-dominated string."""
    t = (text or "").lower()
    if _EMAIL.search(text or ""):
        return "unknown"
    if any(x in t for x in ("cancel", "refund", "money", "charge", "hitl", "agent", "human")):
        return "support"
    if any(x in t for x in ("return", "eligible", "window")):
        return "return_refund"
    if any(x in t for x in ("ship", "track", "deliver", "carrier", "lost", "damaged")):
        return "shipping"
    if any(x in t for x in ("order", "where", "status", "ord_")):
        return "order_status"
    return "unknown"


def _last_case_token_in_text(text: str) -> str | None:
    last: str | None = None
    for m in _CASE_IN_TEXT.finditer(text or ""):
        n = _norm_case(m.group(1))
        if n:
            last = n
    return last


def _last_return_token_in_text(text: str) -> str | None:
    last: str | None = None
    for m in _RET_IN_TEXT.finditer(text or ""):
        n = _norm_return(m.group(1))
        if n:
            last = n
    return last


def last_case_id_from_chat(user_text: str, conversation: list[dict[str, str]] | None) -> str | None:
    """Last allowlisted CASE-* in chronological assistant lines, then current user text."""
    last: str | None = None
    if conversation:
        for msg in conversation:
            if msg.get("role") != "assistant":
                continue
            got = _last_case_token_in_text((msg.get("content") or ""))
            if got:
                last = got
    got = _last_case_token_in_text(user_text or "")
    if got:
        last = got
    return last


def last_return_id_from_chat(user_text: str, conversation: list[dict[str, str]] | None) -> str | None:
    """Last allowlisted RET-* in chronological assistant lines, then current user text."""
    last: str | None = None
    if conversation:
        for msg in conversation:
            if msg.get("role") != "assistant":
                continue
            got = _last_return_token_in_text((msg.get("content") or ""))
            if got:
                last = got
    got = _last_return_token_in_text(user_text or "")
    if got:
        last = got
    return last


def last_order_id_from_conversation(user_text: str, conversation: list[dict[str, str]] | None) -> str | None:
    """Last ORD_* seen in chronological user messages (then current turn)."""
    last: str | None = None
    if conversation:
        for msg in conversation:
            if msg.get("role") != "user":
                continue
            ids = extract_order_ids_from_text((msg.get("content") or ""))
            if ids:
                last = ids[-1]
    for oid in extract_order_ids_from_text(user_text or ""):
        last = oid
    return last


def merge_memory_slice(
    *,
    user_text: str,
    conversation: list[dict[str, str]] | None,
    persisted: MemorySlice | None,
) -> MemorySlice:
    """Merge persisted snapshot with user-visible allowlisted hints (before tools run)."""
    base = persisted or MemorySlice()
    oid = last_order_id_from_conversation(user_text, conversation) or base.last_order_id
    oid = _norm_order(oid)
    cid_chat = last_case_id_from_chat(user_text, conversation)
    rid_chat = last_return_id_from_chat(user_text, conversation)
    cid = _norm_case(base.last_case_id) or cid_chat
    rid = _norm_return(base.last_return_id) or rid_chat
    user_blob = user_turns_text_blob(user_text, conversation)
    topic = infer_topic_coarse(user_blob)
    if topic == "unknown" and base.topic_coarse:
        topic = base.topic_coarse or "unknown"
    # Bare ORD_* follow-up after a return thread: current line alone looks like order_status.
    if (
        base.topic_coarse == "return_refund"
        and topic == "order_status"
        and _message_is_order_id_followup_only(user_text)
    ):
        topic = "return_refund"
    return MemorySlice(
        last_order_id=oid,
        last_case_id=cid,
        last_return_id=rid,
        topic_coarse=_norm_topic(topic),
    )


def with_tool_outcomes(
    mem: MemorySlice,
    *,
    support_case_id: str | None,
    return_id_created: str | None,
) -> MemorySlice:
    """After ReAct: refresh case/return ids from tool results (allowlisted)."""
    return MemorySlice(
        last_order_id=mem.last_order_id,
        last_case_id=_norm_case(support_case_id) or mem.last_case_id,
        last_return_id=_norm_return(return_id_created) or mem.last_return_id,
        topic_coarse=mem.topic_coarse,
    )


def format_memory_block(mem: MemorySlice) -> str:
    """Compact block for system context (escaped later by caller if needed)."""
    lines = ["## Session memory (allowlisted, non-PII)"]
    if mem.last_order_id:
        lines.append(f"- Last order id mentioned or active: {mem.last_order_id}")
    if mem.last_case_id:
        lines.append(f"- Last support case id: {mem.last_case_id}")
    if mem.last_return_id:
        lines.append(f"- Last return id: {mem.last_return_id}")
    if mem.topic_coarse:
        lines.append(f"- Coarse topic hint: {mem.topic_coarse}")
    if len(lines) == 1:
        lines.append("- (none yet — ask for order id if needed for order-specific facts)")
    return "\n".join(lines)


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PersistentMemoryStore:
    """JSON file: { \"sessions\": { session_id: { updated_at, ...fields } } }."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or memory_store_path()
        self._lock = threading.Lock()

    def _read_all(self) -> dict[str, Any]:
        if not self._path.exists():
            return {"sessions": {}}
        try:
            raw = self._path.read_text(encoding="utf-8")
            data = json.loads(raw)
        except json.JSONDecodeError:
            try:
                bak = self._path.with_suffix(f".corrupt.{os.getpid()}.bak")
                shutil.copy2(self._path, bak)
            except OSError:
                pass
            return {"sessions": {}}
        except OSError:
            return {"sessions": {}}
        if not isinstance(data, dict):
            return {"sessions": {}}
        sess = data.get("sessions")
        if not isinstance(sess, dict):
            data["sessions"] = {}
        return data

    def _write_all(self, data: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
        tmp.replace(self._path)

    def _prune(self, sessions: dict[str, Any]) -> dict[str, Any]:
        ttl = timedelta(hours=memory_ttl_hours())
        cutoff = _utc_now() - ttl
        out: dict[str, Any] = {}
        for sid, rec in sessions.items():
            if not isinstance(rec, dict):
                continue
            ts = _parse_iso(rec.get("updated_at"))
            if ts is None or ts >= cutoff:
                out[sid] = rec
        return out

    def load(self, session_id: str | None) -> MemorySlice | None:
        if not session_id:
            return None
        with self._lock:
            data = self._read_all()
            sessions = data.get("sessions") or {}
            if not isinstance(sessions, dict):
                return None
            sessions = self._prune(sessions)
            if sessions != data.get("sessions"):
                data["sessions"] = sessions
                self._write_all(data)
            rec = sessions.get(session_id)
            if not isinstance(rec, dict):
                return None
            return MemorySlice(
                last_order_id=_norm_order(rec.get("last_order_id")),
                last_case_id=_norm_case(rec.get("last_case_id")),
                last_return_id=_norm_return(rec.get("last_return_id")),
                topic_coarse=_norm_topic(rec.get("topic_coarse")),
            )

    def upsert(self, session_id: str | None, mem: MemorySlice) -> None:
        if not session_id:
            return
        with self._lock:
            data = self._read_all()
            sessions: dict[str, Any] = dict(data.get("sessions") or {})
            sessions = self._prune(sessions)
            payload = mem.to_json_dict()
            payload["updated_at"] = _utc_now().isoformat()
            sessions[session_id] = payload
            data["sessions"] = sessions
            self._write_all(data)

    def delete(self, session_id: str | None) -> None:
        if not session_id:
            return
        with self._lock:
            data = self._read_all()
            sessions = dict(data.get("sessions") or {})
            sessions.pop(session_id, None)
            data["sessions"] = sessions
            self._write_all(data)


def memory_keys_present(mem: MemorySlice) -> dict[str, bool]:
    return {
        "has_order_id": bool(mem.last_order_id),
        "has_case_id": bool(mem.last_case_id),
        "has_return_id": bool(mem.last_return_id),
        "has_topic": bool(mem.topic_coarse and mem.topic_coarse != "unknown"),
    }
