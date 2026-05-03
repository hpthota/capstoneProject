---
name: Phase 7 Adaptive Behaviour
overview: Implement Phase 7 by adding non-PII feedback capture (thumbs + optional allowlisted tags), persisting session-scoped signals plus global aggregates, and driving deterministic auto-tuning of retrieval parameters and prompt strategy—with Streamlit state as the source of truth for effective slider values, documentation of rules, and tests for the adaptation engine.
todos:
  - id: rules-engine
    content: "Add adaptation_rules.py: FeedbackEvent, clamps, strategy floor (safety_first), compute_next_params + global merge with tests."
    status: completed
  - id: persistence
    content: "Add feedback_persistence.py: session JSON by walle_session_id, global aggregate JSON, env paths, file lock + corrupt backup (mirror persistent_memory)."
    status: completed
  - id: streamlit-ui
    content: "Extend frontend/app.py: session_state for effective k/threshold/strategy; seed new sessions from global defaults; thumbs/tags; adaptation expander + rerun on feedback."
    status: completed
  - id: docs
    content: Add phase7_findings.md; update phases.md, README.md, Walle.md, projectDetail.md for Phase 7 + G2.
    status: completed
  - id: tests
    content: Add test_phase7_adaptation.py covering rules, aggregates, and strategy floor.
    status: completed
isProject: false
---

# Phase 7 — Adaptive behaviour (implementation plan)

## Context (locked in)

- **Roadmap** ([`src/phases.md`](src/phases.md)): feedback signals, persistence, behaviour change, before/after demo, explanation of adaptation logic.
- **Product constraints** ([`src/projectDetail.md`](src/projectDetail.md) G2): do not persist PII or full transcripts in new stores; keep feedback records **allowlisted** (ratings, enums, indices, strategy/params used)—no free-text “why” fields unless you later add strict redaction (out of scope for this plan: use **fixed tag chips** only).
- **Your choices**: **both** session + global persistence; **auto_params** — automatically adjust retrieval knobs and/or prompt strategy from feedback-derived rules.
- **Existing integration points**: [`src/walle/agent.py`](src/walle/agent.py) builds `system_context` from `PromptStrategy` + RAG + tool grounding + Phase 6 block; [`src/frontend/app.py`](src/frontend/app.py) owns sidebar sliders and calls `agent.set_strategy` / `agent.set_retrieval_params` each run.

## Design resolution: Streamlit vs agent parameters

Sliders currently drive `retriever_k` and `retrieval_threshold` on every rerun. To implement **auto_params** without fighting the UI:

- Treat **`st.session_state` as canonical** for effective `retriever_k`, `retrieval_threshold`, and optionally `strategy` after adaptation.
- On each feedback submit, run a **pure function** `compute_adapted_params(previous_effective, feedback_event, session_rollups, global_rollups) -> new_effective` (clamped to valid ranges), write results into `st.session_state`, `st.rerun()`.
- **Global rollups** update a small JSON file (e.g. under `src/walle/feedback_store/` gitignored, analogous to [`src/walle/persistent_memory.py`](src/walle/persistent_memory.py) pattern: path via env var, file lock, corrupt-file backup).
- **New chat sessions**: on first page load (or when `walle_session_id` is created), **seed** slider-backed session state from `global_rollups.recommended_defaults` if present, else hardcoded defaults—so global learning affects **defaults for new UUIDs**, while the current session still has session-local momentum from recent thumbs.

```mermaid
flowchart LR
  subgraph ui [Streamlit]
    Sliders[slider state]
    Thumbs[thumbs plus tags]
  end
  subgraph stores [Persistence]
    Sess[session feedback JSON]
    Glob[global aggregate JSON]
  end
  Thumbs --> Adapt[adaptation_rules.py]
  Adapt --> Sliders
  Adapt --> Sess
  Adapt --> Glob
  Sliders --> AgentRun[Agent.run_turn]
```

## Implementation outline

### 1. Core types and rule engine (unit-testable)

- Add [`src/walle/adaptation_rules.py`](src/walle/adaptation_rules.py) (name flexible) containing:
  - **Dataclasses** for `FeedbackEvent` (e.g. `rating: Literal["up","down"]`, `tag: Literal["too_verbose", ...] | None`, `message_index: int`, `strategy_id_at_turn`, `k_at_turn`, `threshold_at_turn`) — all non-sensitive.
  - **`compute_next_params(...)`** and **`merge_global_aggregate(...)`** with explicit clamps: `k in [1,8]`, threshold in `[0.0, 0.9]`, strategy restricted to ids from [`src/walle/prompts.py`](src/walle/prompts.py) `all_strategies()`.
  - **Documented rules** in code comments + markdown (e.g. “two consecutive downs in-session → +0.02 threshold”; “tag `too_verbose` → prefer `minimal` or lower k”—exact formulas to be chosen for clarity over sophistication).

