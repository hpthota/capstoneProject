"""
WALLE Streamlit chat — run from repo root:
  PYTHONPATH=src streamlit run src/frontend/app.py
"""
from __future__ import annotations

import sys
import uuid
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

_LOGO_PATH = Path(__file__).parent / "assets" / "walmart_spark.svg"
_LOGO_SVG = _LOGO_PATH.read_text(encoding="utf-8") if _LOGO_PATH.exists() else ""

_MASCOT_PATH = Path(__file__).parent / "assets" / "walle_mascot.svg"
_MASCOT_SVG = _MASCOT_PATH.read_text(encoding="utf-8") if _MASCOT_PATH.exists() else ""

logo_path = str(_LOGO_PATH).replace("\\", "/")
mascot_path = str(_MASCOT_PATH).replace("\\", "/")

from walle.local_secrets import load_repo_dotenv

load_repo_dotenv()

import streamlit as st

from walle.adaptation_rules import (
    EffectiveParams,
    FeedbackEvent,
    compute_next_params,
    recommended_defaults_from_global,
)
from walle.agent import Agent
from walle.feedback_persistence import FeedbackGlobalStore, FeedbackSessionStore
from walle import logging_jsonl
from walle.prompts import default_strategy_id


_BRAND_CSS = """
<style>
.block-container {
  max-width: 100% !important;
  padding-left: 2rem;
  padding-right: 2rem;
}
  .stApp {
    background: linear-gradient(180deg, #FFFFFF 0%, #EAF3FB 60%, #DCEBF7 100%);
  }
  section[data-testid="stSidebar"] {
    background: #F5F8FB;
  }

  .walle-hero {
  position: relative;
  background: linear-gradient(135deg, #FFFFFF 0%, #F5FAFE 100%);
  border-left: 6px solid #0071CE;
  border-radius: 18px;
  box-shadow: 0 10px 28px rgba(0, 113, 206, 0.14);
  padding: 28px 40px;
  margin: 10px 0 18px 0;

  display: flex;
  align-items: center;
  justify-content: space-between; /* KEY FIX */
}
 .walle-hero .walle-spark-anim {
  flex: 0 0 140px;
  align-items: center;
  gap: 6px;
}
  .walle-hero .walle-spark-anim svg {
    height: 60px;
    width: auto;
    display: block;
  }
  .walle-hero .walle-greet {
  flex: 1;
  text-align: center;
  max-width: 640px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  justify-content: center; /* THIS fixes vertical centering */
}
  .walle-hero .walle-yellow-bar {
    height: 4px;
    width: 56px;
    background: #FFC220;
    border-radius: 2px;
   margin: 6px auto 16px auto;
  }
  .walle-hero h1 {
    margin: 0;
    font-size: 2rem;
    color: #0071CE;
    font-weight: 700;
    line-height: 1.25;
  }
  .walle-hero p {
    margin: 6px 0 0 0;
    color: #1B2A3A;
    font-size: 1rem;
    line-height: 1.5;
  }
  .walle-hero .walle-cue {
    margin: 6px 0 0 0;
    color: #4B6478;
    font-size: 0.9rem;
  }
  .walle-hero .walle-mascot {
  flex: 0 0 120px;
  padding-right: 10px;
  display: flex;
  justify-content: flex-end;
}
  .walle-hero .walle-mascot svg {
    height: 96px;
    width: auto;
    display: block;
  }
  @media (max-width: 720px) {
    .walle-hero {
      flex-direction: column;
      align-items: flex-start;
      gap: 14px;
    }
    .walle-hero .walle-mascot svg {
      height: 80px;
    }
  }

  @keyframes walle-pulse {
    0%, 100% { opacity: 0.7; transform: scale(1); }
    50% { opacity: 1; transform: scale(1.06); }
  }
  .walle-spark-anim svg g[fill="#FFC220"] {
    transform-origin: 40px 40px;
    animation: walle-pulse 2.4s ease-in-out infinite;
  }
  @media (prefers-reduced-motion: reduce) {
    .walle-spark-anim svg g[fill="#FFC220"] {
      animation: none;
    }
  }

  .walle-chip-hint {
    display: block;
    color: #4B6478;
    font-size: 0.88rem;
    margin: 4px 0 6px 2px;
  }
  .walle-chip-row {
    margin: 12px 0 22px 0;
  }

  div[data-testid="stChatInput"] {
    border: 1px solid #B7D4EC;
    border-radius: 12px;
  }
</style>
"""

