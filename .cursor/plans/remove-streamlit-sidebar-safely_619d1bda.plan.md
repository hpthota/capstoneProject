---
name: remove-streamlit-sidebar-safely
overview: Refactor the Streamlit app to remove the sidebar while preserving all existing capabilities via main-page controls, and clean up `chat_memory_tuning.json` plus any references.
todos:
  - id: refactor-app-no-sidebar
    content: Move all sidebar controls in app.py to main-page settings UI while keeping current defaults and behavior.
    status: completed
  - id: preserve-chat-behavior
    content: Verify session state, clear-conversation, diagnostics, and bot wiring remain unchanged after UI refactor.
    status: completed
  - id: remove-tuning-artifacts
    content: Delete data/chat_memory_tuning.json and remove all repo references including .gitignore entry.
    status: completed
  - id: run-safety-checks
    content: Run lints/diagnostics and perform smoke-check validation steps for Streamlit flow.
    status: completed
isProject: false
---

# Remove Sidebar Without Feature Loss

## Confirmed Decisions

- **UI behavior (1A):** Remove the sidebar and keep all current controls accessible in the main page (for example under a `Settings` expander), so no existing capability is lost.
- **Cleanup scope (2C):** Remove `data/chat_memory_tuning.json` and also remove any references to it in repo files.

## Files to Update

- [app.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/app.py)
- [.gitignore](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/.gitignore)
- [README.md](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/README.md) (only if it contains relevant tuning-file mention)
- [data/chat_memory_tuning.json](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/data/chat_memory_tuning.json)

## Implementation Plan

1. Refactor Streamlit layout in `app.py`:
  - Replace `with st.sidebar:` block with equivalent controls in main page.
  - Preserve all existing settings variables and defaults (`session_id`, index/memory/sources paths, top-k, thresholds, query rewrite, retries, timeout, memory window, debug toggle, clear button).
  - Keep the same `get_bot(...)` call contract and downstream chat logic unchanged.
2. Preserve behavior-critical flows while moving UI controls:
  - Keep per-session message state via `messages_by_session` keyed by `session_id`.
  - Keep clear-conversation behavior intact.
  - Keep optional retrieval diagnostics rendering behavior intact.
  - Keep API key guard and stop behavior unchanged.
3. Remove associated tuning-memory artifacts:
  - Delete `data/chat_memory_tuning.json`.
  - Remove `data/chat_memory_tuning.json` from `.gitignore`.
  - Remove/adjust any docs references if found.
4. Safety verification pass:
  - Static review for variable wiring regressions after the UI move (all settings still assigned before use).
  - Run lints/diagnostics for edited files and fix straightforward issues.
  - Quick smoke-check checklist for `streamlit run app.py` path:
    - app loads without sidebar,
    - settings are available in main area,
    - chat still answers,
    - clear conversation works,
    - debug diagnostics toggle still works.

## Risk Controls

- Avoid changing retrieval/chat internals (`src/rag_assistant/`*) to minimize regression surface.
- Keep all setting names and defaults aligned with existing `AppConfig` values to preserve current behavior.
- Limit changes to UI layout and cleanup only.