### 2. Session + global persistence

- Add [`src/walle/feedback_persistence.py`](src/walle/feedback_persistence.py) (or split two small modules) mirroring Phase 6 patterns from [`src/walle/persistent_memory.py`](src/walle/persistent_memory.py):
  - Session file keyed by `walle_session_id`: append-only list or capped ring of `FeedbackEvent` dicts.
  - Global aggregate: totals, per-strategy up/down counts, EWMA or simple bias fields used only to compute `recommended_defaults` for **new** sessions.
  - Env vars e.g. `WALLE_FEEDBACK_SESSION_PATH`, `WALLE_FEEDBACK_GLOBAL_PATH` with sensible defaults under a gitignored dir.

### 3. Streamlit UX (feedback signals)

- Extend [`src/frontend/app.py`](src/frontend/app.py):
  - After rendering each **assistant** message that came from a successful `run_turn`, show **thumbs up / down** and **optional tag** `st.pills` or `st.selectbox` with fixed labels (no open text area).
  - On click, append event to session store, update global aggregate, run `compute_next_params`, update `st.session_state` keys used for sliders/strategy, set a short `st.session_state["phase7_last_adaptation_explanation"]` string for the sidebar or an expander.
  - Add expander **“Adaptive behaviour (Phase 7)”** showing: last explanation, current effective params vs “baseline at session start” for **before/after** narrative.

**Note:** Streamlit reruns top-to-bottom; persist “which message index” in `messages` list (e.g. `assistant_turn_index`) so feedback attaches to the correct turn without storing message bodies in the feedback file (only integer index + params snapshot).

### 4. Agent / logging touchpoints (minimal)

- Optionally extend [`src/walle/agent.py`](src/walle/agent.py) `AgentResult` with **optional** fields: `adaptation_explanation: str | None`, `effective_retrieval_k: int | None` — only if the UI prefers to read from `AgentResult` instead of session_state. **Prefer keeping adaptation outside `Agent`** to avoid duplicating slider logic; the plan default is **UI-owned params** unless you want JSONL to record post-adaptation k/threshold (then log from `app.py` after `set_retrieval_params`).

- If JSONL should reflect Phase 7: extend [`src/walle/logging_jsonl.py`](src/walle/logging_jsonl.py) only when you pass optional kwargs from the UI layer (or add a small `log_feedback_adaptation` helper) — keep log rows PII-safe (counts/tags only).

### 5. Evidence and capstone docs (required by workspace rules)

- Add [`src/phase7_findings.md`](src/phase7_findings.md): before/after scenario (same canned query, different feedback history), table of rule → effect, known limitations (cold start, no cross-user learning, local file only).
- Update [`src/phases.md`](src/phases.md) Phase 7 section with a short “Implemented” checklist pointing to code + findings.
- Update [`src/README.md`](src/README.md) Phase 7 section (mirror Phase 6 structure: behaviour, code paths, env vars, tests).
- Update [`src/Walle.md`](src/Walle.md) / [`src/projectDetail.md`](src/projectDetail.md) with **one short subsection** each on adaptive feedback and G2-safe storage (no scope creep into LangGraph).

### 6. Tests

- Add `src/tests/test_phase7_adaptation.py` (or adjacent to existing `test_phase6*.py` layout): pure tests for `compute_next_params` / aggregate merge (consecutive downs, tag interactions, clamps, strategy boundaries).
- Optional: thin UI-less test that simulates a sequence of feedback dicts and asserts resulting params.

## Out of scope (unless you later expand)

- LLM-based interpretation of feedback.
- Server-side multi-user feedback APIs.
- Storing user query text with feedback events.

## Risk / mitigation

- **Slider/widget drift:** initialise all Phase-7-related `st.session_state` keys once (same pattern as `walle_session_id`) so `st.slider` `value` does not reset feedback-driven state on unrelated reruns.
- **Safety:** auto-switching away from `safety_first` must be **disallowed** or tightly capped (e.g. only move among `minimal` / `structured` / `cot_light`, never below `safety_first` as minimum bar)—encode in `adaptation_rules.py` explicitly.
