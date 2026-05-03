---
name: Phase 6 Planning Memory
overview: Implement Phase 6 by adding an explicit planner pass (structured JSON) ahead of the existing LangChain ReAct + wm_api flow, layering session working memory and a small anonymous on-disk store with documented TTL/reset behavior, tests, JSONL-safe telemetry, and README/evidence docs—without LangGraph in this phase.
todos:
  - id: memory-modules
    content: Add persistent_memory.py (TTL, allowlist, reset) + session merge helper; gitignore store path; env WALLE_MEMORY_TTL_HOURS.
    status: completed
  - id: planner-module
    content: "Add planner.py: JSON schema prompt, parse+fallback, inject ## Plan into system_context for ReAct."
    status: completed
  - id: agent-wire
    content: "Wire Agent._run_react_turn: load/save memory by session_id, run planner, pass augmented system_context; extend logging_jsonl + optional AgentResult fields."
    status: completed
  - id: streamlit
    content: "frontend/app.py: stable walle_session_id, pass to run_turn, Clear chat resets memory per rules."
    status: completed
  - id: tests
    content: "test_phase6.py: TTL, reset, planner fallback, allowlist; no live API."
    status: completed
  - id: docs
    content: README Phase 6 section + phase6_findings.md (retention/reset + multi-turn example).
    status: completed
isProject: false
---

# Phase 6: Planning, memory, and context

## Requirements anchor ([src/phases.md](src/phases.md))

- Multi-step reasoning **or** planning logic → you chose **explicit planner + existing ReAct**.
- Short-term **or** long-term memory → you chose **both** with **written retention/TTL/reset rules** and **tests**.
- Demonstrate **improved multi-turn** conversation quality (concrete scenario + doc).

## Constraints from [src/projectDetail.md](src/projectDetail.md)

- **G2 PII non-persistence:** persistent memory must store only **non-sensitive, submission-safe** fields (e.g. last `ORD_*`, `case_id`, `return_id`, coarse intent/topic flags). **Do not** persist raw user messages, emails, phone numbers, or card data. Session “working memory” may hold the same allowlisted keys derived each turn from conversation (not a dump of full chat).

## Architecture (high level)

```mermaid
flowchart TD
  subgraph ui [Streamlit]
    Sess[session_state]
    Clear[Clear chat]
  end
  subgraph phase6 [Phase 6 layer]
    WM[WorkingMemory merge]
    PM[PersistentMemoryStore]
    PL[Planner LLM JSON]
  end
  subgraph existing [Existing Phase 4-5]
    RAG[RAG bundle]
    RU[react_runner.run_react_turn]
  end
  Sess --> WM
  PM --> WM
  WM --> PL
  PL --> RU
  RAG --> RU
  Clear --> WM
  Clear --> PM
```

1. **Anonymous session id:** On first load in [src/frontend/app.py](src/frontend/app.py), assign `st.session_state["walle_session_id"]` (UUID). Pass this id into `Agent.run_turn` (new optional kwargs or a small `TurnContext` / dict) so the backend can load/save persistent slices.
2. **Persistent store:** New module (e.g. [`src/walle/persistent_memory.py`](src/walle/persistent_memory.py)) using a **gitignored** JSON or SQLite file under `src/walle/` (mirror pattern of Chroma: document path in README, add to `.gitignore` if missing). Record: `session_id`, `updated_at`, allowlisted fields only, **TTL** enforced on read/write (default constants in one place, e.g. 24h or 7d—pick one default and document; make overridable via env `WALLE_MEMORY_TTL_HOURS` for graders).
3. **Session working memory:** Merge order from: (a) allowlisted extractions from current + recent user turns (reuse [`extract_order_ids_from_text`](src/walle/react_runner.py) where appropriate), (b) last successful `case_id` / `return_id` from `AgentResult`, (c) persistent store for same `session_id`. Feed a compact **“Memory block”** string into planner + ReAct `system_context` (escaped like RAG snippets via existing brace-escaping path).
4. **Explicit planner:** New [`src/walle/planner.py`](src/walle/planner.py)—single **low-temperature** OpenAI call (reuse [`OpenAIChatClient`](src/walle/llm_client.py) or `ChatOpenAI` for consistency with ReAct) returning **strict JSON** schema, e.g. `{ "subgoals": [...], "info_needed": [...], "suggested_tools": [...], "notes": "..." }`. On JSON parse failure, **deterministic fallback** (empty subgoals + safe note) so the agent never hard-fails. Inject planner output into `system_context` for [`react_runner.run_react_turn`](src/walle/react_runner.py) (append a short “## Plan” section after strategy + RAG + tool grounding).
5. **Orchestration hook:** [`src/walle/agent.py`](src/walle/agent.py) `_run_react_turn`: after retrieval bundle, run **merge memory → planner →** existing `react_runner.run_react_turn`. Optionally extend [`AgentResult`](src/walle/agent.py) with `plan_summary: str | None` for UI/debug (not required for rubric but useful).
6. **Reset behavior:** “Clear chat” clears Streamlit messages **and** session working-memory scratch **and** deletes or tombstones the persistent row for `walle_session_id` (document exact behavior). TTL pass prunes stale rows on read or periodic write.
7. **Logging:** Extend [`src/walle/logging_jsonl.py`](src/walle/logging_jsonl.py) `build_log_record` with optional non-PII fields: `session_id` (UUID ok), `memory_keys_present` (booleans or enum list), `planner_ok` (bool), **never** log full plan text if it could echo user PII—prefer hashed or truncated allowlisted summary.

## Tests ([`src/walle/tests/`](src/walle/tests/))

- New `test_phase6.py` (or split): planner JSON parse + fallback; TTL eviction; reset clears store entry; merge logic does not persist disallowed patterns (simple regex tests: email-like strings not written).
- Mock LLM for planner unit tests (no network).

## Documentation (required by workspace rule)

- Add **Phase 6** section to [src/README.md](src/README.md): behavior, env vars, how to clear memory, where store lives, safety allowlist.
- Add [src/phase6_findings.md](src/phase6_findings.md) (or `phase6_memory.md`): retention/TTL/reset rules, one **before/after** multi-turn example showing planner + memory improving a follow-up (“cancel it” without repeating full status when `ORD_*` is only in prior turn—aligned with existing guardrail intent).

## Out of scope for this phase (explicit)

- **LangGraph / Variation 2 graph** (deferred per your choice).
- Storing full transcripts or PII in long-term store.

## Risk note

Planner adds **one extra LLM call per turn** when ReAct is on; document latency impact in findings; keep planner prompt short and JSON-only.
