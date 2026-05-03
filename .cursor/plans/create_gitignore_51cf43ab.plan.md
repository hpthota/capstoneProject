---
name: Create Gitignore
overview: Add a new project-level .gitignore tailored to this Python RAG assignment so generated files and local secrets are excluded while required submission artifacts remain tracked.
todos:
  - id: add-gitignore-file
    content: Create a new root .gitignore with Python, env, generated data, and eval artifact ignore rules.
    status: completed
  - id: verify-submission-artifacts
    content: Ensure required dataset/source files remain tracked and are not accidentally ignored.
    status: completed
isProject: false
---

# .gitignore Creation Plan

## Goal

Create a clean, submission-friendly `.gitignore` at the project root.

## Current State

- No existing `.gitignore` found in the project root.
- Project includes runtime/generated artifacts in `data/` and Python cache outputs that should be ignored.

## File To Add

- `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/.gitignore](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/.gitignore)`

## Planned Ignore Rules

- **Python cache/build**
  - `__pycache__/`, `.pycache/`, `*.pyc`
- **Virtual environment and secrets**
  - `.venv/`, `.env`
- **Generated retrieval artifacts**
  - `data/faiss_index/`
- **Runtime chat/eval memory files**
  - `data/chat_memory.json`
  - `data/chat_memory_tuning.json`
  - `data/eval_chat_memory.json`
- **Generated eval reports**
  - `data/eval_reports/`

## Keep Tracked (Not Ignored)

- `data/documents/`
- `data/sources.md`
- `data/eval_cases.json`
- Source code and README files

## Validation

- Confirm `.gitignore` exists at root.
- Confirm rules align with assignment submission needs (source inputs kept, generated artifacts ignored).

