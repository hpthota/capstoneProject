---
name: RAG Improvement Execution
overview: Strengthen retrieval robustness, follow-up handling, grounding transparency, reliability, and evaluation quality for the retail RAG chatbot. The plan maps each identified gap to targeted code changes and measurable validation checks.
todos:
  - id: followup-rewrite
    content: Add optional follow-up query rewriting before retrieval and expose effective retrieval query for debugging.
    status: completed
  - id: confidence-policy
    content: Replace single-threshold gating with calibrated multi-signal confidence policy and config knobs.
    status: completed
  - id: citation-support
    content: Implement citation-aware answer generation and standardized citation display in CLI/UI.
    status: completed
  - id: runtime-hardening
    content: Add robust exception handling, retries/timeouts, and graceful failure responses in chat path.
    status: completed
  - id: eval-harness
    content: Create automated rubric-aligned evaluation script, run baseline/tuned checks, and update docs.
    status: completed
isProject: false
---

# RAG Improvement Plan

## Goals

- Improve follow-up understanding at retrieval time.
- Make retrieval confidence decisions more reliable.
- Increase answer auditability with source citations.
- Harden runtime behavior under API/IO failures.
- Add repeatable, rubric-aligned evaluation.

## Scope and Target Files

- Retrieval/query processing: `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/retrieval.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/src/rag_assistant/retrieval.py)`
- Chat orchestration: `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/chat.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/src/rag_assistant/chat.py)`
- Prompt behavior/formatting: `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/prompting.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/src/rag_assistant/prompting.py)`
- Config defaults/flags: `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/config.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/src/rag_assistant/config.py)`
- Entrypoints and UX surface: `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/chatbot.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/chatbot.py)`, `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/app.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/app.py)`
- Evaluation artifacts/docs: `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/sample_conversations.md](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/sample_conversations.md)`, `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/README.md](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/README.md)`

## Planned Changes

### 1) Follow-up Retrieval via Query Rewriting

- Add a lightweight query-rewrite step in `chat.py` before retrieval:
  - Inputs: current user query + recent conversation window.
  - Output: standalone retrieval query (only when follow-up is ambiguous).
- Keep original user query for answer generation, but use rewritten query for vector search.
- Add guardrails: if rewrite fails or is empty, fallback to original query.
- Expose a debug field in `ChatResult` for `effective_retrieval_query` to support tuning.

### 2) Better Confidence Gating and Calibration

- Replace single top-score threshold logic with a more robust decision policy in `chat.py` using retrieval signals from `retrieval.py`:
  - top score
  - average of top-N
  - spread/gap between top chunks
- Add configurable thresholds in `config.py` and CLI/UI controls where appropriate.
- Log/reveal retrieval diagnostics (for development mode) to reduce blind tuning.
- Re-tune defaults using a fixed evaluation set (from step 5).

### 3) Source Citation in Final Answers

- Update prompting contract in `prompting.py` to require concise citation markers tied to retrieved chunks/sources.
- Add output post-processing in `chat.py` to ensure citation format consistency.
- Ensure both CLI and Streamlit show source references in a user-friendly way.
- Preserve refusal message exactness when insufficient evidence is detected.

### 4) Runtime Reliability and Error Handling

- Wrap LLM invocation and memory file IO interactions in explicit exception handling in `chat.py` and `memory.py` pathways used by chat.
- Define predictable fallback behavior on transient failures:
  - user-safe error message for runtime/API issues
  - no crash loops in CLI/Streamlit
- Add lightweight retries/timeouts around model invocation where feasible.
- Surface actionable diagnostics without exposing sensitive internals.

### 5) Automated Evaluation Harness

- Add a small evaluation script (new file under project root or `src/rag_assistant/`) to run fixed test cases for:
  - direct factual retrieval
  - pronoun/follow-up resolution
  - unsupported-question refusal
  - multi-chunk synthesis
  - citation presence/format
- Produce structured output (pass/fail + reason + retrieval scores).
- Update `README.md` with evaluation run command and interpretation guidance.
- Expand `sample_conversations.md` with rubric-mapped scenarios and expected behaviors.

## Execution Order

1. Implement query rewriting and plumb diagnostics.
2. Implement confidence policy and config knobs.
3. Add citation behavior and formatting checks.
4. Add runtime error handling and graceful degradation.
5. Build evaluation harness, tune thresholds, and update docs.

## Validation Checklist

- Ambiguous follow-ups retrieve relevant policy chunks more consistently.
- False refusals decrease without increasing unsupported answers.
- Answers include clear source attribution when non-fallback.
- API/memory issues do not crash the app; user gets controlled responses.
- Evaluation suite is repeatable and shows improvement against baseline.

## Flow (Target Architecture)

```mermaid
flowchart TD
    userQuery[UserQuery] --> historyContext[RecentHistory]
    historyContext --> queryRewrite[QueryRewriteOptional]
    userQuery --> queryRewrite
    queryRewrite --> retrieval[VectorRetrieval]
    retrieval --> confidenceGate[ConfidencePolicy]
    confidenceGate -->|"insufficient evidence"| fallback[ExactFallbackMessage]
    confidenceGate -->|"sufficient evidence"| promptBuild[PromptWithContextAndHistory]
    promptBuild --> llm[LLMGenerate]
    llm --> citationCheck[CitationFormatCheck]
    citationCheck --> response[FinalResponse]
```



## Risks and Mitigations

- Risk: rewrite step introduces drift.
  - Mitigation: keep original query fallback + evaluate rewrite deltas.
- Risk: stricter confidence policy increases refusals.
  - Mitigation: tune thresholds with fixed benchmark and inspect failure buckets.
- Risk: citations degrade readability.
  - Mitigation: enforce short citation style and cap citation verbosity.

