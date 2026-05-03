---
name: Feedback gating hybrid
overview: "Gate Phase 7 thumbs UI so it appears only on turns deemed a logical conclusion: first use deterministic signals from the existing pipeline (tools, refusal); when those do not apply, parse a small structured footer from the model reply (stripped before display). Wire eligibility through AgentResult into Streamlit message metadata and tighten prompts accordingly. Update project docs per workspace rules."
todos:
  - id: footer-parser
    content: Add strip_feedback_eligibility_footer + tests in react_runner; integrate in _run_react_turn before normalize
    status: completed
  - id: agent-result
    content: Add AgentResult.feedback_eligible; set on all AgentResult construction paths
    status: completed
  - id: streamlit-gate
    content: Append feedback_eligible on messages; gate UI (latest-eligible-only optional); verify adaptation flush still works
    status: completed
  - id: prompts
    content: Document footer format and when to use in prompts.py + tool_grounding in agent.py
    status: completed
  - id: docs
    content: Update src/README.md, Walle.md, projectDetail.md, phases.md, phase7_findings.md per capstone rule
    status: completed
isProject: false
---

# Hybrid feedback gating (conclusion-only thumbs)

## Context

Today, [`src/frontend/app.py`](src/frontend/app.py) shows thumbs whenever an assistant message has `params_at_turn` and no error (lines 233–270). [`AgentResult`](src/walle/agent.py) already carries `support_case_id`, `return_id_created`, `refusal`, and tool metadata from [`extract_tool_metadata`](src/walle/react_runner.py) — but eligibility is never passed into the message dict.

```mermaid
flowchart LR
  subgraph today [Today]
    A[run_turn] --> B[AgentResult]
    B --> C[append message]
    C --> D[UI: all assistants]
  end
  subgraph target [Target]
    A2[run_turn] --> B2[AgentResult + feedback_eligible]
    B2 --> C2[append message.feedback_eligible]
    C2 --> D2[UI: if eligible]
  end
```

## Design decisions (locked unless you object)

- **Hybrid rule:** `feedback_eligible` is `True` if **any** of:
  1. **Deterministic:** `support_case_id` or `return_id_created` is set (successful tool outcomes already extracted in `agent.py` / `react_runner.extract_tool_metadata`).
  2. **Deterministic:** `refusal=True` on the safety pre-check path (customer got a final refusal template — optional product choice; default **include** so refusals are still rateable).
  3. **Structured model signal:** reply contains a machine-readable footer that code **parses and removes** before `normalize_react_customer_reply` / display. If parsing fails or absent, **not** eligible (safe default).

- **UI rule:** Show thumbs only when `m.get("feedback_eligible")` is true (in addition to existing checks: not recorded, has `params_at_turn`, not error). Optionally restrict to the **latest** assistant message with `feedback_eligible` to avoid multiple open rating rows after back-and-forth; recommend **latest eligible only** for cleaner UX.

## Implementation steps

### 1. Parse + strip structured footer (code)

- Add a small helper in [`src/walle/react_runner.py`](src/walle/react_runner.py) (next to `normalize_react_customer_reply`), e.g. `strip_feedback_eligibility_footer(text: str) -> tuple[str, bool]`:
  - Define one strict format (document in code comment), e.g. a final line `WALLE_FEEDBACK_JSON:{"eligible":true}` or a trailing fenced JSON block — **single line preferred** to simplify parsing and LLM compliance.
  - Return `(visible_text, eligible_from_model)`.
- Call it from [`Agent._run_react_turn`](src/walle/agent.py) **after** reading `raw_reply`, **before** `normalize_react_customer_reply`:
  - `visible, model_eligible = strip_feedback_eligibility_footer(raw_reply)`
  - Compute `feedback_eligible = bool(support_id or return_id) or model_eligible` (add `refusal` only on paths where `AgentResult` is built for pre-check if you adopt that default).
  - Pass `visible` into normalization instead of `raw_reply`.

### 2. Extend `AgentResult` and set the flag in one place

- Add field `feedback_eligible: bool` to [`AgentResult`](src/walle/agent.py) (default `False` for all construction sites).
- In `_run_react_turn`, set it from the hybrid rule above for successful ReAct paths.
- For safety block, LLM error, and iteration-limit paths, set explicitly (e.g. refusal `True`, errors `False`).

### 3. Streamlit: persist and gate UI

- When appending the assistant message in [`src/frontend/app.py`](src/frontend/app.py), set `"feedback_eligible": result.feedback_eligible` (and optionally `"feedback_eligible": False` for error rows for clarity).
- Tighten the render `if` to require `m.get("feedback_eligible")`.
- If adopting **latest eligible only**: when iterating messages, compute `last_eligible_idx` in a pre-pass or only render widgets when `i == last_idx` and eligible.

### 4. Prompt-level (alignment + format)

- In [`src/walle/prompts.py`](src/walle/prompts.py) (shared `_RAG_RULES` or each `system_prompt` as appropriate), add short instructions:
  - When the customer’s issue is **fully addressed** with no outstanding asks (and no escalation/return case was created), append **exactly** the agreed footer on its **own last line** after the customer-visible answer.
  - When the assistant still needs an order id, follow-up, or human handoff is incomplete, **do not** append `eligible:true`.
- In [`tool_grounding`](src/walle/agent.py) (or `react_runner` system template if that is where ReAct instructions live), state that **successful** `create_support_case` / `create_return_request` already imply closure from the product side — the model **should not** rely on the footer when those tools succeeded (redundant but avoids conflicting signals).

### 5. Tests

- Unit tests for `strip_feedback_eligibility_footer`: with/without footer, malformed JSON, multiline reply.
- Unit or integration test that `AgentResult.feedback_eligible` is `True` when `support_case_id` or `return_id_created` is injected (may require calling the helper / a thin wrapper with mocked `rr` if full agent test is heavy).
- Adjust any Phase 7 tests that assume thumbs on every message (grep [`src/tests`](src/tests)).

### 6. Documentation (workspace rule)

Update as required by [`.cursor/rules/capstone.mdc`](.cursor/rules/capstone.mdc):

- [`src/README.md`](src/README.md) — Phase 7 section: eligibility rules and UI behavior.
- [`src/Walle.md`](src/Walle.md), [`projectDetail.md`](projectDetail.md), [`src/phases.md`](src/phases.md) — brief note on hybrid gating.
- [`src/phase7_findings.md`](src/phase7_findings.md) — how to reproduce / observe gated feedback.

## Risks and mitigations

| Risk | Mitigation |
|------|------------|
| Model omits footer on “soft” closures | Safe default: no thumbs; customers can still use **Clear chat** / next session; you can later relax rules. |
| Footer leaks to user | Parser runs before `st.markdown`; add tests with sample outputs. |
| Multiple eligible turns | Prefer “latest eligible only” to avoid clutter. |

## Out of scope (unless you expand later)

- Second LLM call to classify “done”.
- Changing [`adaptation_rules.py`](src/walle/adaptation_rules.py) logic (only **when** feedback is collected changes, not how events tune params).
