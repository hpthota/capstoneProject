---
name: Phase 3 Walle LLM
overview: Add a new `src/walle` Python package that calls the OpenAI API with multiple versioned system prompts, reuses Phase 2 safety checks via import, compares outputs on a fixed prompt set, and documents prompt tradeoffs plus a justified default—without wiring `wm_api` (Phase 5) or RAG (Phase 4).
todos:
  - id: scaffold-package
    content: "Create `src/walle/` package: config, strategies registry, llm wrapper, agent.run_turn, __main__ CLI (PYTHONPATH=src:.)"
    status: pending
  - id: safety-wire
    content: Wire pre-LLM safety via imports from BasicPyAgent (no edits to BasicPyAgent)
    status: pending
  - id: logging
    content: JSONL logging aligned with Phase 2 PII rules + strategy/model fields
    status: pending
  - id: compare-script
    content: Add eval input file + `compare_prompts` script producing CSV/MD under reports or src
    status: pending
  - id: deps-tests-docs
    content: Add `openai` to requirements.txt; unittest with mocked client; `src/phase3_prompt_lab.md` structure + `src/walle` README runbook
    status: pending
isProject: false
---

# Phase 3: LLM + prompt strategies (`src/walle`)

## Locked decisions (from you)

- **LLM:** OpenAI API (`OPENAI_API_KEY`), default model **`gpt-4o-mini`** (configurable via env, e.g. `WALLE_OPENAI_MODEL`) to balance cost and quality for coursework runs.
- **Layout:** New package under [`src/walle/`](src/walle/) with a thin CLI; **[`BasicPyAgent/`](BasicPyAgent/) stays unchanged** as the Phase 2 rules-only baseline.

## Requirements map ([`src/phases.md`](src/phases.md) + [`src/Walle.md`](src/Walle.md) + [`src/projectDetail.md`](src/projectDetail.md))

| Phase 3 deliverable | How we satisfy it |
|-------------------|-------------------|
| Integrate LLM | Thin `OpenAI` client wrapper (chat completions), timeout + basic retry optional |
| Multiple prompt strategies | 3+ named strategies in code (e.g. `minimal`, `support_guardrails`, `chain_of_thought`) — versioned constants or YAML/JSON under `src/walle/prompts/` |
| Compare outputs | Script runs the same query set × strategies, writes **CSV + Markdown** under `src/walle/reports/` (or `reports/` gitignored like BasicPyAgent) |
| Document improvements / failure modes | One markdown artefact in **`src/`** (e.g. [`src/phase3_prompt_lab.md`](src/phase3_prompt_lab.md)) summarizing qualitative diffs, hallucination risk, verbosity, refusal behavior |
| Default prompt + justification | Same doc: pick one strategy as default with explicit tradeoffs |

**Out of scope for Phase 3** (per roadmap): [`wm_api/`](wm_api/) HTTP tools, embeddings/RAG, LangChain ReAct — those are Phases 4–5. Prompts may *mention* that order data will come from APIs later, but the model must not invent order IDs or statuses.

## Architecture

```mermaid
flowchart LR
  userInput[UserInput]
  safety[BasicPyAgent.safety]
  templates[BasicPyAgent.templates]
  llm[OpenAIChat]
  log[JSONL_logger]
  userInput --> safety
  safety -->|blocked| templates
  safety -->|ok| llm
  llm --> log
```

- **Safety:** Import [`BasicPyAgent/safety.py`](BasicPyAgent/safety.py) and [`BasicPyAgent/templates.py`](BasicPyAgent/templates.py) from repo root with `PYTHONPATH=.` so behavior matches Phase 2 refusals without duplicating strings.
- **Context for the model (no RAG yet):** Optional short, deterministic policy excerpt — either read the same first-N lines pattern as BasicPyAgent or a single bundled `src/walle/context/policy_snippet.txt` so prompts stay reproducible and small-token.

## Files to add (concrete)

| Path | Role |
|------|------|
| [`src/walle/__init__.py`](src/walle/__init__.py) | Package marker |
| [`src/walle/config.py`](src/walle/config.py) | Env: `OPENAI_API_KEY`, `WALLE_OPENAI_MODEL`, optional `WALLE_LOG_PATH` |
| [`src/walle/llm.py`](src/walle/llm.py) | `complete(system, user) -> str` using official `openai` SDK |
| [`src/walle/strategies.py`](src/walle/strategies.py) | Registry: `list_strategies()`, `get_system_prompt(name)` |
| [`src/walle/agent.py`](src/walle/agent.py) | `run_turn(user_text, strategy=...)` → dataclass result (response, strategy, blocked flag, model) |
| [`src/walle/logging_jsonl.py`](src/walle/logging_jsonl.py) | Extend Phase 2 style: **no full user text in logs**; add `strategy`, `model`, `response_len` / hash if useful |
| [`src/walle/__main__.py`](src/walle/__main__.py) | `python -m walle` with `PYTHONPATH=src`: `--prompt`, `--strategy`, `--list-strategies`, `--no-log` |
| [`src/walle/scripts/compare_prompts.py`](src/walle/scripts/compare_prompts.py) | Batch: inputs from a small `src/walle/eval/prompts_eval.txt` (or reuse lines from [`BasicPyAgent/demo_prompts.txt`](BasicPyAgent/demo_prompts.txt) non-comment subset) |
| [`src/phase3_prompt_lab.md`](src/phase3_prompt_lab.md) | Human-written template sections filled after first runs: comparison table embed, failure modes, **default = `…` because …** |
| [`src/walle/tests/test_agent.py`](src/walle/tests/test_agent.py) | Mock `openai` responses; assert safety short-circuit never calls API |

## Dependencies

- Add **`openai>=1.0`** to root [`requirements.txt`](requirements.txt) (same venv as `wm_api` / BasicPyAgent per repo convention).

## How to run (documented in `src/walle/README.md` or short section in phase3 doc)

```bash
cd /path/to/capstoneProject && source .venv/bin/activate
export OPENAI_API_KEY=...
PYTHONPATH=src:. python -m walle --prompt "Where is my order ORD_123?" --strategy support_guardrails
PYTHONPATH=src:. python -m walle.scripts.compare_prompts   # exact module TBD in implementation
```

## Risks / mitigations

- **Workspace path unset in IDE:** Implementation and docs use **relative paths from repo root** (`capstoneProject/`) so clones stay portable.
- **Course submission without API key:** Tests use mocks; comparison script documents `--dry-run` or skips live calls when key missing and prints instructions.

## Success check (Phase 3)

- At least **3** distinct system prompts exercised on the same **≥8** evaluation lines.
- One **CSV** artifact with side-by-side model outputs per (query, strategy).
- [`src/phase3_prompt_lab.md`](src/phase3_prompt_lab.md) names the **default** strategy and lists at least **two** observed failure modes (e.g. over-confident order claims without tools — expected until Phase 5).
