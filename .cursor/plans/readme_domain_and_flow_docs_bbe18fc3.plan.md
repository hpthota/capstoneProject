---
name: README domain and flow docs
overview: Add a clear domain explanation section and a comprehensive chat assistant flow diagram to README.md, aligned with the actual runtime and data pipeline behavior.
todos:
  - id: add-domain-section
    content: Add a concise domain explanation section to README.md with scope, boundaries, and refusal behavior.
    status: completed
  - id: add-complete-flow-diagram
    content: Insert Mermaid flow diagram that captures ingestion, runtime entry points, ask pipeline, and all major decision branches.
    status: completed
  - id: polish-readme-structure
    content: Adjust nearby headings/text for readability and consistency without changing functional instructions.
    status: completed
isProject: false
---

# Update README With Domain + Full Flow Diagram

## What I Will Change

- Update [README.md](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/README.md) to add a dedicated **Domain Explanation** section near the top (after project objective), clarifying:
  - business domain (Walmart retail customer support),
  - supported intent scope (returns, marketplace returns, pickup/delivery, order edits/cancellations),
  - strict grounding boundary (only indexed local policy docs; no outside knowledge),
  - refusal policy and why it exists.
- Add a new **Chat Assistant Flow Diagram** section using Mermaid that covers end-to-end assistant flows across:
  - ingestion/index build path (`ingest.py` + `src/rag_assistant/ingestion.py`),
  - runtime entry points (`chatbot.py` and `app.py`),
  - core `RAGChatAssistant.ask()` orchestration in `src/rag_assistant/chat.py`,
  - retrieval/threshold gate logic from `src/rag_assistant/retrieval.py`,
  - citations from `src/rag_assistant/citations.py`,
  - memory persistence from `src/rag_assistant/memory.py`.

## Flow Coverage (All Branches)

- Ingestion branch: missing docs / no valid files / successful FAISS build + save.
- Runtime setup branch: missing API key vs proceed.
- Query handling branch: optional query rewrite enabled/disabled and rewrite-failure fallback to original query.
- Retrieval branch: retrieval exception -> runtime-safe message.
- Evidence gate branch: low confidence/weak diagnostics -> exact fallback message.
- Generation branch: LLM success -> answer; LLM failure -> runtime-safe message.
- Citation branch: append sources only for valid non-fallback, non-runtime-error answers.
- Persistence branch: best-effort memory append even when storage errors occur.

## Mermaid Diagram Drafting Approach

- Use one top-down diagram with grouped subgraphs for `Ingestion`, `Runtime Entry`, and `Ask Pipeline`.
- Include explicit decision nodes for thresholds (`top_score`, `avg_top_n`, `score_gap`, `chunk_count`).
- Keep node IDs Mermaid-safe and quote labels with special characters.

## Key Source-of-Truth References

- [src/rag_assistant/chat.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/chat.py)
- [src/rag_assistant/retrieval.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/retrieval.py)
- [src/rag_assistant/citations.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/citations.py)
- [src/rag_assistant/memory.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/memory.py)
- [chatbot.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/chatbot.py)
- [app.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/app.py)
- [ingest.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/ingest.py)
- [src/rag_assistant/ingestion.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/ingestion.py)

