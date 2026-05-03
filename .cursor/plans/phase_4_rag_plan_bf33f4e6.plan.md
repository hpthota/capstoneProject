---
name: Phase 4 RAG Plan
overview: Implement Phase 4 (knowledge and retrieval) for WALLE using OpenAI embeddings, a FAISS-backed index over `Policy Documents/`, RAG-only system prompts when retrieval is on, comparison tooling, missing-context handling, tests, and documentation per repo rules.
todos:
  - id: deps-faiss
    content: Add faiss-cpu + numpy; document OPENAI_EMBEDDING_MODEL in walle README
    status: pending
  - id: chunk-embed-index
    content: Implement chunking, OpenAI embedding batching, FAISS build/load + PolicyRetriever
    status: pending
  - id: agent-rag-only
    content: "Agent: retrieval flag, RAG-only system prompt path, graceful no-match handling, logging fields"
    status: pending
  - id: ui-cli
    content: Streamlit sidebar toggle + CLI flags for retrieval on/off
    status: pending
  - id: compare-script
    content: compare_retrieval.py + phase4_retrieval_comparison.md output
    status: pending
  - id: tests
    content: Fake retriever tests + chunker/FAISS unit tests
    status: pending
  - id: readme-phases
    content: src/README.md phase sections + walle README Phase 4
    status: pending
isProject: false
---

# Phase 4: Knowledge and Retrieval (FAISS + RAG-only)

## Context

- Roadmap tasks are in [src/phases.md](src/phases.md) under **Phase 4**.
- Current stack: [src/walle/agent.py](src/walle/agent.py) runs safety pre-check, builds `messages` with `PromptStrategy.system_prompt` from [src/walle/prompts.py](src/walle/prompts.py), then [src/walle/llm_client.py](src/walle/llm_client.py) `OpenAIChatClient.complete()`.
- Policy text today is **not** RAG: `_load_fixed_excerpt()` + `_POLICY_CONTEXT` bake short fixed lines into every strategy’s system prompt. Your choice **RAG-only** means: when retrieval mode is enabled, strategies should **omit** that fixed excerpt block and rely on **retrieved chunks** (plus unchanged safety/behavior rules in the system prompt).

## Architecture

```mermaid
flowchart LR
  subgraph ingest [Offline index]
    Docs[Policy Documents txt]
    Chunk[Chunker]
    Emb[OpenAI embeddings API]
    FAISS[FAISS index + chunk metadata]
    Docs --> Chunk --> Emb --> FAISS
  end
  subgraph online [Per turn]
    Q[User query]
    Qe[Query embedding]
    TopK[TopK search]
    Ctx[Format context block]
    LLM[Chat completion]
    Q --> Qe --> TopK
    FAISS --> TopK
    TopK --> Ctx --> LLM
  end
```

## Dependencies

- Add **`faiss-cpu`** and **`numpy`** to [requirements.txt](requirements.txt) (FAISS chosen per your **1B**).
- Reuse **`openai`** for embeddings (e.g. `text-embedding-3-small` via env `OPENAI_EMBEDDING_MODEL`, default sensible).

## Corpus and chunking

- **Corpus**: all `*.txt` under repo-root [Policy Documents/](Policy Documents/) (same source family already referenced in `prompts.py`).
- **Chunking**: deterministic, test-friendly — e.g. split on blank lines / `\n\n`, cap chunk size in characters (and optionally merge tiny fragments) so chunks align with policy sections. Store per-chunk metadata: `source_file`, `chunk_id`, optional `title` from first line if present.
- **Index artifact**: write under `src/walle/data/` (or `src/walle/.index/`) e.g. `policy.faiss` + `policy_chunks.jsonl` (or a single `.npz` + sidecar) so the Streamlit app and CLI can load without re-embedding every process **if** the index exists and corpus hash matches; document rebuild command.

## Embedding and FAISS layer

- New small module(s) under `src/walle/`, e.g. `embeddings.py` (batched `client.embeddings.create`) and `retrieval_faiss.py`:
  - `build_index(policy_dir, out_dir)` — chunk, embed, normalize vectors (for inner-product = cosine if normalized), `faiss.IndexFlatIP` or `IndexFlatL2` with consistent normalization.
  - `PolicyRetriever` class: `embed_query(text)`, `search(query, k)`, returns list of `{score, text, metadata}`.
