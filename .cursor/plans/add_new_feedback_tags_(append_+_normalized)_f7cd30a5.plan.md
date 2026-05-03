---
name: Add New Feedback Tags (Append + Normalized)
overview: Update Phase 7 feedback tag schema to include three new tags (without removing existing tags), store normalized literals, and keep UI labels human-friendly while preserving current adaptation behavior and test coverage.
todos: []
isProject: false
---

# Add New Feedback Tags (Append + Normalized)

## Scope

Apply a small, consistent schema update so these new tags are supported end-to-end:
- "issue partially resolved"
- "not_helpful" (already exists; keep)
- "I need a human-agent"

Per your choice:
- Keep existing tags (append, do not remove).
- Store normalized literal values in code/storage.

## Planned changes

- Update the allowlisted tag type in [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/walle/adaptation_rules.py`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/walle/adaptation_rules.py):
  - Expand `FeedbackTag` literals to include normalized forms:
    - `issue_partially_resolved`
    - `need_human_agent`
  - Keep current literals (`none`, `too_verbose`, `not_helpful`, `unclear_policy`).
  - Extend `feedback_event_from_dict(...)` allowlist to accept the new normalized values.
  - Add deterministic handling in `compute_next_params(...)` for the new tags (simple, auditable rules).

- Update tag options and label mapping in [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/frontend/app.py`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/frontend/app.py):
  - Add normalized options to the selectbox values.
  - Add user-facing labels:
    - `issue_partially_resolved` -> "Issue partially resolved"
    - `need_human_agent` -> "I need a human-agent"
  - Keep current options and labels unchanged.

- Ensure persistence remains compatible in [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/walle/feedback_persistence.py`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/walle/feedback_persistence.py):
  - No schema migration needed (JSON events are already dictionary-based).
  - Confirm load path still round-trips new normalized tags via `feedback_event_from_dict`.

- Extend tests in [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/tests/test_phase7_adaptation.py`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/tests/test_phase7_adaptation.py):
  - Add round-trip coverage for the two new normalized tags.
  - Add behavior assertions for adaptation effects of those tags.
  - Keep existing tests green.

## Validation

- Run Phase 7 tests:
  - `PYTHONPATH=src .venv/bin/python -m unittest discover -s src/tests -p 'test_*.py' -v`
- Manual sanity in Streamlit:
  - Verify new labels appear in tag dropdown.
  - Submit feedback with each new tag and confirm adaptation explanation reflects the applied rule.

## Notes

- This is intentionally additive; no existing tag semantics are removed.
- Stored values remain normalized for consistency with existing schema and auditability.