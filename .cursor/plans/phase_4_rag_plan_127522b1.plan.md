---
name: Phase 4 RAG Plan
overview: Add LangChain + Chroma semantic retrieval over existing policy documents, wire retrieved context into the Phase 3 agent before the LLM call, remove static policy excerpts from prompts, and add comparison/testing artifacts plus README phase sections—aligned with [src/phases.md](src/phases.md) and your stack choices.
todos:
  - id: deps-chroma-langchain
    content: Add langchain + chromadb (+ related) to requirements.txt; document versions
    status: completed
  - id: ingest-index
    content: Implement policy loader, chunking, Chroma persistence, and index-build CLI under src/walle/
    status: completed
  - id: retriever-wire-agent
    content: Add retriever module + inject into Agent.run_turn; extend AgentResult and JSONL logging
    status: completed
  - id: prompts-rag-only
    content: Remove static _POLICY_CONTEXT from prompts.py; add RAG/no-hit instructions for all strategies
    status: completed
  - id: ui-cli-flags
    content: Streamlit retrieval toggle + CLI --no-retrieval and index-build
    status: completed
  - id: comparison-artifacts
    content: Add compare_retrieval script + phase4_*.md evidence; unit tests with fake retriever
    status: completed
  - id: readme-phases
    content: Create/update src/README.md (Phase 3 vs 4 sections) and src/walle/README.md
    status: completed
isProject: false
---

# Phase 4: Knowledge and retrieval (RAG)

## Context

- [src/phases.md](src/phases.md) Phase 4 requires: document prep, embedding-based semantic search, connecting retrieval to answers, with/without retrieval comparison, and explicit handling when nothing relevant is retrieved.
- Current Phase 3 stack ([src/walle/agent.py](src/walle/agent.py), [src/walle/prompts.py](src/walle/prompts.py), [src/walle/llm_client.py](src/walle/llm_client.py)): safety pre-check → OpenAI chat. Policy “grounding” today is **not RAG**: [src/walle/prompts.py](src/walle/prompts.py) loads the first few lines from files under `Policy Documents/` into `_POLICY_CONTEXT` for every strategy.
- **Resolved conflict (per your answers):** remove static excerpts and use **LangChain + Chroma** for retrieval, matching [src/projectDetail.md](src/projectDetail.md) Variation 1 direction.

## Target architecture

```mermaid
flowchart LR
  userQuery[UserQuery]
  safety[SafetyPrecheck]
  retrieve[LangChainRetriever]
  chroma[ChromaVectorStore]
  llm[OpenAIChat]
  userQuery --> safety
  safety --> retrieve
  retrieve --> chroma
  retrieve --> llm
```

1. **Ingestion (offline or first-run):** Load curated markdown/text from [Policy Documents/](Policy Documents/) (minimum three coherent corpora aligned with the capstone brief: returns, shipping/pickup SLA, refunds—map from existing files such as `walmart_standard_return_policy.txt`, `walmart_pickup_and_delivery.txt`, and add or designate a third **refund-focused** source if missing, e.g. derive from `Walmart_AI_Support_policy.md` or a new `refund_guidelines.md`).
2. **Chunking:** Use `RecursiveCharacterTextSplitter` (or equivalent from LangChain) with conservative chunk size/overlap tuned for short policy snippets (document chosen values in findings).
3. **Vector store:** `OpenAIEmbeddings` + `Chroma` persistent directory under `src/walle/` (e.g. `src/walle/chroma_store/`) and **gitignore** the persisted DB; provide a small CLI or `python -m walle ...` subcommand to **build/rebuild** the index so evaluators can reproduce.
4. **Runtime path in `Agent.run_turn`:** After safety pre-check, call retriever with `user_text` (and optionally last user turn only—keep v1 simple: current message). Format top-`k` chunks into a single **structured** system or developer block: quoted text + **source filename** per chunk (supports citation / faithfulness without logging full policy text in JSONL if you keep logs minimal).
5. **Missing / low-quality retrieval:** If no chunks, empty store, or max similarity below a configurable threshold, inject an explicit retrieval status line (e.g. “NO_RELEVANT_POLICY”) and instruct the model per [src/projectDetail.md](src/projectDetail.md) G3: state limitation, avoid fabricating policy, offer escalation/clarification—**no** fallback to the old static excerpts.