- **API key**: same pattern as chat — env + optional Streamlit secrets bootstrap (mirror [src/walle/llm_client.py](src/walle/llm_client.py) / [src/walle/local_secrets.py](src/walle/local_secrets.py) if used).

## Agent integration (RAG-only when on)

- Extend `Agent.__init__` with optional `retriever: PolicyRetriever | None` and `use_retrieval: bool` (or a single `retrieval_mode: off|on`).
- **`use_retrieval=False`**: keep current behavior (fixed `_POLICY_CONTEXT` in strategies as today) for baseline / grading “without retrieval.”
- **`use_retrieval=True`**: build system prompt from a **RAG variant** of each strategy: **strip** `_POLICY_CONTEXT` / excerpt injection; add instructions that the model must treat the following **retrieved snippets** as the only policy detail, not live account data; inject top‑`k` chunks as a clearly delimited block (e.g. after system rules, or as a synthetic `user`/`system` “context” message — pick one pattern and use it consistently).
- **Ordering**: retain existing flow — `safety.precheck_user_input` first; only if not blocked, run retrieval (when enabled), assemble messages, then LLM.
- **Missing / low-quality retrieval**: if no index file, embedding API failure, or top score below a configurable threshold / empty corpus:
  - Respond with a **graceful** template (extend [src/walle/templates.py](src/walle/templates.py)): e.g. “I don’t have matching policy passages right now; here’s what I can still say…” + still enforce no fabrication rules; optionally fall back to **minimal** non-policy guidance only (no invented policy details).

## Observability

- Extend [src/walle/logging_jsonl.py](src/walle/logging_jsonl.py) `build_log_record` (optional fields): `retrieval_enabled`, `retrieval_k`, `top_score`, `chunk_ids` or source filenames (no full chunk text in logs to avoid bloat/PII duplication — hashes/ids only).

## UI and CLI

- [src/frontend/app.py](src/frontend/app.py): sidebar toggle “Use policy retrieval (RAG)” and optional `k` slider; on toggle, recreate or reconfigure `st.session_state.agent` so baseline vs RAG is obvious.
- [src/walle/cli.py](src/walle/cli.py): flags `--no-retrieval` / `--retrieval` (default document in README).

## “Compare with and without retrieval”

- New script `src/walle/scripts/compare_retrieval.py` (pattern from [src/walle/scripts/compare_prompts.py](src/walle/scripts/compare_prompts.py)): fixed list of eval prompts ([src/walle/data/eval_prompts.txt](src/walle/data/eval_prompts.txt) or inline), run each with retrieval off vs on, write markdown artifact e.g. `src/phase4_retrieval_comparison.md` (stub if no API key, like Phase 3).

## Tests

- [src/walle/tests/test_agent.py](src/walle/tests/test_agent.py): inject a **fake retriever** returning canned chunks; assert that when `use_retrieval=True`, `messages` passed to `_FakeLLM.complete` contain the chunk text and **do not** contain a known substring from `_POLICY_CONTEXT` fixed excerpts (proves RAG-only path).
- Unit tests for chunker (deterministic splits) and optional small FAISS round-trip on synthetic 2D vectors (no network) if feasible.

## Documentation (required)

- Update [src/walle/README.md](src/walle/README.md) with a **Phase 4** section: FAISS index build command, env vars (`OPENAI_EMBEDDING_MODEL`, paths), how to run comparison script, Streamlit toggle behavior, limitations.
- Per workspace rule [.cursor/rules/capstone.mdc](.cursor/rules/capstone.mdc): add or update [src/README.md](src/README.md) with **separate sections per phase** (at minimum Phase 3 summary pointer + new Phase 4 section). If `src/README.md` does not exist, create it as an index linking to `walle/README.md` and phase artifacts.

## Risks / notes

- **FAISS + macOS**: `faiss-cpu` is usually fine via pip; if install fails on Apple Silicon, document fallback (e.g. conda) or switch to `lightweight` cosine — only if you hit install issues during implementation.
- **Workspace path** showed as unset in a reminder; when implementing, confirm repo root paths for `Policy Documents/` resolution (today `_REPO_ROOT = Path(__file__).resolve().parents[2]` in `prompts.py` — keep one canonical `_REPO_ROOT` helper to avoid drift).