_CHIP_SPECS: list[tuple[str, str]] = [
    ("📦 Track my order", "Can you help me track my order?"),
    ("🔄 Start a return", "I'd like to start a return on my order"),
    ("🚚 Delivery issues", "I'm having a delivery issue with my recent order"),
    ("💬 Talk to an agent", "I'd like to speak with a human agent"),
]


def _time_of_day_greeting() -> str:
    hour = datetime.now().hour
    if 5 <= hour < 12:
        return "Good morning"
    if 12 <= hour < 17:
        return "Good afternoon"
    if 17 <= hour < 22:
        return "Good evening"
    return "Hi there"


def _render_hero() -> None:
    greeting = _time_of_day_greeting()
    html = f"""
<div class="walle-hero">
  <div class="walle-spark-anim">{_LOGO_SVG}</div>
  <div class="walle-greet">
    <div class="walle-yellow-bar"></div>
    <h1>{greeting}, How can I help today?</h1>
    <p>Need help with an order, return, or delivery? I’ve got you.</p>
    <p class="walle-cue">Track something. Start a return. Or just ask.</p>
  </div>
  <div class="walle-mascot">{_MASCOT_SVG}</div>
</div>
"""
    st.markdown(html, unsafe_allow_html=True)


def _render_quick_chips() -> None:
    if st.session_state.get("messages"):
        return
    st.markdown(
        '<div class="walle-chip-row">'
        '<span class="walle-chip-hint">Quick actions to get started:</span>'
        "</div>",
        unsafe_allow_html=True,
    )
    cols = st.columns(len(_CHIP_SPECS))
    for col, (label, prompt_text) in zip(cols, _CHIP_SPECS):
        if col.button(label, key=f"walle_chip_{label}", use_container_width=True):
            st.session_state.walle_pending_prompt = prompt_text
            st.rerun()


def _get_api_key() -> str | None:
    try:
        return str(st.secrets["OPENAI_API_KEY"])
    except (KeyError, FileNotFoundError, TypeError, AttributeError):
        return None


def _ensure_feedback_stores() -> None:
    if "walle_fb_session_store" not in st.session_state:
        st.session_state.walle_fb_session_store = FeedbackSessionStore()
    if "walle_fb_global_store" not in st.session_state:
        st.session_state.walle_fb_global_store = FeedbackGlobalStore()


def _seed_effective_params_from_global(*, reset_baseline: bool) -> None:
    _ensure_feedback_stores()
    agg = st.session_state.walle_fb_global_store.load()
    d = recommended_defaults_from_global(agg)
    st.session_state.walle_retriever_k = d.retriever_k
    st.session_state.walle_retrieval_threshold = d.retrieval_threshold
    st.session_state.walle_strategy_id = d.strategy_id
    if reset_baseline:
        st.session_state.walle_phase7_param_baseline = {
            "retriever_k": d.retriever_k,
            "retrieval_threshold": d.retrieval_threshold,
            "strategy_id": d.strategy_id,
        }


def _flush_pending_feedback_param_adaptation() -> None:
    """Apply deferred param updates before any widget binds these session_state keys."""
    pending = st.session_state.pop("walle_pending_adaptation", None)
    if not pending:
        return
    st.session_state.walle_retriever_k = int(pending["retriever_k"])
    st.session_state.walle_retrieval_threshold = float(pending["retrieval_threshold"])
    st.session_state.walle_strategy_id = str(pending["strategy_id"])
    st.session_state.walle_phase7_last_adaptation_explanation = str(
        pending.get("explanation") or ""
    )


