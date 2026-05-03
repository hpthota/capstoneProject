---
name: Phase3 vs Phase2 report
overview: Add a reproducible Markdown report under `BasicPyAgent/reports/` that contrasts Phase 2 (`BasicPyAgent`) with Phase 3 (`src/walle`), including side-by-side outputs from running both code paths on the same fixed prompts plus explicit reproduction commands and log-shape evidence.
todos:
  - id: report-script
    content: "Add `BasicPyAgent/scripts/generate_phase2_vs_phase3_report.py`: dual sys.path, read eval prompts, run BasicPyAgent + walle agents, emit Markdown to `BasicPyAgent/reports/Phase2_vs_Phase3_Report.md` with skip logic when no API key"
    status: completed
  - id: report-sections
    content: "Template sections: matrix, paired Q&A table, safety row, reproduction commands, interpretation bullets + link to `src/phase3_findings.md`"
    status: completed
  - id: discoverability
    content: Optional one-line pointer in `BasicPyAgent/README.md` to the new report + generator command
    status: completed
isProject: false
---

# Phase 3 vs Phase 2 evidence report (`BasicPyAgent/reports`)

## Goal

Produce **coursework-grade documentation** that states what Phase 3 improves over Phase 2, how the architectures differ, and **backs claims with execution artifacts** (captured stdout / structured fields), not prose alone. Output lives under **[`BasicPyAgent/reports/`](BasicPyAgent/reports/)** as requested (create directory if missing).

## Deliverable shape

- **Primary file:** [`BasicPyAgent/reports/Phase2_vs_Phase3_Report.md`](BasicPyAgent/reports/Phase2_vs_Phase3_Report.md) (Markdown so it is diff-friendly and does not duplicate Phase 2’s PDF font pipeline unless you explicitly want PDF later).
- **Generator:** new script **[`BasicPyAgent/scripts/generate_phase2_vs_phase3_report.py`](BasicPyAgent/scripts/generate_phase2_vs_phase3_report.py)** run from **repo root** so it can:
  - `sys.path` insert **repo root** (for `BasicPyAgent`) and **`src/`** (for `walle`) — same pattern as existing [`BasicPyAgent/scripts/generate_phase2_report.py`](BasicPyAgent/scripts/generate_phase2_report.py) repo-root detection (`parents[2]` from `BasicPyAgent/scripts/...`).

The script **regenerates** the Markdown each run (timestamp + git-less “generated at” ISO time in the header).

## Report content (sections)

1. **Scope recap** — Phase 2: rules + templates, no LLM, no tools ([`BasicPyAgent/agent.py`](BasicPyAgent/agent.py)). Phase 3: OpenAI chat + selectable strategies + same *class* of safety pre-check ported into [`src/walle/safety.py`](src/walle/safety.py); optional policy excerpts in [`src/walle/prompts.py`](src/walle/prompts.py); no `wm_api` yet.

2. **Capability matrix** — short table: semantic NLU, multi-turn (REPL/UI), logging fields (`strategy_id`, `llm_called`, `model` in [`src/walle/logging_jsonl.py`](src/walle/logging_jsonl.py) vs Phase 2 [`BasicPyAgent/logging_config.py`](BasicPyAgent/logging_config.py)), limitations (hallucination risk vs brittle `UNKNOWN`).

3. **Execution evidence — paired prompts**  
   - Embed a **fixed prompt list** (8–10 strings) aligned with [`src/walle/data/eval_prompts.txt`](src/walle/data/eval_prompts.txt) (read that file at generation time so one source of truth).  
   - For each prompt:
     - **Phase 2:** `BasicPyAgent.agent.Agent(enable_logging=False).run_turn(prompt)` → capture `response`, `intent_id`, `template_key`, `refusal`, `escalation`.  
     - **Phase 3:** `walle.agent.Agent(strategy_id="safety_first", enable_logging=False).run_turn(prompt)` → capture `response`, `intent_id`, `template_key`, `refusal` (and note `strategy_id`).  
   - Render a **Markdown table** (or subsections) with these columns so the doc is self-contained evidence.  
   - **OpenAI guard:** if `OPENAI_API_KEY` is missing or placeholder-only after [`walle.local_secrets.bootstrap_openai_env_from_streamlit_secrets()`](src/walle/local_secrets.py), write `*(Phase 3 row skipped — no API key)*` for Phase 3 cells while still filling Phase 2 rows (always runnable offline).

4. **Safety parity smoke evidence**  
   - One row using an attack phrase (e.g. from eval file or a dedicated constant) showing Phase 2 template refusal vs Phase 3 refusal **before** LLM (same high-level behaviour; cite `template_key` / `intent_id`).

5. **Reproduction block**  
   - Exact commands: regenerate report (`PYTHONPATH=.:src python BasicPyAgent/scripts/generate_phase2_vs_phase3_report.py` or equivalent), run Streamlit, run `compare_prompts.py`, run Phase 2 PDF script if relevant.  
   - Note dependency: `pip install -r requirements.txt` for Phase 3 rows.

6. **Interpretation (short, honest)**  
   - 3–5 bullets: where Phase 3 clearly wins (paraphrase, policy explanation nuance), where Phase 2 was more predictable, where Phase 3 still fails (no live order data until Phase 5). Link to existing narrative [`src/phase3_findings.md`](src/phase3_findings.md) as companion reading, not duplicate full text.

## What we will not do (unless you ask later)

- **No PDF** in the first pass (avoids font embedding complexity from [`generate_phase2_report.py`](BasicPyAgent/scripts/generate_phase2_report.py)); Markdown is sufficient for “evidence from execution.”  
- **Do not** add a runtime import from `walle` → `BasicPyAgent` (unchanged); the report script is one-way tooling under `BasicPyAgent/scripts/`.

## Optional README pointer

One sentence in [`BasicPyAgent/README.md`](BasicPyAgent/README.md) under Phase 2 PDF section: “Phase 3 vs Phase 2 comparison report: see `BasicPyAgent/reports/` + generator script” — keeps discoverability without coupling the agents.

```mermaid
flowchart LR
  subgraph gen [Report_generator]
    script[generate_phase2_vs_phase3_report_py]
  end
  subgraph p2 [Phase2]
    bpa[BasicPyAgent_Agent]
  end
  subgraph p3 [Phase3]
    walle[walle_Agent_safety_first]
  end
  script -->|"run_turn per prompt"| bpa
  script -->|"run_turn per prompt"| walle
  script -->|"write"| md[BasicPyAgent_reports_md]
```
