# Package `walle` — turn pipeline and module map

This package is the **agent core** for WALLE: one customer **turn** flows through safety layers, mandatory policy retrieval, session memory + planner, LangChain ReAct with `wm_api` tools, response normalization, optional output validation, persistence, and JSONL logging. The **authoritative order** of stages is implemented in `[agent.py](agent.py)` (`Agent.run_turn` and `_run_react_turn`).

The **Streamlit UI** calls `Agent.run_turn` from `[../frontend/app.py](../frontend/app.py)`. The **mock retail API** used by tools is `[../../wm_api/](../../wm_api/)` (see `[../../wm_api/README.md](../../wm_api/README.md)`). Automated tests live under `[../tests/](../tests/)`.

---

## Turn pipeline (high level)

```mermaid
flowchart TD
  subgraph entry [Entry]
    UI[frontend_app]
  end
  subgraph agentTurn [Agent_run_turn]
    S1[safety_regex]
    S2[safety_classifier_optional]
    RAG[mandatory_RAG]
    MP[memory_and_planner]
    ReAct[react_runner_ReAct]
    Post[normalize_and_templates]
    Val[output_validator_optional]
    Persist[memory_upsert]
    Log[logging_jsonl]
  end
  UI --> S1
  S1 --> S2
  S2 --> RAG
  RAG --> MP
  MP --> ReAct
  ReAct --> Post
  Post --> Val
  Val --> Persist
  Persist --> Log
```



**Ordered stages** (happy path):

1. **Regex safety** — fast policy-attack patterns; may short-circuit to a refusal template.
2. **LLM safety classifier** (optional, `enable_safety_classifier=True` by default) — second layer for obfuscated unsafe input via `[safety_classifier.py](safety_classifier.py)` / `[safety.py](safety.py)` `precheck_with_llm_classifier`.
3. **Mandatory RAG** — `[turn_pipeline.py](turn_pipeline.py)` `run_policy_retrieval` → `[retrieval.py](retrieval.py)` (Chroma + embeddings when no injected retriever).
4. **Memory + planner** — `[persistent_memory.py](persistent_memory.py)` merge/format; `[planner.py](planner.py)` + `[llm_client.py](llm_client.py)` for plan JSON; `[prompts.py](prompts.py)` / `[templates.py](templates.py)` supply strategy and fixed customer copy.
5. **ReAct + tools** — `[react_runner.py](react_runner.py)` (and `[react_template.py](react_template.py)` for the scratchpad template); tools in `[tools/wm_tools.py](tools/wm_tools.py)` call `[wm_api_client.py](wm_api_client.py)`.
6. **Post-ReAct normalization** — iteration-limit wording, feedback footer strip, `WM_API_UNAVAILABLE` when tools show transport failure without a successful order/ticket (`[react_runner.py](react_runner.py)`, `[templates.py](templates.py)`).
7. **Output validation** (optional, `enable_output_validation=True` by default) — `[output_validator.py](output_validator.py)`; may append disclaimer text from templates.
8. **Persist memory** — `[persistent_memory.py](persistent_memory.py)` upsert for the session.
9. **Log** — `[logging_jsonl.py](logging_jsonl.py)` append-only turn records.

**Outside a single turn** (Streamlit / adaptation): `[adaptation_rules.py](adaptation_rules.py)` and `[feedback_persistence.py](feedback_persistence.py)` adjust retrieval params and record thumbs feedback; see `[../frontend/app.py](../frontend/app.py)`.

---

## Module index