def _apply_feedback_for_message(
    message_index: int,
    *,
    rating: str,
    tag: str,
    params_at_turn: dict,
) -> None:
    _ensure_feedback_stores()
    sid = st.session_state.walle_session_id
    sess_store: FeedbackSessionStore = st.session_state.walle_fb_session_store
    glob_store: FeedbackGlobalStore = st.session_state.walle_fb_global_store

    prior = sess_store.load_events(sid)
    ev = FeedbackEvent(
        message_index=int(message_index),
        rating=rating,  # type: ignore[arg-type]
        tag=tag,  # type: ignore[arg-type]
        strategy_id_at_turn=str(params_at_turn.get("strategy_id") or default_strategy_id()),
        k_at_turn=int(params_at_turn.get("k") or 4),
        threshold_at_turn=float(params_at_turn.get("threshold") or 0.22),
    )
    current = EffectiveParams(
        strategy_id=str(st.session_state.walle_strategy_id),
        retriever_k=int(st.session_state.walle_retriever_k),
        retrieval_threshold=float(st.session_state.walle_retrieval_threshold),
    )
    new_params, explanation = compute_next_params(current, ev, prior)
    payload = asdict(ev)
    sess_store.append_event(sid, payload)
    glob_store.update_with_event(ev)

    # Cannot assign widget-bound keys after sidebar widgets run; apply on next run.
    st.session_state.walle_pending_adaptation = {
        "retriever_k": new_params.retriever_k,
        "retrieval_threshold": new_params.retrieval_threshold,
        "strategy_id": new_params.strategy_id,
        "explanation": explanation,
    }


