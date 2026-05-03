---
name: Edge Case Calibration
overview: Expand the evaluation suite from 4 to 10–20 targeted edge cases and retune confidence thresholds using measured pass/fail and score distributions. This will turn current defaults into a more production-reliable calibration backed by broader evidence.
todos:
  - id: expand-eval-cases
    content: Add 12 rubric-aligned edge cases covering follow-ups, refusals, ambiguities, citations, and multi-policy synthesis.
    status: completed
  - id: improve-eval-runner
    content: Enhance evaluate.py to load external case definitions and emit richer pass/fail diagnostics.
    status: completed
  - id: add-threshold-sweep
    content: Add threshold sweep mode and ranking output for retrieval_threshold, avg_score_threshold, and min_score_gap.
    status: completed
  - id: retune-defaults
    content: Select best-performing thresholds from expanded benchmark and update AppConfig defaults.
    status: completed
  - id: sync-docs-and-validate
    content: Update README defaults/commands and run final expanded evaluation to confirm results.
    status: completed
isProject: false
---

# Edge-Case Expansion and Retuning Plan

## Objective

Strengthen threshold calibration by broadening `evaluate.py` test coverage and retuning `retrieval_threshold`, `avg_score_threshold`, and `min_score_gap` against a larger, rubric-aligned benchmark.

## Current Baseline

- Evaluator currently has 4 hardcoded cases in `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/evaluate.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/evaluate.py)`.
- Current defaults are already stricter in `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/config.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/src/rag_assistant/config.py)`:
  - `retrieval_threshold=0.55`
  - `avg_score_threshold=0.52`
  - `min_score_gap=0.01`

## Implementation Scope

- Core evaluator logic: `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/evaluate.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/evaluate.py)`
- Optional externalized case set (recommended new file): `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/data/eval_cases.json](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/data/eval_cases.json)`
- Threshold defaults: `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/src/rag_assistant/config.py](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/src/rag_assistant/config.py)`
- Documentation updates: `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/README.md](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2018%20Graded%20Assignment/README.md)`

## Case Expansion Strategy (Add 12 New Cases)

Create a 16-case total suite (4 existing + 12 new), balanced across categories:

- **Direct retrieval (3)**
  - straightforward policy lookup with expected factual token checks
- **Follow-up resolution (3)**
  - pronoun/ellipsis follow-ups requiring query rewrite + history grounding
- **Refusal behavior (4)**
  - out-of-scope/warranty/payment-dispute type questions that should refuse
- **Near-miss ambiguity (2)**
  - questions with partial lexical overlap but unsupported intent
- **Citation compliance (2)**
  - supported answers must include `Sources:` and mapped documents
- **Policy variance synthesis (2)**
  - compare Walmart vs Marketplace windows/channels in one response

## Evaluator Improvements

1. Externalize cases into `data/eval_cases.json` to make additions cheap and auditable.
2. Add stricter refusal checks:
  - exact fallback match for refusal cases
  - ensure refusal answers do not include fabricated citations
3. Add threshold-tuning run mode:
  - accept list/range candidates for the 3 thresholds
  - evaluate each combo and print ranked summary (accuracy + refusal precision)
4. Persist run artifacts to `data/eval_reports/` (timestamped JSON) for traceability.

## Retuning Method

- Run full case suite with current defaults (baseline report).
- Sweep candidate ranges:
  - `retrieval_threshold`: 0.50–0.62 (step 0.02)
  - `avg_score_threshold`: 0.47–0.58 (step 0.02)
  - `min_score_gap`: 0.005–0.03 (step 0.005)
- Select best candidate using priority order:
  1. zero failures on refusal cases
  2. maximize overall pass rate
  3. minimize false refusals on supported cases
- Update `AppConfig` defaults and sync README examples.

## Validation Criteria

- At least 16 total evaluation cases run successfully.
- Refusal-category pass rate = 100%.
- Overall pass rate >= 90% on expanded suite.
- New defaults and README are fully aligned.
- Evaluator produces reproducible JSON reports across runs.

## Execution Flow

```mermaid
flowchart TD
    defineCases[DefineExpandedCases] --> runBaseline[RunBaselineEval]
    runBaseline --> sweepThresholds[SweepThresholdCandidates]
    sweepThresholds --> scoreCandidates[RankByPassAndRefusalPrecision]
    scoreCandidates --> applyDefaults[UpdateConfigDefaults]
    applyDefaults --> syncDocs[SyncREADMEValues]
    syncDocs --> finalEval[RunFinalValidation]
```



## Risks and Mitigations

- Risk: overfitting thresholds to one tiny dataset.
  - Mitigation: diversify cases by intent type and ambiguity level.
- Risk: citation checks too shallow.
  - Mitigation: validate both presence of `Sources:` and expected source-file mentions.
- Risk: thresholds become too strict and increase false refusals.
  - Mitigation: include supported edge cases and optimize for refusal precision first, then recall.

