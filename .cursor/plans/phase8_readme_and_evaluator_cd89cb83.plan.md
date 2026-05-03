---
name: Phase8 README and Evaluator
overview: Rewrite `src/README.md` into an outline-first final product README, move phase-detail content into `phases_dev` phase files, and design a final deployment evaluator with shell orchestration plus Python validation/reporting.
todos:
  - id: rewrite-readme
    content: Rewrite `src/README.md` using `src/readmeoutline.md` as primary structure and keep only final-product content plus phase evidence index.
    status: completed
  - id: phase-doc-alignment
    content: Move/relink phase-specific findings into matching `phases_dev` files and fix all README cross-links to canonical paths.
    status: completed
  - id: design-final-evaluator
    content: Implement final deployment evaluator as shell orchestrator + Python detailed checker with structured summary output.
    status: completed
  - id: update-test-docs
    content: Update README testing/deployment instructions to use final evaluator and consistent test command paths.
    status: completed
  - id: verify-end-to-end
    content: Run validation commands and ensure evaluator behavior and docs are deployment-evaluator friendly.
    status: completed
isProject: false
---

# Phase 8 Finalization Plan

## Goal
Finalize project documentation and validation flow for deployment evaluation by:
- Converting `src/README.md` into a product-handbook style README based on `src/readmeoutline.md`.
- Relocating phase-specific development findings out of the main README into `phases_dev` files.
- Creating a final evaluator workflow with a shell entrypoint and Python-based detailed checks/reporting.

## Scope and File Targets
- Main README rewrite: [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/README.md`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/README.md)
- Outline reference: [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/readmeoutline.md`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/readmeoutline.md)
- Phase evidence destination: [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/phases_dev/phases.md`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/phases_dev/phases.md) and per-phase findings files in `phases_dev`.
- Existing regression gate baseline: [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/scripts/phase8_regression_gate.sh`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/scripts/phase8_regression_gate.sh)
- Test suite sources: [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/tests`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/tests) and [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/wm_api/tests`](/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/wm_api/tests)

## Documentation Restructure Strategy
- Replace the current phase-by-phase narrative in `src/README.md` with an outline-first structure matching `src/readmeoutline.md` sections.
- Keep `src/README.md` focused on final product state (architecture, usage, deployment, testing strategy, safety, observability, limitations, roadmap).
- Add a concise “Phase Evidence Index” section in `src/README.md` linking each phase to its canonical `phases_dev` file.
- Ensure each phase’s findings remain in corresponding files:
  - Phase 3: `phase3_findings.md`, `phase3_prompt_comparison.md`
  - Phase 4: `phase4_findings.md`, `phase4_retrieval_comparison.md`
  - Phase 5: `phase5_findings.md`, `phase5_tool_usage.md` (v1 docs treated as archive)
  - Phase 6: `phase6_findings.md` (v1 as archive)
  - Phase 7: `phase7_findings.md`
  - Phase 8: `phase8_findings.md`
- Normalize cross-links so the README points to `phases_dev/*` paths correctly.

## Final Evaluator Design (Shell + Python)
- Create a shell entrypoint script in `scripts/` (e.g., `final_deployment_evaluator.sh`) that orchestrates:
  - environment sanity checks
  - optional stack startup/health checks
  - baseline test suites (app + `wm_api`)
  - targeted smoke/readiness tests
  - invocation of a Python evaluator module for richer validation and report output
- Create a Python evaluator in `src/tests/` (or `src/walle/scripts/`) that:
  - runs/coordinates selected high-signal checks
  - captures pass/fail by category (readiness, regression, API smoke)
  - emits machine-readable summary (JSON) and clear console summary for evaluators
- Reuse existing `phase8_regression_gate.sh` logic where possible instead of duplicating test commands.
- Align all test import paths and command references with actual layout (`src/tests`, `wm_api/tests`) to avoid evaluator breakage.

## Execution Flow
```mermaid
flowchart TD
  readmeRewrite[RewriteSrcReadme]
  phaseRelocation[RelinkPhaseEvidenceToPhasesDev]
  shellEntry[CreateShellEntrypoint]
  pythonEval[CreatePythonEvaluator]
  docsAlign[UpdateDocsAndRunCommands]
  validate[RunFinalValidationPass]

  readmeRewrite --> phaseRelocation
  phaseRelocation --> shellEntry
  shellEntry --> pythonEval
  pythonEval --> docsAlign
  docsAlign --> validate
```

## Verification Plan
- Validate README completeness against all major `readmeoutline.md` sections.
- Verify all phase links in README resolve to `phases_dev` files.
- Execute evaluator script in a clean sequence and confirm non-zero exit on failure.
- Confirm evaluator output includes both human-readable summary and JSON artifact.
- Run lints/tests relevant to changed scripts/docs after implementation.

## Deliverables
- Finalized product-focused `src/README.md`.
- Updated/normalized phase findings placement and links in `phases_dev`.
- New final evaluator shell script + Python evaluator script.
- Updated testing/deployment usage section in README for evaluator handoff.