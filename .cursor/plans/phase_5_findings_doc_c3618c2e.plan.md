---
name: Phase 5 findings doc
overview: "Add `src/phase5_findings.md` in the same spirit as `src/phase4_findings.md`: concise tables, implementation-backed claims, and explicit pointers to existing evidence (retrieval comparison table, Phase 5 tests, tool-usage rubric, key source files). Optionally tighten `src/README.md` Phase 5 to link the new doc per project rules."
todos:
  - id: write-phase5-findings
    content: "Author `src/phase5_findings.md`: table (ReAct/executor/tools/env), additive RAG note, advantages vs Phase 4 with citations to phase4_retrieval_comparison.md, phase5_tool_usage.md, agent.py, react_runner.py, wm_tools.py, test_phase5.py, failure modes, evidence commands."
    status: completed
  - id: readme-phase5-link
    content: Update `src/README.md` Phase 5 section to link `phase5_findings.md` alongside `phase5_tool_usage.md`.
    status: completed
isProject: false
---

# Phase 5 findings document (vs Phase 4)

## Goal

Create **[`src/phase5_findings.md`](src/phase5_findings.md)** documenting **what Phase 5 adds**, **concrete advantages over Phase 4 alone**, and **evidence**—mirroring the tone and density of [`src/phase4_findings.md`](src/phase4_findings.md) (short sections, one parameter table, failure modes, links to artifacts).

## Structural template (mirror Phase 4)

[`src/phase4_findings.md`](src/phase4_findings.md) uses: title, a **parameter table**, a **behavioral rule** (threshold), **telemetry/infra note**, **failure modes**, and **“with vs without”** pointing at [`src/phase4_retrieval_comparison.md`](src/phase4_retrieval_comparison.md) + [`src/walle/scripts/compare_retrieval.py`](src/walle/scripts/compare_retrieval.py).

For Phase 5, map that pattern to:

| Section | Purpose |
|--------|---------|
| **ReAct + tools stack** | Single table: `create_react_agent` + `AgentExecutor`, defaults from [`src/walle/react_runner.py`](src/walle/react_runner.py) (`max_iterations`, `max_execution_time`, `handle_parsing_errors`, `early_stopping_method`), tool surface from [`src/walle/tools/wm_tools.py`](src/walle/tools/wm_tools.py), HTTP client [`src/walle/wm_api_client.py`](src/walle/wm_api_client.py), env `WM_API_BASE_URL`. |
| **Relationship to Phase 4** | One paragraph: Phase 5 is **additive**—[`src/walle/agent.py`](src/walle/agent.py) `_run_react_turn` builds `system_context` from `self._strategy.system_prompt + "\n\n" + retrieval_bundle.context_block + tool_grounding` (RAG block unchanged when retrieval is on). |
| **Advantages over Phase 4 only** | Bullet list each tied to **evidence** (file or generated md): (1) **Transactional grounding** — static policy RAG cannot assert live order/shipment/return facts; e.g. generated table in [`src/phase4_retrieval_comparison.md`](src/phase4_retrieval_comparison.md) row for “package says delivered…” shows retrieval `no_relevant_policy` / generic guidance vs tools path in [`src/phase5_tool_usage.md`](src/phase5_tool_usage.md) (order + shipments). (2) **Structured side effects** — HITL `create_support_case` / `create_return_request` with customer-visible `case_id` / `return_id` and logging fields on `AgentResult` (same `agent.py` wiring). (3) **Tool routing + product rules** — refund vs return vs read paths documented in [`src/phase5_tool_usage.md`](src/phase5_tool_usage.md); cancel not exposed as tool (comment + design in `wm_tools.py`). (4) **Runtime safeguards** — ReAct limits + ORD\_ guard / programmatic `get_order` sync described in `react_runner.py` and summarized in [`src/README.md`](src/README.md) Phase 5 section. |
| **Failure modes to watch** | Parallel to Phase 4 list: wm_api down / bad `WM_API_BASE_URL`, wrong-tool selection (rubric “incorrect” section), embedding/RAG errors still possible when RAG is on, `AgentExecutor` parse/stop edge cases. |
| **Evidence index** | Explicit links: **`phase4_retrieval_comparison.md`** (Phase 4 boundary), **`phase5_tool_usage.md`** (rubric + transcript placeholders), **`PYTHONPATH=src python -m unittest discover -s src/walle/tests -p 'test_*.py' -v`** highlighting [`src/walle/tests/test_phase5.py`](src/walle/tests/test_phase5.py) (httpx errors, `extract_tool_metadata`, ORD\_ helpers). Optionally one sentence: live **Phase 5 vs “tools off”** transcript table can be added later (same pattern as `compare_retrieval.py`); not required to ship a useful first version if the doc clearly cites existing artifacts. |

No new comparison script is strictly necessary for a strong first doc if the write-up cites **`phase4_retrieval_comparison.md`** plus **tests** + **rubric**; add a script only if you want symmetric automation to Phase 4’s `compare_retrieval.py`.

## README (workspace rule)

Project rule: keep [`src/README.md`](src/README.md) phases in separate sections and reflect new artifacts. In **Phase 5**, add a bullet or subheading linking **`phase5_findings.md`** next to the existing **`phase5_tool_usage.md`** pointer so graders can find tuning notes and “vs Phase 4” rationale in one place.

## Deliverables

1. New **`src/phase5_findings.md`** (content as above).
2. Small **`src/README.md`** edit: link to `phase5_findings.md` under Phase 5.
