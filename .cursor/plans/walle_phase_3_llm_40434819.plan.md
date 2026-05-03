---
name: Walle Phase 3 LLM
overview: Implement Phase 3 as self-contained `src/walle` (OpenAI, prompt strategies, ported safety/logging, compare harness, evidence docs) plus a Streamlit chat UI under `src/frontend` that invokes Walle—no BasicPyAgent dependency.
todos:
  - id: scaffold-walle
    content: "Create `src/walle/`: port `safety.py` + `logging_jsonl.py` from BasicPyAgent into walle (copy logic; adjust module paths); add `agent.py`, `prompts.py`, `llm_client.py`, `cli.py`, `__main__.py`; extend log records with `strategy_id` / `model`"
    status: completed
  - id: deps-env
    content: Add `openai` and `streamlit` to root `requirements.txt`; document env vars, `PYTHONPATH=src python -m walle`, and `PYTHONPATH=src streamlit run src/frontend/app.py` in `src/walle/README.md` and/or `src/frontend/README.md`
    status: completed
  - id: streamlit-ui
    content: "`src/frontend/app.py` (or `Home.py`): chat UI with `st.session_state` history, prompt-strategy selector (default `safety_first`), single shared `walle.agent.Agent` instance; sidebar note for secrets (e.g. `.streamlit/secrets.toml` or env); no duplicate agent logic—thin view over `walle`"
    status: completed
  - id: eval-prompts
    content: "Add `src/walle/data/eval_prompts.txt` (or embedded list): 8–12 curated strings inspired by coursework themes—no runtime read of BasicPyAgent files"
    status: completed
  - id: compare-script
    content: "Implement `src/walle/scripts/compare_prompts.py`: grid queries × strategies; write `src/phase3_prompt_comparison.md` (or `src/walle/reports/`)"
    status: completed
  - id: phase3-writeup
    content: "Narrative doc: improvements vs keyword-only baseline conceptually (not coupled to BasicPyAgent), new failure modes, default = `safety_first` with justification"
    status: completed
  - id: tests-mock-openai
    content: "`src/walle/tests/`: mock OpenAI; safety short-circuit; logging fingerprint; `unittest discover` from repo root"
    status: completed
isProject: false
---

# Phase 3: LLM + prompt strategies (`src/walle`) + Streamlit UI (`src/frontend`)

## Product boundary (updated)

- **[`BasicPyAgent/`](BasicPyAgent/)** is a **temporary Phase 2 demo** only; it may be deleted before final submission and **must not** be imported or relied on by Walle.
- **Canonical application code** for the capstone lives under **[`src/walle/`](src/walle/)**. Phase 3 implements safety and logging **inside `src/walle`** by **moving/porting** the proven patterns from BasicPyAgent (`safety.py`, `logging_config.py` behaviour)—**copy the logic**, rename if helpful (e.g. `logging_jsonl.py`), and treat BasicPyAgent as a one-time reference while implementing, not a dependency.

## Locked-in choices

