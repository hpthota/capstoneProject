---
name: walle phase 4 rag
overview: "Add a real RAG pipeline to WALLE: ingest 6 Walmart policy files into a persistent Chroma index via LangChain + OpenAI embeddings, inject retrieved chunks (always-on) into every LLM turn with citations, handle no-hit cases, and produce a RAG-on vs RAG-off comparison report."
todos:
  - id: deps
    content: Add LangChain + Chroma deps to requirements.txt and update .gitignore for persisted index
    status: pending
  - id: rag_pkg
    content: "Create src/walle/rag/ package: config, loader, chunker, indexer, retriever"
    status: pending
  - id: build_script
    content: Add src/walle/scripts/build_rag_index.py (idempotent build via content hash)
    status: pending
  - id: prompts_refactor
    content: "Refactor src/walle/prompts.py: introduce build_system_prompt(strategy, retrieved_context, no_hit) and remove import-time excerpt injection"
    status: pending
  - id: agent_wire
    content: Wire retrieve-then-read into src/walle/agent.py with rag_enabled flag, citations, no_hit handling, and retriever failure fallback
    status: pending
  - id: logging
    content: Extend logging_jsonl.build_log_record with rag_used, n_chunks, top_score, citation_sources (filenames only)
    status: pending
  - id: surfaces
    content: Update src/walle/cli.py (--no-rag, print citations) and src/frontend/app.py (RAG toggle, citations, no-hit warning)
    status: pending
  - id: eval
    content: Add compare_rag.py, extend eval_prompts with 3 policy-specific queries, generate src/phase4_rag_comparison.md
    status: pending
  - id: tests
    content: "Add src/walle/tests/test_rag.py using injected fake embedder (offline): chunker, top-1 source, no_hit, citation formatting"
    status: pending
  - id: docs
    content: Write src/phase4_findings.md, update src/walle/README.md, and create src/README.md with Phase 1-4 sections per workspace rule
    status: pending
isProject: false
---


## Scope (Phase 4)

Per `phases.md`: embeddings, semantic search, RAG, chunking, vector store, retrieval-quality testing, and evidence that retrieval improves over the no-RAG baseline. Tool calling stays in Phase 5.

Stack: `langchain`, `langchain-openai` (`OpenAIEmbeddings`, model `text-embedding-3-small`), `langchain-chroma` (persistent `Chroma`). Chat completion stays on the existing [src/walle/llm_client.py](src/walle/llm_client.py) (plain `openai` SDK) to keep blast radius small; only the retriever is LangChain.

## Data flow

```mermaid
flowchart LR
  U[User message] --> S[safety.precheck_user_input]
  S -->|blocked| T[templates response]
  S -->|ok| R[rag.retriever.retrieve top-k]
  R --> G{max score >= threshold?}
  G -->|yes| B["build_system_prompt(strategy, retrieved)"]
  G -->|no| B2["build_system_prompt(strategy, no_hit=True)"]
  B --> L[OpenAIChatClient.complete]
  B2 --> L
  L --> A[AgentResult + citations]
```

## New files

- [src/walle/rag/__init__.py](src/walle/rag/__init__.py), [src/walle/rag/config.py](src/walle/rag/config.py) — paths, `CHUNK_SIZE=600`, `CHUNK_OVERLAP=100`, `TOP_K=4`, `MIN_SIMILARITY=0.35`, embedding model id.
- [src/walle/rag/loader.py](src/walle/rag/loader.py) — walks `Policy Documents/` (repo root), reads `.txt` and `.md`, returns `(source_name, text)` pairs. Skips files starting with `Source:` / `Title:` consistently with current `prompts.py` conventions.
- [src/walle/rag/chunker.py](src/walle/rag/chunker.py) — wraps `RecursiveCharacterTextSplitter` with heading-aware separators (`\n#`, `\n##`, blank line, sentence).
- [src/walle/rag/indexer.py](src/walle/rag/indexer.py) — `build_or_load(persist_dir, force=False)`; uses a content hash file (`.index_hash`) so rebuilds are idempotent. Adds metadata `{source, chunk_id, section}`.
- [src/walle/rag/retriever.py](src/walle/rag/retriever.py) — `Retriever` class with `.retrieve(query) -> list[RetrievedChunk]` returning `text`, `source`, `score` (cosine similarity from Chroma distance). Exposes `format_context(chunks) -> (context_block, citations)`.
- [src/walle/scripts/build_rag_index.py](src/walle/scripts/build_rag_index.py) — one-shot CLI to (re)build the index.
- [src/walle/scripts/compare_rag.py](src/walle/scripts/compare_rag.py) — runs each eval prompt twice (`rag_enabled` on/off) against the default `safety_first` strategy; writes [src/phase4_rag_comparison.md](src/phase4_rag_comparison.md) with columns: query, no-RAG reply, RAG reply, citations, `no_hit`.
- [src/walle/tests/test_rag.py](src/walle/tests/test_rag.py) — unit tests with an **injected fake embedder** (deterministic hashing) so tests run offline: verifies chunker, top-1 source mapping for 5–6 policy queries, `no_hit` below threshold, and citation formatting.
- [src/phase4_findings.md](src/phase4_findings.md) — findings doc matching the tone of [src/phase3_findings.md](src/phase3_findings.md).

