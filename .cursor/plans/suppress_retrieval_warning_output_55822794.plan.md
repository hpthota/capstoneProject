---
name: Suppress Retrieval Warning Output
overview: Remove noisy vector-search warning output so CLI shows only the bot fallback text when queries are unsupported.
todos:
  - id: inspect-retrieval-warning
    content: Confirm warning source from similarity_search_with_relevance_scores
    status: completed
  - id: replace-retrieval-api
    content: Switch to FAISS score API and normalize scores in retrieval layer
    status: completed
  - id: verify-fallback-output
    content: Run chatbot and confirm unsupported query prints only fallback line
    status: completed
  - id: smoke-test-supported-query
    content: Ensure supported query still returns grounded answer
    status: completed
isProject: false
---

# Hide Retrieval Dump on Fallback

## Root Cause

- The console dump is not from your chatbot print statement; it is a `UserWarning` emitted by LangChain FAISS when `similarity_search_with_relevance_scores()` returns out-of-range scores.
- Current call site: `[src/rag_assistant/retrieval.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/retrieval.py)`.

## Planned Changes

- Update retrieval to avoid warning-producing API:
  - Replace `similarity_search_with_relevance_scores()` with `similarity_search_with_score()` in `[src/rag_assistant/retrieval.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/retrieval.py)`.
  - Convert returned FAISS scores to a stable bounded confidence value (`0..1`) inside the retrieval layer.
  - Keep the returned type `(Document, score)` unchanged so existing chat flow continues to work.
- Preserve strict fallback behavior in `[src/rag_assistant/chat.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/chat.py)`:
  - No change to fallback string.
  - No retrieval payload printed to CLI.
- Validate CLI behavior in `[chatbot.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/chatbot.py)`:
  - For unsupported query (e.g., groceries), terminal should show only `Bot: I don't have enough information in the provided documents.` with no warning block.

## Verification Steps

- Run `python chatbot.py`.
- Ask unsupported query (`What about groceries?`).
- Confirm output contains only the bot response line and no retrieval dump/warning text.
- Ask one supported query to ensure retrieval-answer path still functions.

## Notes

- This is a minimal, safe fix focused on output cleanliness and does not alter your plan file or project architecture.

