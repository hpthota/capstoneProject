# Phase 3 findings — WALLE (LLM + prompt strategies)

## What changed versus a rules-only baseline

A keyword-and-template baseline (no LLM) routes brittlely: paraphrases, typos, and multi-intent messages fall through to generic copy or the wrong bucket. The Phase 3 agent adds **semantic interpretation** via an OpenAI chat model, so customers get **on-topic**, **context-aware** replies while the same **deterministic safety layer** still blocks explicit policy-attack phrasing before any model call.

We keep **short policy excerpts** in the system prompt (loaded from `Policy Documents/` at startup) as **general reference only** — not retrieval over a vector store (that is Phase 4). The model is instructed not to treat excerpts as live account data.

## Prompt strategies compared

| Strategy | Intent | Typical strength | Typical weakness |
|----------|--------|------------------|-------------------|
| `minimal` | Short, polite retail tone | Low token cost; simple UX | Weaker explicit guardrails; may still drift on financial asks |
| `safety_first` | Hard rules: no invented orders/refunds; HITL for money; ask for `order_id` | Best alignment with WALLE constraints **before** tool-calling and graph gates | Slightly longer system prompt; may over-escalate unless tuned |
| `structured` | Fixed headings (Summary / What I need / Next steps) | Easier for customers to scan | Model may occasionally ignore format under edge pressure |
| `cot_light` | Internal step-by-step without exposing CoT | Can improve calibration on ambiguous cases | Risk of leaking “reasoning” if instructions are ignored |

Structured comparison table: regenerate **`phases_dev/phase3_prompt_comparison.md`** with:

`PYTHONPATH=src python src/walle/scripts/compare_prompts.py` (requires `OPENAI_API_KEY`).

## Default strategy (with justification)

**Default: `safety_first`.**

Until Phase 5 wires **`wm_api`** tools and later phases add **deterministic** guardrail nodes (e.g. LangGraph), the model must not present invented shipment or refund facts. `safety_first` encodes that explicitly: no autonomous financial actions, clarify missing identifiers, and treat policy text as non-authoritative for account-specific claims. `minimal` is kept for cost/latency experiments; `structured` is a good UX variant when measurement shows users prefer headings.

## New or remaining failure modes

1. **Hallucinated order status** — Without tools, the model may still imply it “looked up” an order. Mitigation: Phase 5 + strict tool-grounded answers; optional response post-checks later.
2. **Residual prompt injection** — Regex pre-check catches obvious attack templates, not all jailbreaks. Mitigation: graph-level refusal nodes, moderation APIs, retrieval grounding.
3. **API / key errors** — Network or auth failures surface a safe error string; no secrets in logs or UI traces by default.
4. **Over-escalation** — `safety_first` may route borderline cases to humans more often than product targets; tune copy after live metrics.

## Evidence artefacts

- `src/walle/data/eval_prompts.txt` — fixed evaluation strings (no dependency on demo-only folders).
- `phases_dev/phase3_prompt_comparison.md` — generated grid (or stub if no API key).
- `src/walle/logs/interactions.jsonl` — local JSONL with fingerprints (gitignored locally if you add patterns).