## Changes to existing files

- [src/walle/prompts.py](src/walle/prompts.py) — stop baking `_POLICY_CONTEXT` into the strategy at import time. Replace with a pure function `build_system_prompt(strategy, *, retrieved_context: str | None, no_hit: bool) -> str`. When `retrieved_context` is provided, append a clearly delimited "Retrieved policy context (source + excerpts — cite sources verbatim, do not invent)" block and drop the hard-coded first-5-lines excerpts. When `no_hit=True`, append an explicit "No matching policy was retrieved for this question; if the customer asks about policy, say so and do not invent one." note. Strategy texts stay otherwise unchanged so Phase 3 A/B comparisons remain valid.
- [src/walle/agent.py](src/walle/agent.py) — `Agent.__init__` gains `rag_enabled: bool = True` and `retriever: Retriever | None = None` (lazy-built from `rag.retriever.build_default_retriever()` when `rag_enabled`). `run_turn` performs retrieval after the safety gate, builds the system prompt via `build_system_prompt`, and populates new `AgentResult` fields: `rag_used: bool`, `no_hit: bool`, `citations: list[str]`, `top_score: float | None`. On retriever failure (network/API), falls back to `rag_used=False` with a logged warning rather than failing the turn.
- [src/walle/cli.py](src/walle/cli.py) — add `--no-rag` flag and print citations after the reply.
- [src/frontend/app.py](src/frontend/app.py) — sidebar toggle "Use retrieval (RAG)", render citations under the assistant reply as `Sources: file1.txt, file2.md`, and show a small "no policy match" warning on `no_hit`.
- [src/walle/logging_jsonl.py](src/walle/logging_jsonl.py) — `build_log_record` accepts optional `rag_used`, `n_chunks`, `top_score`, `citation_sources` (filenames only — no chunk text, preserving "no PII in logs").
- [requirements.txt](requirements.txt) — add `langchain>=0.3`, `langchain-openai>=0.3`, `langchain-chroma>=0.2`, `chromadb>=0.5`, `tiktoken>=0.7`.
- [.gitignore](.gitignore) — add `src/walle/rag/chroma/` and `*.index_hash`.
- [src/walle/README.md](src/walle/README.md) — add a Phase 4 section with build/run instructions.
- [src/README.md](src/README.md) — does not yet exist; create it with Phase 1–4 sections (required by workspace rule: "Update README.md in src keeping the phases under separate sections").

## Missing-information handling

Deterministic, not LLM-discretion:
1. Chroma returns `distance`; convert to similarity `s = 1 - distance` (cosine).
2. If `max(s) < MIN_SIMILARITY` → `no_hit = True`, context block is omitted, and the no-hit note is appended to the system prompt.
3. `safety_first` already instructs "say you cannot look up / do not invent"; combined with the no-hit note this gives a grounded refusal.

## Evaluation (the Phase 4 evidence)

Generated by `compare_rag.py` over [src/walle/data/eval_prompts.txt](src/walle/data/eval_prompts.txt) plus 3 new policy-specific prompts I'll append (e.g. "What is the return window for electronics?", "How long does a Walmart marketplace refund take?", "Can I cancel an order after it ships?"). Report `src/phase4_rag_comparison.md` lists, per query: no-RAG reply, RAG reply, top-1 source, `no_hit` flag. Test harness `test_rag.py` asserts retrieval quality without needing the OpenAI API.

## Non-goals for this phase

- No LLM-callable `search_policy` tool (Phase 5).
- No LangGraph / node orchestration (Phase 6+ territory).
- No swap of chat completions to `ChatOpenAI` — keeps Phase 3 tests untouched.
