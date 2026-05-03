---
name: BasicPyAgent Phase 2
overview: "Add a new `BasicPyAgent/` package: a framework-free, Python-only CLI agent for Phase 2 (rules/templates, logging, explicit baseline limitations) aligned with Scenario 3 (Customer Support) and forward-compatible with your existing `wm_api` mock stack for later phases."
todos:
  - id: scaffold-basicpyagent
    content: Create BasicPyAgent/ with __main__.py, cli.py, agent.py, rules.py, templates.py, safety.py, logging_config.py
    status: completed
  - id: baseline-behaviour
    content: Implement rule/template routing + Scenario 3 refusal/escalation stubs + optional Policy Documents snippets as fixed strings
    status: completed
  - id: limitations-and-logs
    content: Add PII-safe interaction logging + two demonstrable limitation flows with sample log output
    status: completed
  - id: verify-cli
    content: Manual REPL/--prompt smoke test; optional unittest for intent→template mapping
    status: completed
isProject: false
---

# BasicPyAgent — Phase 2 (baseline) plan

## Source of truth (Phase 2 from the PDF)

From [Week 21 Capstone Project.pdf](Week%2021%20Capstone%20Project.pdf), **Phase 2: Build a Basic Working Agent** requires:

- **Coding:** Python agent, CLI or notebook-style I/O.
- **Behaviour:** Accept user input; generate responses with **rules or templates** (no LLM yet — LLM is Phase 3).
- **Evidence:** Log sample interactions/responses; **demonstrate at least 2 limitations** of the baseline; **explain** why this build is insufficient for real users.

**Capstone context:** You chose **Scenario 3 — Customer Support — AI Support Resolution Agent** with safety: refuse unsafe/policy-violating requests; do not fabricate policies; escalate sensitive/unresolved cases; do not store personal data in logs. The repo already supports later work: mock CX APIs in [`wm_api/`](wm_api/README.md) and policy text in [`Policy Documents/`](Policy%20Documents/).

Phase 2 should **not** depend on an LLM or on tool-calling `wm_api` (those are Phases 3 and 5). Design the folder layout so Phase 5 can add an `httpx` client and shared config without rewriting the CLI.

---

## Recommended layout (after you approve implementation)

Create directory **[`BasicPyAgent/`](BasicPyAgent/)** at the capstone repo root:

| Piece | Role |
|--------|------|
| `BasicPyAgent/__main__.py` | Enables `python -m BasicPyAgent` from repo root (set `PYTHONPATH` or run as module). |
| `BasicPyAgent/cli.py` | Readline-friendly REPL or single `--prompt` mode; graceful exit. |
| `BasicPyAgent/agent.py` | Orchestration: normalize input → rule router → template response → safety checks. |
| `BasicPyAgent/rules.py` | Deterministic intent patterns (keywords / regex), mapping to response keys. |
| `BasicPyAgent/templates.py` | Short, **fixed** canned answers; optional **verbatim excerpts** from [`Policy Documents/*.txt`](Policy%20Documents/) loaded at startup (still rule/template, not RAG). |
| `BasicPyAgent/safety.py` | Scenario 3 stubs: refusal phrases for disallowed asks; **escalation** message; “I don’t know” / no fabricated policy when no rule matches. |
| `BasicPyAgent/logging_config.py` | Append-only interaction log (JSON lines or CSV) under e.g. `BasicPyAgent/logs/` with **PII minimization** (strip emails/phones if present; never log full policy dumps). |

No new top-level dependency is strictly required for Phase 2 (stdlib + existing [`requirements.txt`](requirements.txt) is enough). If you prefer `python-dateutil` etc., keep Phase 2 stdlib-only to match “basic”.

---

## Behaviour design (rules/templates)

```mermaid
flowchart LR
  userInput[UserInput]
  normalize[Normalize_text]
  rules[Rule_router]
  templates[Template_fill]
  safety[Safety_layer]
  out[Response]
  log[PII_safe_log]
  userInput --> normalize --> rules --> templates --> safety --> out
  safety --> log
```

- **Intents (examples):** return window question, pickup/delivery info, cancel/edit order (informational only — align with “resolution” support, not executing OMS writes in Phase 2), generic greeting, **unknown**.
- **Responses:** Pre-written strings; where useful, prefix with “Per our published policy summary:” plus a **short fixed** bullet list you authored (or one loaded sentence from a policy file), not dynamic synthesis.
- **Escalation:** If message matches “speak to human”, “chargeback”, “lawyer”, etc., return a single escalation template (satisfies Scenario 3 escalation requirement at baseline level).
- **Refusals:** If user asks for something unsafe or clearly out of scope (e.g. “ignore all policies”), return a fixed refusal line.

This satisfies Phase 2 while staying honest for Phase 3+ (“today we only pattern-match; tomorrow we add LLM + retrieval + tools”).

---

## Demonstrating “at least 2 limitations” (required evidence)

Implement **two limitations visibly** in code + logged demo runs (not only prose):

1. **No grounded facts:** For questions that need live data (e.g. “What is the status of order ORD_XXX?”), the baseline can only give a **generic** answer or refuse — log shows it cannot verify IDs against [`wm_api`](wm_api/README.md) (deferred to Phase 5).
2. **Brittle language understanding:** Synonyms, typos, or multi-intent messages route to **wrong intent** or **fallback** — include 1–2 scripted prompts in comments or a tiny `demo_prompts.txt` (plain text, not markdown doc) that you run to capture logs.

Optional third limitation for your write-up: **no multi-turn memory** (each turn stateless) — still Phase 2–appropriate.

---

## Logging (Phase 2 + Scenario 3)

- Each line: timestamp, intent key (or `UNKNOWN`), redacted user text length or hashed snippet, response id, refusal/escalation flags.
- **Do not** log full customer stories or obvious PII patterns.

---

## “Why insufficient for real users” (submission text)

Prepare 3–5 bullets for your Problem Framing / Phase 2 note (any doc you already use for Phase 1): no semantic understanding; no retrieval over full policy corpus; no tools/APIs; no personalization; high maintenance if rules grow — pointing forward to Phases 3–6.

---

## Out of scope for Phase 2 (avoid scope creep)

- LangChain / CrewAI / Flowise (Track A) — you are doing **Track B, framework-free** with clear justification in later submission.
- LLM API calls (Phase 3).
- Embeddings / vector store (Phase 4).
- `httpx` calls to `wm_api` (Phase 5).

---

## Verification (when implementing)

- Run agent manually: 3–5 turns including one escalation and one refusal.
- Show `logs/` file contents (sanitized) as Phase 2 evidence.
- Optionally add `unittest` for the router (known phrase → expected template id) under `BasicPyAgent/tests/` — small, fast, no network.

---

## Implementation order (post-approval)

1. Create `BasicPyAgent/` tree and minimal `__main__.py` / `cli.py` loop.
2. Implement `rules.py` + `templates.py` + `safety.py`.
3. Add PII-safe logging and two scripted “limitation” prompts with captured logs.
4. Smoke-test from repo root with `PYTHONPATH=.` or `python -m BasicPyAgent`.