| Stage / concern   | File                                                   | Role                                                                                |
| ----------------- | ------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| Orchestration     | `[agent.py](agent.py)`                                 | `Agent` / `AgentResult`; wires all stages; dependency injection for tests.          |
| Safety (regex)    | `[safety.py](safety.py)`                               | `precheck_user_input`; shared helpers for LLM classifier path.                      |
| Safety (LLM)      | `[safety_classifier.py](safety_classifier.py)`         | Types and prompts for optional second-layer classifier.                             |
| RAG entry         | `[turn_pipeline.py](turn_pipeline.py)`                 | `run_policy_retrieval` — mandatory retrieval call used by `Agent`.                  |
| Retrieval         | `[retrieval.py](retrieval.py)`                         | Chroma index build/load, `RetrievalBundle`, `LangChainPolicyRetriever`.             |
| Memory            | `[persistent_memory.py](persistent_memory.py)`         | Allowlisted session memory merge, format, TTL store.                                |
| Planner           | `[planner.py](planner.py)`                             | JSON plan from LLM; plan block for system context.                                  |
| Planner LLM       | `[llm_client.py](llm_client.py)`                       | `OpenAIChatClient` (cached SDK) for planner completions.                            |
| Prompt strategies | `[prompts.py](prompts.py)`                             | `PromptStrategy`, RAG / feedback rules text.                                        |
| Fixed copy        | `[templates.py](templates.py)`                         | Refusal, error, iteration-limit, WM API unavailable, validation disclaimer strings. |
| ReAct runtime     | `[react_runner.py](react_runner.py)`                   | `AgentExecutor`, programmatic sync + summarizer, step metadata, trace config. Policy fast-path (`no_order_id_query`) bypasses executor for no-`ORD_*` turns. |
| ReAct template    | `[react_template.py](react_template.py)`               | ReAct scratchpad `PromptTemplate`; chat history formatters for ReAct/planner.       |
| HTTP tools        | `[wm_api_client.py](wm_api_client.py)`                 | Sync httpx client to `wm_api`; error envelopes, truncation.                         |
| LangChain tools   | `[tools/wm_tools.py](tools/wm_tools.py)`               | Tool definitions bound to `WmApiClient`.                                            |
| Logging           | `[logging_jsonl.py](logging_jsonl.py)`                 | JSONL records, PII-safe fields, rotation.                                           |
| Adaptation        | `[adaptation_rules.py](adaptation_rules.py)`           | Feedback → next `k` / threshold / strategy params.                                  |
| Feedback I/O      | `[feedback_persistence.py](feedback_persistence.py)`   | Session + global JSON stores for feedback events.                                   |
| Output checks     | `[output_validator.py](output_validator.py)`           | Post-generation validation hooks on assistant reply.                                |
| Secrets / env     | `[local_secrets.py](local_secrets.py)`                 | Dotenv + Streamlit secrets bootstrap for API keys.                                  |
| Telemetry         | `[chroma_noop_telemetry.py](chroma_noop_telemetry.py)` | Chroma product telemetry no-op for offline/embed builds.                            |
| CLI               | `[cli.py](cli.py)`, `[__main__.py](__main__.py)`       | Console entrypoints (`python -m walle`, index-build, etc.).                         |
| Package export    | `[__init__.py](__init__.py)`                           | Lazy export of `Agent`, `AgentResult`, `default_strategy_id`.                       |


### Scripts (`walle/scripts/`)


| File                                                           | Role                                              |
| -------------------------------------------------------------- | ------------------------------------------------- |
| `[scripts/compare_retrieval.py](scripts/compare_retrieval.py)`         | Compare retrieval behavior / bundles.                                          |
| `[scripts/compare_prompts.py](scripts/compare_prompts.py)`             | Compare prompt strategies offline.                                             |
| `[scripts/phase6_live_eval.py](scripts/phase6_live_eval.py)`           | Live-ish evaluation harness for planner + memory.                             |
| `[scripts/run_eval_catalog_live.py](scripts/run_eval_catalog_live.py)` | Live catalog run (`WALLE_EVAL_CATALOG_LIVE=1`) → `artifacts/eval_runs/*.jsonl`. |
| `[scripts/demoREADME.md](scripts/demoREADME.md)`                       | End-to-end and phase-specific demo runbook.                                    |


### Package `tools`


| File                                     | Role               |
| ---------------------------------------- | ------------------ |
| `[tools/__init__.py](tools/__init__.py)` | Subpackage marker. |


---

## Related paths (repo)

- **Chat UI:** `[../frontend/app.py](../frontend/app.py)`
- **Mock API:** `[../../wm_api/README.md](../../wm_api/README.md)`
- **Tests:** `[../tests/](../tests/)`
- **Capstone narrative:** `[../Walle.md](../Walle.md)`, `[../../projectDetail.md](../../projectDetail.md)`

When you add a new module that participates in `**Agent.run_turn`**, add a row to the **Module index** table above in the same change.

## Documentation ownership policy

- `src/README.md` owns repo-level system context: architecture summary, setup, config, deployment, testing, and operations guidance.
- `src/walle/README.md` owns package-level runtime internals: turn-stage order, module map, and pipeline semantics.
- Pipeline/module behavior changes should update `src/walle/README.md` first, then sync the high-level summary in `src/README.md`.
- User-facing system summaries and operator/deployment workflows should be reflected in `src/README.md`.
- Any PR that changes `walle/agent.py` stage sequencing or module responsibilities must update both READMEs in the same PR.
- If statements conflict, treat package-internal stage details in `src/walle/README.md` as authoritative; keep `src/README.md` as the high-level operational guide.
- Keep cross-references minimal: `src/README.md` links inward for internals, while `src/walle/README.md` links outward only for surrounding system context.

