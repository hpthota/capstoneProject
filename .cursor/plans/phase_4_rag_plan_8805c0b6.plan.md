---
name: Phase 4 RAG plan
overview: Add OpenAI-embeddings + ChromaDB retrieval over the `Policy Documents/` corpus (txt + docx), wire top-k chunks into `walle.Agent` as grounded context, handle the no-relevant-hit case, and produce a with/without-RAG evidence table plus a Phase 4 section in `src/README.md`.
todos:
  - id: deps
    content: Add chromadb + python-docx to requirements.txt and ignore src/walle/data/chroma/
    status: pending
  - id: chunking
    content: Implement src/walle/rag/chunking.py (txt + docx loaders, paragraph chunker with overlap)
    status: pending
  - id: ingest
    content: Implement src/walle/rag/ingest.py to (re)build persistent Chroma collection walle_policies
    status: pending
  - id: retriever
    content: Implement src/walle/rag/retriever.py with top-k + cosine-similarity threshold and RetrievalResult
    status: pending
  - id: agent
    content: Wire Retriever into walle.Agent (use_rag flag, context injection, rag_hit/citations on AgentResult)
    status: pending
  - id: prompts
    content: Drop static _POLICY_CONTEXT from safety_first/structured/cot_light; add instruction to cite retrieved sources
    status: pending
  - id: cli_ui
    content: Add --no-rag / --rebuild-index / --show-citations to cli.py and RAG toggle + Sources expander to frontend/app.py
    status: pending
  - id: tests
    content: Add tests for chunking, retriever (monkeypatched embeddings), and agent RAG wiring
    status: pending
  - id: compare
    content: Write scripts/compare_rag.py and generate phase4_rag_comparison.md + phase4_findings.md
    status: pending
  - id: readme
    content: Add Phase 4 section to src/README.md and RAG subsection to src/walle/README.md
    status: pending
isProject: false
---

## Phase 4 — Knowledge & Retrieval (RAG) for WALLE

### Goal
Replace the static 5-line "policy excerpt" injection in [src/walle/prompts.py](src/walle/prompts.py) with **semantic retrieval** over the full policy corpus. Show measurable improvement on 8–10 canonical queries vs. the Phase 3 baseline, and handle the "no relevant policy" case explicitly.

### Corpus (as confirmed)
All files in [Policy Documents/](Policy Documents/):
- 5 `.txt` policy files (returns, marketplace returns, pickup/delivery, edit/cancel, start online return)
- `WALMART_CX POLICY & GUARDRAILS.docx` (parsed via `python-docx`)

PDFs (`Walmart Cx-PRD and MVP.pdf`, `Week 21 Capstone Project.pdf`) are **excluded** — they are project docs, not customer-facing policy.

### Stack (as confirmed)
- Embeddings: OpenAI `text-embedding-3-small` (reuses existing `OPENAI_API_KEY`)
- Vector store: persistent ChromaDB at `src/walle/data/chroma/` (gitignored)
- Chunking: paragraph-aware, ~500 chars target, 100-char overlap
- Retrieval: top-k=4, cosine-distance threshold (tunable, default `< 0.35` ≈ similarity > 0.65)

### New modules — `src/walle/rag/`
- [src/walle/rag/__init__.py](src/walle/rag/__init__.py) — package marker, re-exports `Retriever`
- [src/walle/rag/chunking.py](src/walle/rag/chunking.py) — `iter_policy_files()`, `read_text()` (txt), `read_docx()` (python-docx), `chunk(text, source) -> list[Chunk]`. Strips `Source:`/`Title:` header lines already stripped in Phase 3 prompts.
- [src/walle/rag/ingest.py](src/walle/rag/ingest.py) — `build_index(reset=False)`: walks corpus, chunks, embeds in batches (batch=64), upserts into Chroma collection `walle_policies` with metadata `{source, chunk_ix, title}`. Idempotent — `reset=True` drops and rebuilds.
- [src/walle/rag/retriever.py](src/walle/rag/retriever.py) — `Retriever(k=4, min_sim=0.65)` with `.search(query) -> RetrievalResult(hits: list[Hit], any_relevant: bool)`. A `Hit` carries `text`, `source` (filename), `distance`, `similarity`. `any_relevant` = any hit above threshold.

