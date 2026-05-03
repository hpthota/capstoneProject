---
name: Phase 2 PDF report
overview: Add a small Python generator that runs the existing `Agent` on scripted prompts, embeds full user/assistant text plus intent metadata in a multi-section PDF, and summarizes the two baseline limitations plus why the build is insufficient for real users—drawing from [`BasicPyAgent/README.md`](BasicPyAgent/README.md) and [`demo_prompts.txt`](BasicPyAgent/demo_prompts.txt).
todos:
  - id: dep-fpdf2
    content: Add fpdf2 to capstone requirements.txt
    status: completed
  - id: script-report
    content: Create BasicPyAgent/scripts/generate_phase2_report.py with scenarios, Q&A, README-sourced insufficiency text, fpdf2 output
    status: completed
  - id: reports-dir-readme
    content: Add BasicPyAgent/reports/.gitkeep and README subsection for generating the PDF
    status: completed
isProject: false
---

# BasicPyAgent Phase 2 PDF report

## Goal

Produce a **submission-ready PDF** that satisfies the Phase 2 brief:

- Demonstrate **at least two** baseline limitations (already documented in code and [`BasicPyAgent/demo_prompts.txt`](BasicPyAgent/demo_prompts.txt): **no live order grounding**, **brittle keyword / typo routing**).
- Show **sample interactions and responses** (full user text + full agent reply + `intent_id` / `template_key`).
- Explain **why this version is insufficient for real users** (condensed from the README section *Why this version is insufficient for real users*, lines 49–60).

## Important constraint (current logging)

[`BasicPyAgent/logging_config.py`](BasicPyAgent/logging_config.py) intentionally logs **no** full user message and **no** response body—only metadata (`intent_id`, `template_key`, length, hash). So the PDF cannot be “export JSONL only”; the generator must **run the agent** (or parse a separate transcript) to capture **responses** for the report.

The PDF can still include a short **“Log-style metadata”** subsection per sample (same fields as JSONL) to tie evidence to your logging design, while the main evidence is a **Q&A table** with full text.

## Approach

1. **Add a report generator script** under [`BasicPyAgent/scripts/generate_phase2_report.py`](BasicPyAgent/scripts/generate_phase2_report.py) (new `scripts/` folder next to `demo_prompts.txt`).

   - `argparse`: `--out` (default `BasicPyAgent/reports/BasicPyAgent_Phase2_Report.pdf`), optional `--font-size`.
   - Build a fixed ordered list of **report scenarios** (not necessarily every line in `demo_prompts.txt`, but include at minimum):
     - **Limitation 1:** order status with `ORD_…` → `ORDER_STATUS_LIMITATION` response.
     - **Limitation 2:** typo `refnd` → `UNKNOWN` (contrast with a third optional line: correct spelling `refund` → returns template) to make the brittle-routing point obvious.
     - Optional short extras: escalation + safety refusal (already in demo file) for richness—keep PDF under ~6–8 pages.
   - For each scenario: `Agent(enable_logging=False)`, call `run_turn`, collect `user`, `response`, `intent_id`, `template_key`, `refusal`, `escalation`.
   - Compose PDF sections: title/metadata (date, repo name), **Introduction**, **Two limitations** (each: narrative + Q&A + metadata row), **Why insufficient for real users** (bullets from README), **Reproduction** (exact commands: `PYTHONPATH=. python3 -m BasicPyAgent --prompt "…"` and `python3 BasicPyAgent/scripts/generate_phase2_report.py`).

2. **PDF library:** add **`fpdf2`** to root [`requirements.txt`](requirements.txt) (small, pure-Python). In the script, use **DejaVu** fonts bundled with `fpdf2` so Unicode (quotes, dashes) renders reliably.

3. **Output location:** write to [`BasicPyAgent/reports/`](BasicPyAgent/reports/) (new directory). Add [`BasicPyAgent/reports/.gitkeep`](BasicPyAgent/reports/.gitkeep) so the folder exists in git; **do not** require committing the generated PDF (user can add it to submission zip locally). Mention in [`BasicPyAgent/README.md`](BasicPyAgent/README.md) one short subsection: *Phase 2 PDF report* with `pip install -r requirements.txt` and the generator command.

4. **No change to default runtime logging** unless you explicitly want optional `response_id` in JSONL later—out of scope; the report script is self-contained.

```mermaid
flowchart LR
  script[generate_phase2_report.py]
  agent[Agent.run_turn]
  pdf[FPDF2_output]
  script --> agent
  agent --> pdf
```

## Verification (post-implementation)

- From repo root: `pip install -r requirements.txt`, then `PYTHONPATH=. python3 BasicPyAgent/scripts/generate_phase2_report.py`.
- Open the PDF: two limitation sections present, full prompts and full responses visible, insufficiency section present, reproduction commands present.

## Files to touch

| File | Change |
|------|--------|
| [`requirements.txt`](requirements.txt) | Add `fpdf2` with a lower bound (e.g. `>=2.7.0`). |
| [`BasicPyAgent/scripts/generate_phase2_report.py`](BasicPyAgent/scripts/generate_phase2_report.py) | New generator. |
| [`BasicPyAgent/reports/.gitkeep`](BasicPyAgent/reports/.gitkeep) | Ensure directory tracked. |
| [`BasicPyAgent/README.md`](BasicPyAgent/README.md) | Short “Generate Phase 2 PDF report” blurb. |

## Out of scope

- Editing the plan file you attached.
- Changing PII-safe JSONL schema for production runs (report uses in-memory Q&A only).
