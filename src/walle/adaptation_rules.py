"""
Phase 7 — deterministic adaptation from allowlisted feedback (no PII).

Rules are intentionally simple and auditable. Automatic strategy changes never
select ``minimal`` (weakest instructions); only ``cot_light``, ``structured``,
and ``safety_first`` participate in auto strategy moves.

See ``README.md`` in this package for where adaptation sits relative to the turn pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Sequence

from .prompts import default_strategy_id

FeedbackRating = Literal["up", "down"]
# Allowlisted tags only (G2 — no free-text feedback).
FeedbackTag = Literal[
    "none",
    "too_verbose",
    "not_helpful",
    "unclear_policy",
    "issue_partially_resolved",
    "need_human_agent",
]

# Loosest auto-tunable … strictest (never auto-pick ``minimal``).
_AUTO_STRATEGY_ORDER: tuple[str, ...] = ("cot_light", "structured", "safety_first")

_K_MIN, _K_MAX = 2, 8
_THR_MIN, _THR_MAX = 0.0, 0.9


@dataclass(frozen=True)
class FeedbackEvent:
    """Single feedback signal; no user message text (G2)."""

    message_index: int
    rating: FeedbackRating
    tag: FeedbackTag
    strategy_id_at_turn: str
    k_at_turn: int
    threshold_at_turn: float


@dataclass(frozen=True)
class EffectiveParams:
    strategy_id: str
    retriever_k: int
    retrieval_threshold: float


@dataclass
class GlobalAggregate:
    """Rollups used for recommended_defaults on new sessions."""

    total_up: int = 0
    total_down: int = 0
    per_strategy_up: dict[str, int] = field(default_factory=dict)
    per_strategy_down: dict[str, int] = field(default_factory=dict)

    def to_json_dict(self) -> dict:
        return {
            "total_up": self.total_up,
            "total_down": self.total_down,
            "per_strategy_up": dict(self.per_strategy_up),
            "per_strategy_down": dict(self.per_strategy_down),
        }

    @classmethod
    def from_json_dict(cls, d: dict | None) -> GlobalAggregate:
        if not d or not isinstance(d, dict):
            return cls()
        pu = d.get("per_strategy_up") or {}
        pd = d.get("per_strategy_down") or {}
        if not isinstance(pu, dict):
            pu = {}
        if not isinstance(pd, dict):
            pd = {}
        return cls(
            total_up=int(d.get("total_up") or 0),
            total_down=int(d.get("total_down") or 0),
            per_strategy_up={str(k): int(v) for k, v in pu.items() if isinstance(v, (int, float))},
            per_strategy_down={str(k): int(v) for k, v in pd.items() if isinstance(v, (int, float))},
        )


def clamp_k(k: int) -> int:
    return max(_K_MIN, min(_K_MAX, int(k)))


def clamp_threshold(t: float) -> float:
    return max(_THR_MIN, min(_THR_MAX, float(t)))


def _auto_strategy_index(strategy_id: str) -> int | None:
    sid = strategy_id.strip().lower()
    for i, s in enumerate(_AUTO_STRATEGY_ORDER):
        if s == sid:
            return i
    return None


def merge_global_aggregate(agg: GlobalAggregate, event: FeedbackEvent) -> GlobalAggregate:
    """Incorporate one feedback event into global counters."""
    pu = dict(agg.per_strategy_up)
    pd = dict(agg.per_strategy_down)
    sid = event.strategy_id_at_turn.strip().lower()
    if event.rating == "up":
        return GlobalAggregate(
            total_up=agg.total_up + 1,
            total_down=agg.total_down,
            per_strategy_up={**pu, sid: pu.get(sid, 0) + 1},
            per_strategy_down=dict(pd),
        )
    return GlobalAggregate(
        total_up=agg.total_up,
        total_down=agg.total_down + 1,
        per_strategy_up=dict(pu),
        per_strategy_down={**pd, sid: pd.get(sid, 0) + 1},
    )


def recommended_defaults_from_global(agg: GlobalAggregate) -> EffectiveParams:
    """
    Seed params for **new** Streamlit sessions from historical feedback.

    Cold start: few events → product defaults. High down-ratio → stricter RAG
    and ``safety_first``.
    """
    base_s = default_strategy_id()
    base_k = 4
    base_t = 0.22
    n = agg.total_up + agg.total_down
    if n < 3:
        return EffectiveParams(strategy_id=base_s, retriever_k=base_k, retrieval_threshold=base_t)
    down_ratio = agg.total_down / max(1, n)
    if down_ratio > 0.35:
        return EffectiveParams(
            strategy_id="safety_first",
            retriever_k=base_k,
            retrieval_threshold=clamp_threshold(base_t + 0.06),
        )
    if down_ratio > 0.2:
        return EffectiveParams(
            strategy_id="safety_first",
            retriever_k=base_k,
            retrieval_threshold=clamp_threshold(base_t + 0.03),
        )
    if agg.total_up > agg.total_down * 2 and n >= 8:
        return EffectiveParams(
            strategy_id="cot_light",
            retriever_k=min(_K_MAX, base_k + 1),
            retrieval_threshold=clamp_threshold(max(_THR_MIN, base_t - 0.02)),
        )
    return EffectiveParams(strategy_id=base_s, retriever_k=base_k, retrieval_threshold=base_t)


def _last_n_ratings(session_events: Sequence[FeedbackEvent], n: int) -> tuple[FeedbackRating, ...]:
    tail = session_events[-n:] if session_events else ()
    return tuple(e.rating for e in tail)


def compute_next_params(
    current: EffectiveParams,
    event: FeedbackEvent,
    session_events_before_this: Sequence[FeedbackEvent],
) -> tuple[EffectiveParams, str]:
    """
    Apply one feedback event to effective params.

    ``session_events_before_this`` is the session history **before** appending
    this event (used for consecutive-down detection).
    """
    reasons: list[str] = []
    k = clamp_k(current.retriever_k)
    thr = clamp_threshold(current.retrieval_threshold)
    sid = current.strategy_id.strip().lower()
    auto_ix = _auto_strategy_index(sid)

    if event.rating == "down":
        thr = clamp_threshold(thr + 0.02)
        reasons.append("Thumbs down: tightened relevance threshold (+0.02).")
        seq = _last_n_ratings(tuple(session_events_before_this) + (event,), 2)
        if len(seq) == 2 and seq[0] == "down" and seq[1] == "down":
            k = clamp_k(k - 1)
            reasons.append("Two consecutive thumbs down: decreased top-k by 1.")
        if auto_ix is not None and auto_ix < len(_AUTO_STRATEGY_ORDER) - 1:
            sid = _AUTO_STRATEGY_ORDER[auto_ix + 1]
            reasons.append(f"Thumbs down: moved prompt strategy toward stricter ({sid}).")
    elif event.rating == "up":
        thr = clamp_threshold(thr - 0.02)
        reasons.append("Thumbs up: relaxed relevance threshold (−0.02).")
        k = clamp_k(k + 1)
        reasons.append("Thumbs up: increased top-k by 1 (more policy context).")
        if auto_ix is not None and auto_ix > 0:
            sid = _AUTO_STRATEGY_ORDER[auto_ix - 1]
            reasons.append(f"Thumbs up: moved prompt strategy toward lighter ({sid}).")

    # Tag modifiers (additive; same event may include rating + tag).
    if event.tag == "too_verbose":
        k = clamp_k(k - 1)
        reasons.append("Tag too_verbose: decreased top-k by 1.")
        ix2 = _auto_strategy_index(sid)
        if ix2 is not None and ix2 > 0:
            sid = _AUTO_STRATEGY_ORDER[ix2 - 1]
            reasons.append(f"Tag too_verbose: strategy toward more concise ({sid}).")
        elif sid == "minimal":
            sid = "cot_light"
            reasons.append("Tag too_verbose on minimal: switched to cot_light.")
    elif event.tag == "not_helpful":
        thr = clamp_threshold(thr + 0.02)
        reasons.append("Tag not_helpful: tightened threshold (+0.02).")
    elif event.tag == "unclear_policy":
        k = clamp_k(k + 1)
        thr = clamp_threshold(thr - 0.01)
        reasons.append("Tag unclear_policy: increased top-k by 1, slightly relaxed threshold (−0.01).")
    elif event.tag == "issue_partially_resolved":
        k = clamp_k(k + 1)
        reasons.append("Tag issue_partially_resolved: increased top-k by 1 for added context.")
    elif event.tag == "need_human_agent":
        thr = clamp_threshold(thr + 0.03)
        sid = "safety_first"
        reasons.append("Tag need_human_agent: tightened threshold (+0.03) and switched to safety_first.")

    # Auto floor: negative feedback on ``minimal`` raises to safer preset.
    if sid == "minimal" and event.rating == "down":
        sid = "safety_first"
        reasons.append("Thumbs down on minimal: raised strategy floor to safety_first.")

    out = EffectiveParams(strategy_id=sid, retriever_k=clamp_k(k), retrieval_threshold=clamp_threshold(thr))
    explanation = " ".join(reasons) if reasons else "No parameter changes."
    return out, explanation


def feedback_event_from_dict(d: dict) -> FeedbackEvent | None:
    if not isinstance(d, dict):
        return None
    try:
        tag = str(d.get("tag") or "none")
        if tag not in (
            "none",
            "too_verbose",
            "not_helpful",
            "unclear_policy",
            "issue_partially_resolved",
            "need_human_agent",
        ):
            tag = "none"
        r = str(d.get("rating") or "")
        if r not in ("up", "down"):
            return None
        return FeedbackEvent(
            message_index=int(d["message_index"]),
            rating=r,  # type: ignore[arg-type]
            tag=tag,  # type: ignore[arg-type]
            strategy_id_at_turn=str(d.get("strategy_id_at_turn") or default_strategy_id()),
            k_at_turn=int(d.get("k_at_turn") or 4),
            threshold_at_turn=float(d.get("threshold_at_turn") or 0.22),
        )
    except (KeyError, TypeError, ValueError):
        return None
