---
name: Merge src READMEs
overview: Consolidate [src/README.md](src/README.md) and [src/walle/README.md](src/walle/README.md) into a single [src/README.md](src/README.md) with clear Phase 3 / Phase 4 sections, then remove the duplicate under `walle/`.
todos:
  - id: merge-readme
    content: Rewrite src/README.md with merged sections (env table, setup, Phase 3+4, logs)
    status: completed
  - id: delete-walle-readme
    content: Delete src/walle/README.md; fix any references if grep finds them
    status: completed
isProject: false
---

# Merge WALLE documentation into one `src/README.md`

## Goal

Keep **one** README at [src/README.md](src/README.md). Remove [src/walle/README.md](src/walle/README.md). Preserve all unique content from both files without duplication-heavy command blocks.

## Proposed structure for `src/README.md`

1. **Title and scope** — One short intro: WALLE lives under [`walle/`](walle/), self-contained (no `BasicPyAgent/`), Streamlit in [`frontend/app.py`](frontend/app.py).

2. **Environment** — Use the **table** from the current [src/walle/README.md](src/walle/README.md) (`OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL`, `OPENAI_EMBEDDING_MODEL`) as the single source of truth; drop the looser bullet-only env line from the current [src/README.md](src/README.md) in favor of this table.

3. **Setup** — Single block: `pip install -r requirements.txt`, optional `source .venv/bin/activate`, optional `.streamlit/secrets.toml` (merge the Streamlit key note from `walle/README`).

4. **Phase 3 — LLM and prompt strategies** — Combine:
   - High-level bullets from current [src/README.md](src/README.md) (package capabilities, UI path).
   - **Prompt strategies table** from [src/walle/README.md](src/walle/README.md).
   - CLI examples (one consolidated `PYTHONPATH=src` block: `--help`, `--prompt`, `--list-strategies`).
   - `compare_prompts.py` → `phase3_prompt_comparison.md` (stub behavior).
   - **Tests** command (single occurrence).

5. **Phase 4 — RAG** — Combine:
   - Behavior + corpus path + `index-build` + `chroma_store/` from both (dedupe into one subsection).
   - **Implementation notes** only in `walle/README` today: `LangChainPolicyRetriever`, collection name `walle_policy`, chunking pointer to [`walle/retrieval.py`](src/walle/retrieval.py) + [`phase4_findings.md`](src/phase4_findings.md), JSONL retrieval fields.
   - CLI flags (`--no-retrieval`, `--retriever-k`, `--retrieval-threshold`) and Streamlit sidebar behavior.
   - `compare_retrieval.py` + `index-build` ordering for live evidence.

6. **Logs** — Keep the JSONL path and PII note from [src/walle/README.md](src/walle/README.md) (`src/walle/logs/interactions.jsonl`).

## File operations

| Action | Path |
|--------|------|
| Replace content | [src/README.md](src/README.md) — merged markdown as above |
| Delete | [src/walle/README.md](src/walle/README.md) |

## Verification

- Grep the repo for `walle/README` or `src/walle/README.md`; if any link exists (none found in a quick search), update it to `src/README.md`.
- Workspace rule ([.cursor/rules/capstone.mdc](.cursor/rules/capstone.mdc)) already targets `./src` README with phases in separate sections — the merged doc will keep explicit **Phase 3** and **Phase 4** headings.

## Non-goals

- No changes to application code or `pyproject`/`package` metadata unless a broken link appears after grep.