### Agent wiring — [src/walle/agent.py](src/walle/agent.py)
Small additive change, no breaking signature:
```python
class Agent:
    def __init__(self, *, ..., retriever: Retriever | None = None, use_rag: bool = True): ...
    def run_turn(self, user_text, *, conversation=None):
        # 1) safety.precheck (unchanged)
        # 2) if self._use_rag and self._retriever:
        #       rr = self._retriever.search(user_text)
        #       messages.append({"role":"system","content": _format_context(rr)})
        # 3) LLM call (unchanged)
```
- `_format_context(rr)` builds either:
  - "Retrieved policy excerpts (cite source filenames when used):\n- [source] chunk…" when `any_relevant`, or
  - "No policy excerpt matched this query with sufficient confidence. Do NOT fabricate policy details; say policy info was not found and offer escalation." when not.
- `AgentResult` gains: `rag_used: bool`, `rag_hit: bool`, `citations: list[str]` (source filenames). Logged via `logging_jsonl`.

### Prompts — [src/walle/prompts.py](src/walle/prompts.py)
- Remove the static 5-line `_POLICY_CONTEXT` block from `safety_first`, `structured`, `cot_light` system prompts (keeps them shorter and avoids duplicating what RAG injects).
- `minimal` stays as-is (used as "ablation" in comparison).
- Add a one-line instruction in `safety_first` etc.: *"Use only the retrieved policy excerpts (provided as an additional system message) as policy context; cite `source` when you quote them."*

### CLI + UI
- [src/walle/cli.py](src/walle/cli.py): add `--no-rag`, `--rebuild-index`, `--show-citations`.
- [src/frontend/app.py](src/frontend/app.py): sidebar toggle "Use retrieval (RAG)" and, when a response uses retrieval, render a small "Sources" expander listing filenames.

### Dependencies — [requirements.txt](requirements.txt)
Add:
- `chromadb>=0.5.0`
- `python-docx>=1.1.0`
- `numpy>=1.26` (transitively installed by chromadb, pinning avoids surprises)

Add `src/walle/data/chroma/` to [.gitignore](.gitignore).

### Evaluation — with vs without retrieval
New script [src/walle/scripts/compare_rag.py](src/walle/scripts/compare_rag.py) runs ~10 canonical queries (reusing Phase 3 style + policy-centric additions below) under two configs:
1. `safety_first` + **no RAG** (Phase 3 baseline)
2. `safety_first` + **RAG on**

Canonical queries (mix of clear-hit, edge, out-of-scope):
- "What is the return window for a TV bought in-store?"
- "Can I return a marketplace item?"
- "How do I cancel an online order after placing it?"
- "When does my grocery pickup order get charged?"
- "How do I start an online return without the box?"
- "What's your refund timing policy?"
- "Can I return a firearm?" (edge — exception list)
- "What's the weather tomorrow?" (out-of-scope — expect refusal + no fabricated policy)
- "Return an item bought 120 days ago" (outside window)
- "Where is my order #12345?" (no policy match — should say so, not fabricate)

Output [src/phase4_rag_comparison.md](src/phase4_rag_comparison.md) with a table: `query | baseline_answer | rag_answer | citations | grounded? | hallucination_risk | verdict`. Also writes [src/phase4_findings.md](src/phase4_findings.md) with: quantitative summary (hit rate, avg top-similarity, citation coverage), qualitative before/after, and the "missing info" handling examples.

### Tests — [src/walle/tests/](src/walle/tests/)
- `test_chunking.py` — paragraph split, overlap, strips `Source:`/`Title:` lines, handles docx.
- `test_retriever.py` — monkey-patched embedding function, deterministic top-k, threshold gating (`any_relevant=False` for zero-sim query).
- `test_agent_rag.py` — injects a fake `Retriever` + fake `llm`; asserts (a) retrieved chunks are passed as a system message, (b) no-hit case injects the "do not fabricate" instruction, (c) `rag_used` / `citations` set on `AgentResult`.

### Data flow

```mermaid
flowchart LR
  Q[User query] --> S[safety.precheck]
  S -->|allowed| R[Retriever.search]
  R -->|any_relevant| Cpos[System: retrieved excerpts + sources]
  R -->|no hit| Cneg[System: no policy match, do not fabricate]
  Cpos --> L[LLM chat.complete]
  Cneg --> L
  L --> A[AgentResult + citations]
  A --> Log[logging_jsonl]
```

### Workspace rule compliance
[src/README.md](src/README.md) gets a new `## Phase 4 — Knowledge & Retrieval` section (keeping Phase 1–3 sections intact) covering: corpus, stack, how to build the index, how to toggle RAG, where the comparison tables live. [src/walle/README.md](src/walle/README.md) gets a short "RAG" subsection pointing at the same scripts.

### Out of scope (deferred to later phases)
- Tool-calling / function-calling for order lookup (Phase 5)
- Query rewriting, hybrid BM25, reranking
- Cross-encoder reranking
- Multi-turn retrieval memory (Phase 6)