def main() -> None:
    st.set_page_config(page_title="WALLE", page_icon="🛒", layout="centered")
    st.markdown(_BRAND_CSS, unsafe_allow_html=True)
    _render_hero()

    _ensure_feedback_stores()

    if "messages" not in st.session_state:
        st.session_state.messages = []

    if "walle_session_id" not in st.session_state:
        st.session_state.walle_session_id = str(uuid.uuid4())

    if "walle_retriever_k" not in st.session_state:
        _seed_effective_params_from_global(reset_baseline=True)

    if st.session_state.pop("walle_pending_global_reseed", False):
        _seed_effective_params_from_global(reset_baseline=True)
        st.session_state.pop("walle_phase7_last_adaptation_explanation", None)

    _flush_pending_feedback_param_adaptation()

    with st.sidebar:
        if st.button("Clear chat"):
            sid = st.session_state.get("walle_session_id")
            if "agent" in st.session_state and sid:
                st.session_state.agent.clear_session_memory(sid)
            if sid:
                st.session_state.walle_fb_session_store.delete(sid)
            st.session_state.messages = []
            st.session_state.walle_session_id = str(uuid.uuid4())
            st.session_state.pop("walle_pending_adaptation", None)
            st.session_state.walle_pending_global_reseed = True
            st.rerun()

    strategy = str(st.session_state.walle_strategy_id)
    retriever_k = int(st.session_state.walle_retriever_k)
    retrieval_threshold = float(st.session_state.walle_retrieval_threshold)

    if "agent" not in st.session_state:
        st.session_state.agent = Agent(
            strategy_id=strategy,
            enable_logging=True,
            retriever_k=retriever_k,
            retrieval_score_threshold=retrieval_threshold,
        )

    agent: Agent = st.session_state.agent
    agent.set_strategy(strategy)
    agent.set_retrieval_params(k=retriever_k, score_threshold=retrieval_threshold)

    _render_quick_chips()

    last_feedback_idx: int | None = None
    for j, m in enumerate(st.session_state.messages):
        if (
            m.get("role") == "assistant"
            and m.get("feedback_eligible")
            and not m.get("feedback_recorded")
            and m.get("params_at_turn")
            and not m.get("assistant_error")
        ):
            last_feedback_idx = j

    for i, m in enumerate(st.session_state.messages):
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if (
                m.get("role") == "assistant"
                and m.get("feedback_eligible")
                and not m.get("feedback_recorded")
                and m.get("params_at_turn")
                and not m.get("assistant_error")
                and last_feedback_idx is not None
                and i == last_feedback_idx
            ):
                st.caption("Was this reply helpful? (Phase 7 feedback)")
                tag = st.selectbox(
                    "Optional tag",
                    options=[
                        "none",
                        "too_verbose",
                        "not_helpful",
                        "unclear_policy",
                        "issue_partially_resolved",
                        "need_human_agent",
                    ],
                    format_func=lambda x: {
                        "none": "No tag",
                        "too_verbose": "Too verbose",
                        "not_helpful": "Not helpful",
                        "unclear_policy": "Policy unclear",
                        "issue_partially_resolved": "Issue partially resolved",
                        "need_human_agent": "I need a human-agent",
                    }[x],
                    key=f"walle_p7_tag_{i}",
                )
                c1, c2 = st.columns(2)
                p = m["params_at_turn"]
                mid = int(m.get("assistant_index", 0))
                if c1.button("Thumbs up", key=f"walle_p7_up_{i}"):
                    _apply_feedback_for_message(mid, rating="up", tag=tag, params_at_turn=p)
                    st.session_state.messages[i]["feedback_recorded"] = True
                    st.rerun()
                if c2.button("Thumbs down", key=f"walle_p7_down_{i}"):
                    _apply_feedback_for_message(mid, rating="down", tag=tag, params_at_turn=p)
                    st.session_state.messages[i]["feedback_recorded"] = True
                    st.rerun()

    _walle_pending = st.session_state.pop("walle_pending_prompt", None)
    # Always call st.chat_input (do not use `pending or st.chat_input(...)`: short-circuit skips the widget).
    _walle_chat = st.chat_input("Ask about orders, returns, shipping…")
    prompt = _walle_pending or _walle_chat
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        history: list[dict[str, str]] = []
        for m in st.session_state.messages[:-1]:
            history.append({"role": m["role"], "content": m["content"]})

        with st.chat_message("assistant"):
            result = None
            assistant_error = False
            with st.spinner("Thinking…"):
                try:
                    result = agent.run_turn(
                        prompt,
                        conversation=history,
                        session_id=st.session_state.walle_session_id,
                    )
                    customer_text = result.response.strip()
                    if result.support_case_id:
                        customer_text += (
                            f"\n\n**Support case:** `{result.support_case_id}` — "
                            "save this reference for follow-up."
                        )
                    if result.return_id_created:
                        customer_text += (
                            f"\n\n**Return ID:** `{result.return_id_created}` — "
                            "use this to track your return."
                        )
                    text = customer_text
                except Exception as exc:
                    assistant_error = True
                    customer_text = (
                        "I hit a temporary issue while processing that request. "
                        "Please try again in a moment."
                    )
                    err_record = logging_jsonl.build_log_record(
                        intent_id="UI_RUNTIME_ERROR",
                        template_key="LLM_ERROR",
                        user_text=prompt,
                        refusal=False,
                        escalation=False,
                        strategy_id=strategy,
                        model=None,
                        llm_called=False,
                        llm_error_type=type(exc).__name__,
                        use_retrieval=True,
                        error_stage="ui_wrapper",
                        error_kind="frontend_exception",
                    )
                    logging_jsonl.append_jsonl(err_record)
                    text = customer_text
            st.markdown(text)
            if result is not None:
                with st.expander("Retrieval (debug)"):
                    st.markdown(
                        f"**Status:** `{result.retrieval_status or 'n/a'}` · "
                        f"**Sources:** {list(result.retrieval_sources) or '—'} · "
                        f"**Top score:** {result.retrieval_top_score if result.retrieval_top_score is not None else '—'}"
                    )
                with st.expander("Planning & memory (Phase 6)"):
                    po = "n/a" if result.planner_ok is None else str(result.planner_ok)
                    st.markdown(
                        f"**Planner OK:** `{po}` · **Plan summary (log-safe):** "
                        f"`{result.plan_summary or '—'}`"
                    )
                    if result.memory_keys_present:
                        st.json(result.memory_keys_present)
                with st.expander("Tool trace (Phase 5)"):
                    st.markdown(
                        "**Tools called:** "
                        + (", ".join(f"`{n}`" for n in result.tool_names_used) or "_none_")
                    )
                    if result.intermediate_steps_summary:
                        st.code(result.intermediate_steps_summary, language="text")

        assistant_index = sum(1 for x in st.session_state.messages if x.get("role") == "assistant")
        params_at_turn = {
            "strategy_id": str(st.session_state.walle_strategy_id),
            "k": int(st.session_state.walle_retriever_k),
            "threshold": float(st.session_state.walle_retrieval_threshold),
        }
        fb_eligible = bool(result.feedback_eligible) if result is not None else False
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": customer_text,
                "assistant_index": assistant_index,
                "params_at_turn": None if assistant_error else params_at_turn,
                "feedback_recorded": bool(assistant_error),
                "assistant_error": assistant_error,
                "feedback_eligible": False if assistant_error else fb_eligible,
            }
        )


if __name__ == "__main__":
    main()
