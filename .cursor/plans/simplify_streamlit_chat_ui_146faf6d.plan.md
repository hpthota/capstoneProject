---
name: Simplify Streamlit Chat UI
overview: Convert the Streamlit app to a plain conversation chatbot by removing sidebar user controls and advanced diagnostics while preserving core RAG behavior and safe defaults; remove unused tuning-memory artifact references.
todos:
  - id: remove-sidebar-controls
    content: Remove Streamlit sidebar tuning/session controls and hardwire app runtime settings to AppConfig defaults.
    status: completed
  - id: plain-chat-session
    content: Use browser-local session state for conversation identity with plain chat UI and optional simple clear-chat action.
    status: completed
  - id: remove-debug-ui
    content: Remove retrieval diagnostics/tuning displays from the Streamlit interface.
    status: completed
  - id: remove-tuning-memory-artifact
    content: Delete data/chat_memory_tuning.json and remove any residual references if found.
    status: completed
  - id: validate-no-regression
    content: Validate app startup/chat flow and run diagnostics on changed files to ensure no regressions.
    status: completed
isProject: false
---

# Simplify Streamlit to Plain Chatbot

## Goal
Turn the Streamlit screen into a plain conversation chatbot (no user tuning controls), while preserving existing answer quality, memory persistence behavior, and runtime safety checks.

## Confirmed Requirements
- Session handling: **per-browser session via `st.session_state` only** (no user-entered session ID).
- Advanced UI: **remove all diagnostics/tuning controls from the UI**.
- Cleanup: remove associated file `data/chat_memory_tuning.json` and related references.

## Implementation Plan

### 1) Remove sidebar controls from Streamlit UI
- Update [`app.py`](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/app.py):
  - Remove the entire sidebar settings block (`Session ID`, paths, thresholds, rewrite toggle, retries, timeout, diagnostics toggle).
  - Keep only core page title and chat interface.
  - Replace user-provided runtime parameters with fixed values sourced from `AppConfig`.

### 2) Keep plain conversation behavior with browser-local session state
- In [`app.py`](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/app.py):
  - Generate/use a session key stored in `st.session_state` (single browser session identity, not user input).
  - Keep in-page message rendering via `messages_by_session` so conversation UX remains intact.
  - Keep a simple “clear conversation” action in main chat area (optional minimal control) without exposing system parameters.

### 3) Remove diagnostics/tuning presentation paths from UI
- In [`app.py`](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/app.py):
  - Remove `debug_retrieval` checkbox and diagnostics expanders.
  - Continue calling `bot.ask(...)` normally; do not display retrieval internals.
  - Keep top-level error behavior unchanged (`OPENAI_API_KEY` guard).

### 4) Preserve feature parity by using existing defaults
- Keep construction of `RAGChatAssistant` using existing defaults from [`src/rag_assistant/config.py`](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/config.py):
  - `index_path`, `memory_path`, thresholds, retry/timeouts, rewrite toggle, memory window.
- Ensure no behavioral drift in retrieval, fallback, citation, or memory logic (all still in backend modules, untouched).

### 5) Remove associated tuning-memory artifact
- Delete [`data/chat_memory_tuning.json`](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/data/chat_memory_tuning.json).
- Verify no code/docs reference this file (search + clean stale references only if present).
- Keep `.gitignore` clean and consistent (remove entry only if it becomes unused by project convention).

### 6) Validation and safety checks
- Run a quick static sanity pass on changed files:
  - Streamlit app imports/variables are all used.
  - App starts without sidebar controls and supports basic send/receive loop.
  - Clearing conversation does not break persisted backend memory writes.
- Run lints/diagnostics for edited files and fix any introduced issues.

## Risk Controls
- Minimize scope to UI-only simplification (`app.py`) plus targeted artifact cleanup.
- Do not change core RAG modules (`chat.py`, `retrieval.py`, `memory.py`, `citations.py`) to avoid regression.
- Keep existing default config contract in `AppConfig` so CLI/evaluator behavior remains unaffected.

## Files Expected to Change
- [`app.py`](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/app.py)
- [`data/chat_memory_tuning.json`](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/data/chat_memory_tuning.json) (delete)
- Potentially [`README.md`](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/README.md) only if UI instructions currently mention removed controls.