- **LLM:** OpenAI Chat Completions API via official **`openai` Python SDK**; configuration via **`OPENAI_API_KEY`** and **`OPENAI_MODEL`** (default e.g. `gpt-4o-mini` for cost/latency; override to `gpt-4o` when needed).
- **Code layout:** Python package **[`src/walle/`](src/walle/)** (`import walle` with **`PYTHONPATH=src`** from repo root). **No imports from `BasicPyAgent`.**
- **UI:** **[Streamlit](https://streamlit.io/)** app under **[`src/frontend/`](src/frontend/)** — primary way you (and demos) **run Walle** in the browser; CLI remains optional for scripting and CI.

## Streamlit frontend (new)

**Location:** e.g. [`src/frontend/app.py`](src/frontend/app.py) (single entry is enough for Phase 3; split modules later if the UI grows).

**Behaviour:**

- **`st.chat_message` / `st.chat_input`** (or equivalent) for a simple multi-turn chat; persist turns in **`st.session_state`** (e.g. list of `{role, content}` or your own shape).
- **Sidebar:** prompt-strategy dropdown populated from `walle.prompts` registry (default **`safety_first`**); optional “Clear chat”; short text on **secrets** — recommend **`OPENAI_API_KEY` in environment** or [Streamlit secrets](https://docs.streamlit.io/develop/concepts/connections/secrets-management) for demos; never log the key.
- **Invocation:** `from walle.agent import Agent` (or the public API you define); on each user message call the same **`Agent.run_turn`** path as the CLI so behaviour and logging stay consistent.
- **Errors:** surface API/auth failures in the UI with a user-safe message (no stack traces with secrets).

**Run command (document in README):** from repo root, with venv activated:

```bash
PYTHONPATH=src streamlit run src/frontend/app.py
```

(If Streamlit is picky about working directory, document `cd` to repo root explicitly.)

**Dependency:** add **`streamlit`** to root [`requirements.txt`](requirements.txt) alongside `openai`.

**Tests:** Streamlit UI is usually **manual** for Phase 3; optional later: thin extract of “format messages for agent” into a pure function under `walle` and unit-test that. Not required to close Phase 3 unless you want automated coverage.

## Requirements map (what Phase 3 must satisfy)

From [`src/phases.md`](src/phases.md): integrate an LLM; design/test multiple prompt strategies; compare outputs across variants; document improvements and new failure modes; select and justify a default prompt strategy.

Align prompts with [`src/Walle.md`](src/Walle.md) / [`src/projectDetail.md`](src/projectDetail.md): no fabricated order data without tools; refuse/escalate financial actions; PII-safe logging; clarification on ambiguity.

**Explicitly out of scope for Phase 3:** [`wm_api/`](wm_api/) HTTP tools, embeddings/RAG, LangChain ReAct/LangGraph (Phases 4–5+).

## Proposed package layout

```text
src/
  walle/
    __init__.py
    __main__.py
    cli.py
    agent.py
    prompts.py
    llm_client.py
    safety.py
    logging_jsonl.py
    data/
      eval_prompts.txt
    scripts/
      compare_prompts.py
    tests/
      ...
    README.md
  frontend/
    app.py                 # Streamlit entry
    README.md              # optional: one-screen run + screenshots note
```

- **PYTHONPATH:** `PYTHONPATH=src` for both `python -m walle` and `streamlit run src/frontend/app.py`.

## Prompt strategies (minimum 3)

Same as before: **`minimal`**, **`safety_first`** (recommended default), **`structured`**; optional **`cot_light`**.

## Comparison harness

- Prompt list lives under **`src/walle/data/eval_prompts.txt`** (or constants in code)—**do not** read [`BasicPyAgent/demo_prompts.txt`](BasicPyAgent/demo_prompts.txt) at runtime.
- Script writes **`src/phase3_prompt_comparison.md`** (or `src/walle/reports/…`) for submission evidence.

## Dependencies and config

- Root [`requirements.txt`](requirements.txt): **`openai>=1.0.0`**, **`streamlit>=1.28.0`** (floor as you prefer).
- Env: `OPENAI_API_KEY`, `OPENAI_MODEL`, optional `OPENAI_BASE_URL`.

## Testing (`walle` core)

- Mock OpenAI client; assert safety blocks skip LLM; assert log records omit raw user text and include `strategy_id` where applicable.

## Risks (Phase 3 write-up)

- Hallucinated order status without tools (mitigated in Phase 5 with `wm_api`).
- Residual injection risk: **`walle.safety`** is deterministic pre-filter only; document limits until hard gates in later phases.

**Removed from plan:** Optional README pointer from BasicPyAgent to Walle; BasicPyAgent stays untouched unless you independently delete it later.

```mermaid
flowchart LR
  subgraph ui [src_frontend]
    st[StreamlitChat]
  end
  subgraph core [src_walle]
    safety[SafetyPrecheck]
    agent[Agent_run_turn]
    llm[OpenAIClient]
    log[JSONL_log]
  end
  st --> agent
  agent --> safety
  safety -->|ok| llm
  llm --> agent
  agent --> log
```
