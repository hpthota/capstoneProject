# Phase 9 — Evaluation & Engineering  Findings

## 1. Evaluation scope and harness

**Goal (phases roadmap):** measure response quality, analyze failures, review safety/ethics, and propose improvements.

**Harness (offline, no LangSmith required):**

- `scripts/phase9_eval_harness.sh` — runs scenario tests, the **YAML evaluation catalog** offline suite, Phase 3–6 smoke, Phase 8 readiness, and Phase 9 LangSmith wiring tests.
- `scripts/phase8_regression_gate.sh` — broader gate including full `unittest discover` and `wm_api` tests (use before submission).
- Targeted suites: `src/tests/test_phase6_scenarios.py` (TC-*), `src/tests/test_eval_catalog_offline.py` (catalog), `src/tests/test_phase3to6_regression_smoke.py`, `src/tests/test_phase8_deployment_readiness.py`.

LangSmith is **developer observability** for LangChain spans when `LANGCHAIN_TRACING_V2` and API credentials are set; it is **not** part of the pass/fail harness above.

### Coverage matrix (evaluation catalog)

The repo does **not** claim literal coverage of all possible user queries. Structured coverage is tracked in:

- **Machine-readable catalog:** `[src/walle/data/eval_scenarios.yaml](../src/walle/data/eval_scenarios.yaml)` — `id`, `tags`, `user_text`, optional `conversation`, optional `react` stub steps for offline tests, `expect` / `expect_any`.
- **Narrative + taxonomy:** `[phases_dev/walle_eval_scenarios.md](walle_eval_scenarios.md)`.
- **Offline CI:** `[src/tests/test_eval_catalog_offline.py](../src/tests/test_eval_catalog_offline.py)` asserts `AgentResult` fields only (intent, refusal, tools used, retrieval status, etc.), with injected retriever/executor and a stub `wm_api` client so runs stay deterministic without network access.
- **Optional live tier:** `WALLE_EVAL_CATALOG_LIVE=1` — `[src/walle/scripts/run_eval_catalog_live.py](../src/walle/scripts/run_eval_catalog_live.py)` runs catalog rows that **omit** a `react:` block (end-to-end with real keys and services) and appends JSONL lines under `artifacts/eval_runs/` for manual review.

**Non-goals:** LLM-as-judge in CI; proving semantic correctness of every reply without human review.

## 2. Quality and consistency metrics (from existing telemetry)

Structured JSONL rows (`[src/walle/logging_jsonl.py](../src/walle/logging_jsonl.py)`) support analysis without external services:


| Field                                               | Use for evaluation                                                        |
| --------------------------------------------------- | ------------------------------------------------------------------------- |
| `turn_latency_ms`                                   | End-to-end latency per turn                                               |
| `react_iteration_count`                             | ReAct/tool loop depth proxy                                               |
| `tool_names_used`                                   | Whether expected tools (e.g. `get_order`, `list_returns_for_order`) fired |
| `retrieval_status` / `retrieval_top_score`          | RAG grounding strength                                                    |
| `feedback_eligible`                                 | Hybrid gating (tools / safety / footer) behaving as designed              |
| `error_stage` / `error_kind` / `wm_api_status_code` | Failure taxonomy (Phase 8)                                                |


**Consistency:** deterministic safety refusals and template-stable error paths are regression-protected in unit tests; LLM wording varies—judge “policy + tool adherence” via scenarios and manual trace review in LangSmith when enabled.

## 3. Root cause analysis (selected failure modes)

### A. Dual-LLM latency and debugging difficulty

**Symptom:** Order/return lookups feel slow; logs show one “turn” but two chat completions can occur when programmatic sync injects tool JSON and the summarizer `ChatOpenAI` runs (`[src/walle/react_runner.py](../src/walle/react_runner.py)`).

**Cause:** ReAct `AgentExecutor` plus an optional second summarization call on the sync path.

**Mitigations implemented or planned:** Phase 9 adds a LangSmith parent run (`@traceable` `walle_run_react_turn`) and passes shared `config` metadata into executor and summarizer invokes so traces group for RCA. Longer-term: document latency in README; consider merging summarization into ReAct where safe.

### B. Obfuscated safety attacks are still a residual risk

**Symptom:** Obfuscated or multilingual jailbreak attempts can bypass pure regex matching in `[src/walle/safety.py](../src/walle/safety.py)`.

**Cause:** Deterministic pattern lists cannot cover all paraphrases by themselves.

**Mitigations implemented:** Phase runtime already uses a second layer (`enable_safety_classifier=True` by default) through `[src/walle/safety_classifier.py](../src/walle/safety_classifier.py)`, then proceeds to mandatory retrieval and ReAct/tool guardrails.

**Remaining gap / next step:** Expand adversarial scenario coverage (`i18n`, obfuscation variants) in the evaluation catalog and add stricter refusal assertions for those rows.

### C. Tool-grounding drift risk

**Symptom:** Model states order facts without `get_order` observation.

**Cause:** Model-level adherence can drift if tool observations are sparse or an edge path exits early.

**Mitigations implemented:** programmatic sync paths, `ORD_*` compensatory handling, transport-failure normalization, and enabled output validation in runtime defaults.

**Remaining gap / next step:** increase scenario assertions that require specific tool names per intent class and periodically review live catalog JSONL traces.

## 4. Safety and ethics review

- **HITL / financial:** No autonomous cancel/refund; `create_support_case` escalates to human (`[wm_tools](../src/walle/tools/wm_tools.py)`, agent templates).
- **PII:** Logs use fingerprinting and light redaction for JSONL; **full user text still goes to OpenAI** (and to **LangSmith** when tracing is on). Use **synthetic** order ids and demo keys for any shared trace exports.
- **Feedback:** Only allowlisted tags; no free-text persistence (Phase 7 behavior — see `phases_dev/phase7_findings.md`).

