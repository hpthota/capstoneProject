---
name: RAG Tuning Checklist
overview: Minimal, rubric-safe tuning plan to improve answer consistency and match the sample conversation style using only prompt/retrieval adjustments.
todos:
  - id: set-threshold-band
    content: Tune retrieval threshold in 0.10-0.20 range starting at 0.15
    status: completed
  - id: add-completeness-instruction
    content: Update prompt wording to combine complementary retrieved policy facts
    status: completed
  - id: validate-followups
    content: Regression test follow-up prompts against sample_conversations.md
    status: completed
  - id: adjust-topk-if-needed
    content: Raise top_k to 5 only if follow-up completeness still fails
    status: completed
  - id: freeze-and-document
    content: Lock tuned values and document in README.md
    status: completed
isProject: false
---

# Minimal Prompt/Retrieval Tuning Checklist

## Goal

Make chatbot outputs consistently match the style and completeness shown in [sample_conversations.md](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/sample_conversations.md), while preserving strict grounding and refusal behavior from [src/rag_assistant/chat.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/chat.py) and [src/rag_assistant/prompting.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/prompting.py).

## 1) Stabilize Retrieval Gate (Gate 1)

- Start with `retrieval_threshold` in **0.10–0.20** (recommended initial: **0.15**) in [src/rag_assistant/config.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/config.py).
- Keep `top_k` at 4 initially; raise to 5 or 6 only if follow-up answers remain incomplete.
- Validate threshold using a small fixed test set (10–15 prompts):
  - 60–70% answerable prompts from your doc set
  - 30–40% unsupported prompts
- Acceptance target:
  - answerable prompts should rarely fallback
  - unsupported prompts should still fallback reliably

## 2) Tighten Prompt Instructions for Completeness (Gate 2)

In [src/rag_assistant/prompting.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/prompting.py), keep strict refusal but add one rule:

- If multiple retrieved chunks provide complementary policy details (e.g., Walmart vs Marketplace), combine them in one concise answer.
- For follow-ups like “What about electronics?”, require model to resolve referent from history and include all relevant retrieved variants (e.g., 30-day + 14-day where applicable).

## 3) Improve Follow-up Resolution Without New Components

- Continue using existing history window from [src/rag_assistant/config.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/config.py).
- Add explicit instruction in user/system prompt: infer omitted subject from recent turns before answering.
- Keep memory window moderate (current value is fine) to avoid noise.

## 4) Calibrate Against `sample_conversations.md`

Use [sample_conversations.md](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/sample_conversations.md) as a regression checklist:

- Conversation 1/2/3 should return specific windows (90/30/14 where context supports).
- Conversation 6 should still return exact fallback string.
- If Conversation 2 returns only one policy line, raise `top_k` slightly or improve completeness instruction before changing architecture.

## 5) Keep Rubric-Safe Guardrails

- Do not relax to open-ended generation.
- Keep exact fallback string from [src/rag_assistant/config.py](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/config.py).
- Ensure every accepted answer is directly supported by retrieved chunks.

## Quick Execution Order

1. Set threshold to 0.15 and retest sample conversations.
2. Add prompt completeness rule for multi-policy answers.
3. Retest follow-up prompts (especially “What about electronics?”).
4. If still incomplete, increase `top_k` to 5.
5. Freeze values that pass sample set and document them in [README.md](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/README.md).

