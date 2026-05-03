# Phase 2 — Baseline Agent (`BasicPyAgent`)

_WALLE Capstone — Phase 2 artifact index_

## Artifact Overview

Phase 2 established the **baseline rules-only agent** (`BasicPyAgent`) as the starting
point for the WALLE iterative development arc. It uses zero LLM calls, zero API lookups,
and zero vector retrieval — routing entirely by keyword regex to fixed response templates.

**Primary artifact directory:** `phases_dev/phase1_baselining/BasicPyAgent/`

| File | Purpose |
|------|---------|
| [`agent.py`](phase1_baselining/BasicPyAgent/agent.py) | Core router — regex → intent → template dispatch |
| [`rules.py`](phase1_baselining/BasicPyAgent/rules.py) | Keyword rules and intent-to-template mapping |
| [`safety.py`](phase1_baselining/BasicPyAgent/safety.py) | Layer-1 safety pre-check (regex, policy-attack patterns) |
| [`templates.py`](phase1_baselining/BasicPyAgent/templates.py) | All fixed response templates |
| [`cli.py`](phase1_baselining/BasicPyAgent/cli.py) | CLI entry point (`python -m BasicPyAgent`) |
| [`README.md`](phase1_baselining/BasicPyAgent/README.md) | Design rationale, limitations, and reproduction steps |

---

## 5 Deliberate Limitations

These limitations are **by design** — they define the performance floor that subsequent
phases improve upon:

| # | Limitation | Impact |
|---|-----------|--------|
| 1 | **No LLM** — routing by keyword regex only | Paraphrases, typos, and multi-part queries fall through to `UNKNOWN` |
| 2 | **No RAG** — policy snippets hard-coded at import | Policy text cannot be updated without a code change |
| 3 | **No tools** — zero `wm_api` calls | Cannot look up live order status, returns, or inventory |
| 4 | **Brittle routing** — `UNKNOWN` template for anything outside the keyword list | 1/10 paired prompts in the Phase 2 vs 3 report misrouted to `UNKNOWN` (row 2) |
| 5 | **No memory** — each turn is stateless | Cannot link follow-up messages to prior order IDs |

---

## Committed Evidence Artifacts

| Artifact | Location |
|---------|----------|
| Interaction JSONL log | `phases_dev/phase1_baselining/BasicPyAgent/logs/interactions.jsonl` |
| Unit tests | `phases_dev/phase1_baselining/BasicPyAgent/tests/test_rules.py` |
| Phase 2 PDF report | `phases_dev/phase1_baselining/BasicPyAgent/reports/BasicPyAgent_Phase2_Report.pdf` |
| Phase 2 vs Phase 3 comparison (MD) | `phases_dev/phase1_baselining/BasicPyAgent/reports/Phase2_vs_Phase3_Report.md` |
| Phase 2 vs Phase 3 comparison (PDF) | `phases_dev/phase1_baselining/BasicPyAgent/reports/Phase2_vs_Phase3_Report.pdf` |

---

## Scored Comparison Summary (Phase 2 vs Phase 3)

Scoring rubric (3 binary criteria × 10 prompts = 30 points max) applied across the paired
prompts in `Phase2_vs_Phase3_Report.md`. See **Section 3.5** of that report for the
full per-row breakdown with per-criterion scores.

| Agent | Score | % | Key wins |
|-------|-------|---|---------|
| Phase 2 — `BasicPyAgent` | **23 / 30** | 77% | Determinism, zero hallucination risk, zero API cost |
| Phase 3 — WALLE (LLM, no tools) | **27 / 30** | 90% | Semantic routing, correct escalation on refund/cancel rows |

Phase 3 gains primarily on rows 4 and 5 (escalation-required refund/cancel) and row 2
(semantic routing for "package not arrived 8 days"). Both phases tie on safety refusal
(row 8) and return/electronics policy questions.

---

## Forward Reference

| Phase | Key addition over Phase 2 |
|-------|--------------------------|
| Phase 3 | OpenAI LLM routing + deterministic safety pre-check; no `wm_api` access |
| Phase 4 | RAG vector retrieval (Chroma) for policy grounding |
| Phase 5 | `get_order` and `list_returns_for_order` tool grounding (first live data access) |
| Phase 9 | Full eval harness, KPI thresholds, fast-path fix for iteration-limit failures |

See [`phase1_success_definition.md`](phase1_success_definition.md) for the formal KPI
thresholds established using the Phase 2 agent as the performance baseline.