## Prompt and product changes

- **[src/walle/prompts.py](src/walle/prompts.py):** Delete `_load_fixed_excerpt`, `_POLICY_CONTEXT`, and their use in `_minimal`, `_safety_first`, `_structured`, `_cot_light`. Replace with concise rules: answers must follow retrieved policy snippets when present; when retrieval status says none/low confidence, do not invent policy detail.
- **[src/walle/agent.py](src/walle/agent.py):** Add optional `Retriever` (protocol or ABC) injected for tests; default implementation uses LangChain. Extend `AgentResult` with retrieval metadata (`retrieval_used`, `sources: list[str]`, `top_score: float | None`, `retrieval_mode` or `use_retrieval` flag) for UI/logging.
- **[src/walle/logging_jsonl.py](src/walle/logging_jsonl.py):** Extend `build_log_record` to include non-sensitive retrieval metadata (source filenames, scores, `use_retrieval`); avoid logging full retrieved text if you want stricter log hygiene (policy text is public, but keeps logs small).

## Dependencies

- Update [requirements.txt](requirements.txt): add `langchain`, `langchain-openai`, `langchain-community`, `langchain-text-splitters` (if split out in your pin set), and `chromadb`—pin compatible versions and verify with `pip install -r requirements.txt`.

## UI and CLI

- **[src/frontend/app.py](src/frontend/app.py):** Update caption to state policy answers are **RAG-grounded** when retrieval is on. Sidebar: toggle **retrieval on/off** (for demo + Phase 4 “with vs without” requirement), optional `k` and similarity threshold sliders if low-risk.
- **[src/walle/cli.py](src/walle/cli.py) / [src/walle/__main__.py](src/walle/__main__.py):** Add flags `--no-retrieval` and a command or flag to **build index** (e.g. `python -m walle index-build`).

## Comparison and evidence (Phase 4 deliverable)

- New script under `src/walle/scripts/` (mirror [src/walle/scripts/compare_prompts.py](src/walle/scripts/compare_prompts.py)): run a fixed list of policy-heavy queries (include several from [src/projectDetail.md](src/projectDetail.md) canonical set that are RAG-dependent, e.g. sale returns, refund timing) **twice**—`use_retrieval=True` vs `False`—same `strategy_id`, write `src/phase4_retrieval_comparison.md` (or similar) with a small table: query, sources when on, qualitative note on difference.
- Short `src/phase4_findings.md`: chunking params, threshold choice, observed failure modes (wrong chunk, threshold too aggressive, etc.).

## Tests

- **[src/walle/tests/test_agent.py](src/walle/tests/test_agent.py):** Inject a fake retriever returning canned chunks vs empty; assert system message or result metadata behaves as expected; ensure safety refusal path **never** calls retrieval (or calls it only after pass—prefer skip retrieval when pre-check blocks to save cost).

## Documentation (workspace rule)

- Add or update **[src/README.md](src/README.md)** with **separate sections** for Phase 3 and Phase 4 (per [.cursor/rules/capstone.mdc](.cursor/rules/capstone.mdc)): how to build the index, env vars (`OPENAI_API_KEY` for embeddings + chat), run Streamlit, run comparison script.
- Update **[src/walle/README.md](src/walle/README.md)** Phase 4 subsection: retrieval, index path, flags.

## Notes on scope vs later phases

- Phase 4 stays **policy RAG only**; live order tools and ReAct remain Phase 5 per [src/phases.md](src/phases.md). [src/projectDetail.md](src/projectDetail.md) combined workflow (RAG + API) is the north star but should not block shipping Phase 4 as long as retrieval + LLM synthesis is demonstrated.

## Risk / mitigation

- **Cold start / missing index:** CLI build command + clear error in UI if store missing.
- **Latency:** Document expected extra round-trip (embed + retrieve); keep `k` small; optional later optimization out of scope.
- **Dependency weight:** Accept LangChain stack per your choice; keep wrappers thin so Phase 5 can register retrieval as a tool if desired.
