# Phase 7 — Adaptive behaviour (findings)

## What shipped

- **Feedback signals:** Streamlit shows **thumbs up / down** and an **optional allowlisted tag** only on **conclusion-eligible** turns, and only on the **latest** eligible assistant message in the chat. Eligibility: support case or return created in that turn; a **successful `get_order`** tool observation (OMS JSON with `order_id`, `ok` not false); safety refusal; or (when none of those apply) the model appended a stripped footer line `WALLE_FEEDBACK_JSON:{"eligible":true}`. Tags remain `too_verbose`, `not_helpful`, `unclear_policy`, `issue_partially_resolved`, `need_human_agent`, or none. No free-text feedback is collected (**G2**).
- **Persistence:** Session-scoped events are appended under the anonymous `walle_session_id` in `src/walle/feedback_store/session_feedback.json` (configurable via `WALLE_FEEDBACK_SESSION_PATH`). Global up/down totals and per-strategy counts live in `global_aggregate.json` (`WALLE_FEEDBACK_GLOBAL_PATH`).
- **Adaptation:** A deterministic rule engine ([`walle/adaptation_rules.py`](walle/adaptation_rules.py)) updates **effective** `Top-k`, **Relevance threshold**, and **Prompt strategy** (only among `cot_light`, `structured`, `safety_first` for automatic moves—**never** auto-selecting `minimal`). Thumbs down on `minimal` raises the floor to `safety_first`. Effective values live in **Streamlit session state** and drive the same sliders the agent uses.
- **New sessions:** `recommended_defaults_from_global` seeds starting sliders from aggregate feedback (cold start uses product defaults).

## Rule → effect (summary)

| Signal | Typical effect |
| --- | --- |
| Thumbs down | +0.02 relevance threshold; move auto strategy one step toward `safety_first` when applicable |
| Two consecutive thumbs down (session) | Decrease top-k by 1 |
| Thumbs up | −0.02 threshold; +1 top-k; move auto strategy one step toward `cot_light` when applicable |
| Tag `too_verbose` | −1 top-k; nudge strategy toward more concise preset |
| Tag `not_helpful` | +0.02 threshold |
| Tag `unclear_policy` | +1 top-k; −0.01 threshold |

All changes are clamped (k ∈ [1, 8], threshold ∈ [0.0, 0.9]).

## Before / after (illustrative)

1. **Baseline:** New Streamlit session after several global thumbs-down events may start with a **higher** default relevance threshold and `safety_first` (see `recommended_defaults_from_global` when `total_down / (up+down) > 0.35`).
2. **Within session:** User gives **two thumbs down** on consecutive replies: threshold rises twice and top-k may drop by one—visible in the sidebar **Adaptive behaviour (Phase 7)** expander vs **Session baseline** (captured at session start or after **Clear chat**).

## Limitations

- **Local-only aggregates** — not a multi-tenant product analytics pipeline.
- **Cold start** — fewer than three global feedback events ignore aggregate skew.
- **No LLM interpretation** of feedback — rules are fixed for auditability.
- **Streamlit session state** — clearing browser storage resets UI; JSON files on disk retain global counts.
- **Soft closures** — if the model omits the footer and no case/return/**get_order** success path ran, the customer will not see thumbs until a later eligible turn.

## Reproduce (gated UI)

1. Ask a generic policy question; if the model ends with the footer line (stripped in UI), thumbs appear on that bubble only.
2. Open a support case or return via tools; thumbs appear without the footer (`AgentResult.feedback_eligible` from tools). After a **successful `get_order`**-backed status reply, thumbs appear without the footer as well.
3. Send a follow-up message; thumbs move to the new latest eligible assistant reply only.

## Tests

```bash
PYTHONPATH=src .venv/bin/python -m unittest discover -s src/tests -p 'test_*.py' -v
```
