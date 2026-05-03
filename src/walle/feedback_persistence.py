"""Phase 7 — feedback JSON stores (session events + global aggregate), G2-safe. See ``README.md`` in this package for UI/pipeline context."""

from __future__ import annotations

import json
import os
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .adaptation_rules import FeedbackEvent, GlobalAggregate, feedback_event_from_dict

_STORE_DIR = Path(__file__).resolve().parent / "feedback_store"
_DEFAULT_SESSION = _STORE_DIR / "session_feedback.json"
_DEFAULT_GLOBAL = _STORE_DIR / "global_aggregate.json"
_MAX_EVENTS_PER_SESSION = 200


def feedback_session_store_path() -> Path:
    p = os.environ.get("WALLE_FEEDBACK_SESSION_PATH")
    if p:
        return Path(p).expanduser()
    return _DEFAULT_SESSION


def feedback_global_store_path() -> Path:
    p = os.environ.get("WALLE_FEEDBACK_GLOBAL_PATH")
    if p:
        return Path(p).expanduser()
    return _DEFAULT_GLOBAL


class FeedbackSessionStore:
    """``{ sessions: { session_id: { events: [...], updated_at } } }`` — allowlisted fields only."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or feedback_session_store_path()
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
        if not isinstance(data.get("sessions"), dict):
            data["sessions"] = {}
        return data

    def _write_all(self, data: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
        tmp.replace(self._path)

    def load_events(self, session_id: str | None) -> list[FeedbackEvent]:
        if not session_id:
            return []
        with self._lock:
            data = self._read_all()
            sess = data.get("sessions") or {}
            rec = sess.get(session_id)
            if not isinstance(rec, dict):
                return []
            raw_ev = rec.get("events")
            if not isinstance(raw_ev, list):
                return []
            out: list[FeedbackEvent] = []
            for item in raw_ev:
                if not isinstance(item, dict):
                    continue
                ev = feedback_event_from_dict(item)
                if ev:
                    out.append(ev)
            return out

    def append_event(self, session_id: str | None, payload: dict[str, Any]) -> None:
        if not session_id:
            return
        with self._lock:
            data = self._read_all()
            sessions: dict[str, Any] = dict(data.get("sessions") or {})
            rec = dict(sessions.get(session_id) or {})
            ev_list = list(rec.get("events") or [])
            if not isinstance(ev_list, list):
                ev_list = []
            ev_list.append(payload)
            if len(ev_list) > _MAX_EVENTS_PER_SESSION:
                ev_list = ev_list[-_MAX_EVENTS_PER_SESSION :]
            rec["events"] = ev_list
            rec["updated_at"] = datetime.now(timezone.utc).isoformat()
            sessions[session_id] = rec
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


class FeedbackGlobalStore:
    """Single JSON file for aggregate counters."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or feedback_global_store_path()
        self._lock = threading.Lock()

    def _load_unlocked(self) -> GlobalAggregate:
        if not self._path.exists():
            return GlobalAggregate()
        try:
            raw = self._path.read_text(encoding="utf-8")
            data = json.loads(raw)
        except (json.JSONDecodeError, OSError):
            try:
                if self._path.exists():
                    bak = self._path.with_suffix(f".corrupt.{os.getpid()}.bak")
                    shutil.copy2(self._path, bak)
            except OSError:
                pass
            return GlobalAggregate()
        if not isinstance(data, dict):
            return GlobalAggregate()
        return GlobalAggregate.from_json_dict(data.get("aggregate"))

    def load(self) -> GlobalAggregate:
        with self._lock:
            return self._load_unlocked()

    def save(self, agg: GlobalAggregate) -> None:
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"aggregate": agg.to_json_dict(), "schema": 1}
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=0), encoding="utf-8")
            tmp.replace(self._path)

    def update_with_event(self, event: FeedbackEvent) -> GlobalAggregate:
        """Load, merge, save, return new aggregate (single lock — no nested acquire)."""
        from .adaptation_rules import merge_global_aggregate

        with self._lock:
            agg = self._load_unlocked()
            new_agg = merge_global_aggregate(agg, event)
            self._path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"aggregate": new_agg.to_json_dict(), "schema": 1}
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=0), encoding="utf-8")
            tmp.replace(self._path)
            return new_agg