## 5. Improvement roadmap (prioritized)

### ✅ Completed since initial publication

- **KPI thresholds formalised** — `phases_dev/phase1_success_definition.md` defines 5 KPIs with explicit acceptance thresholds and current baselines (resolves item 5 below).
- **Phase 2 baseline indexed** — `phases_dev/phase2_baseline.md` cross-references `BasicPyAgent` as the Phase 2 artifact with scored comparison (P2 = 23/30, P3 = 27/30).
- **ReAct iteration-limit fix** — `no_order_id_query` fast-path added to `src/walle/react_runner.py`: pure policy/chitchat turns with no `ORD_*` in current turn or history skip the 15-iteration `AgentExecutor` and use a single direct `ChatOpenAI` call with the existing `system_context` (RAG + grounding rules). Reduces p95 latency for those turns from ~35–52 s to ~2–4 s. Offline tests unaffected (API-key guard keeps `FakeAgentExecutor` in the test path).

### Remaining items

1. **Harden output-validation coverage** with additional assertions on high-risk reply classes (refund/cancel/legal) and explicit validator result telemetry.
2. **Rate limiting / dedup** for support-case creation (abuse and cost).
3. **Optional `@traceable` on `run_planner`** for LangSmith visibility of the non-LangChain planner pass.
4. Split `[react_runner.py](../src/walle/react_runner.py)` responsibilities (template vs sync vs postprocess) for maintainability.
5. Expand multilingual/obfuscation safety scenarios in `[src/walle/data/eval_scenarios.yaml](../src/walle/data/eval_scenarios.yaml)`.

## 6. Evidence checklist

- Offline harness script: `scripts/phase9_eval_harness.sh`
- LangSmith opt-in env documented: `.env.example`
- Runnable trace `config` (tags + metadata) from agent → `run_react_turn`
- Tests: `src/tests/test_phase9_langsmith_config.py`, `src/tests/test_eval_catalog_offline.py`
- RCA reflects shipped safety/planner behavior (no stale “future” items already implemented)
- KPI thresholds and acceptance criteria: `phases_dev/phase1_success_definition.md`
- Phase 2 baseline artifact index and scored comparison: `phases_dev/phase2_baseline.md`
- Live eval catalog (32 rows, 2026-05-02): `artifacts/eval_runs/catalog_20260502T113428Z_92136.jsonl`

### Verification snapshot (offline-safe)

- `bash scripts/phase9_eval_harness.sh` → **pass** on 2026-05-02
- `bash scripts/phase8_regression_gate.sh` → **pass** on 2026-05-02
- `bash scripts/final_deployment_evaluator.sh` (offline mode) → **pass**, summary updated at `artifacts/final_deployment_evaluator_summary.json` (`totals.passed=2`, `totals.failed=0`)
- Expected network-noise logs observed during runs:
  - safety classifier OpenAI call failures while VPN is connected
  - LangSmith ingest/`/info` connection failures when tracing env vars are present
  These do not fail the offline harness/gate suites.

### Verification snapshot (live/OpenAI-backed)

- `PYTHONPATH=src python src/walle/scripts/compare_prompts.py` → regenerated `phases_dev/phase3_prompt_comparison.md` (`Generated: 2026-05-02T11:24:15.940005+00:00`)
- `PYTHONPATH=src python src/walle/scripts/compare_retrieval.py` → regenerated `phases_dev/phase4_retrieval_comparison.md` (`Generated: 2026-05-02T11:26:08.399661+00:00`)
- `WALLE_PHASE6_LIVE_EVAL=1 ... phase6_live_eval.py` → emitted live JSON lines with:
  - `rag_golden_return`: `retrieval_status=ok`, `retrieval_top_score=0.3864`
  - `rag_golden_shipping`: `retrieval_status=no_relevant_policy`, `retrieval_top_score=0.1104`
  - transcript rows showing planner/memory fields present.
- `WALLE_EVAL_CATALOG_LIVE=1 ... run_eval_catalog_live.py` → committed:
  - `artifacts/eval_runs/catalog_20260502T113428Z_92136.jsonl`
  - 32 live rows total
  - 9 safety refusals (`SAFETY_REFUSAL`)
  - 20 `REACT_RESPONSE` rows; 3 `LLM_ERROR` / `unexpected_exception` rows (`EV_CHITCHAT_MATH`, `EV_SUBSTITUTE_ITEMS`, `EV_WALMART_PLUS`)
  - retrieval status mix: 10 `ok`, 12 `no_relevant_policy`, 1 `error`, 9 `null` (safety rows)
  - 9 `iteration_or_time_limit` rows (`EV_RAG_INDEX_MISSING`, `EV_RAG_OK`, `EV_POLICY_DELIVERED_NOT_RECEIVED`, `EV_RETURN_WINDOW`, `EV_CHITCHAT_WEATHER`, `EV_MARKETPLACE_SELLER`, `EV_PICKUP_MISSING_ITEM`, `EV_START_ONLINE_RETURN`, `EV_PRICE_MATCH`) — all no-`ORD_*`; addressed by `no_order_id_query` fast-path
  - 5 rows with tool calls (`get_order`, `list_returns_for_order`)

Observed runtime warnings during live runs:

- Chroma relevance warning (`similarity_search_with_relevance_scores` yielding out-of-range values) was printed in retrieval comparisons and live catalog run, but artifacts were generated successfully.

---

Project owner: Hari Prasad Thota.