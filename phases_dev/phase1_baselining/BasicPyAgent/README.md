# BasicPyAgent — Phase 2 baseline (`BasicPyAgent`)

## Purpose

- **Demo and teaching only** — This folder is a capstone **Phase 2** artefact, not production customer-support software. 
- **Show baseline limitations** — The goal is to make weaknesses obvious and measurable: pattern-only routing, no live account data, no semantic understanding. Use reproducible CLI runs, `demo_prompts.txt`, and JSONL logs as evidence for coursework and demos.
- **Set up later phases** — The same capstone path adds an LLM (Phase 3), retrieval (Phase 4), tools such as `[wm_api](../wm_api/README.md)` (Phase 5), and memory/planning (Phase 6). This package is the deliberate **floor** so those improvements have a clear before/after story.

## Quick reference (for humans and AI agents)


| Item               | Value                                                                                                                                                                                                                                |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **What**           | **Demo-only** Phase 2 agent: **framework-free** Python CLI for **Scenario 3 — Customer Support**; rules + fixed templates (**no LLM**, no tool calls). Illustrates **baseline limitations** for coursework, not end-user resolution. |
| **Entry**          | `python -m BasicPyAgent` from repo root with `PYTHONPATH=.` (see *How to run*)                                                                                                                                                       |
| **Modes**          | Interactive REPL, or single-shot `--prompt "…"`                                                                                                                                                                                      |
| **Policy text**    | Reads first lines from `../Policy Documents/*.txt` at import (deterministic excerpts, **not** RAG)                                                                                                                                   |
| **Logs**           | Append-only JSONL under `BasicPyAgent/logs/interactions.jsonl` (override with `--log-path`; disable with `--no-log`)                                                                                                                 |
| **Auth / network** | None; stdlib + repo root `requirements.txt` only                                                                                                                                                                                     |
| **Python deps**    | Agent CLI: stdlib + root `requirements.txt`. **PDF report:** install root deps (includes `fpdf2` for [`scripts/generate_phase2_report.py`](scripts/generate_phase2_report.py)).                                                                                                                      |


**AI agent tip:** For live order/shipment/return data, use the sibling mock service `[wm_api/README.md](../wm_api/README.md)` (Phase 5 integration is out of scope for Phase 2). This baseline intentionally returns generic or limitation messages for order-status style questions.

---

## Features

### Behaviour

- **Input:** Raw user string per turn (REPL or `--prompt`).
- **Pipeline:** Normalize whitespace → **safety pre-check** (policy-attack / jailbreak-style phrases) → **regex/keyword routing** → **template** response.
- **Intents (examples):** escalation (human, chargeback, lawyer, …), order status / tracking (→ limitation template), returns, pickup/delivery, cancel/edit *information*, greeting, unknown fallback.
- **Safety (Scenario 3):** Fixed refusal for instructions that ask to ignore policies or bypass rules; escalation template for high-touch phrases; **no fabricated policy** when no rule matches (`UNKNOWN` template).

### Logging (PII-aware)

- Each JSONL line includes: UTC timestamp, `intent_id`, `template_key`, `refusal`, `escalation`, `user_text_len`, `user_text_sha256_12` (hash of lightly redacted text).
- **Emails and common phone shapes** are replaced before hashing so logs do not carry raw PII in the fingerprint path.
- **Full user messages are not written** to the log file.

### Evidence helpers

- `**demo_prompts.txt`** — Grouped, commented prompts (limitations, routing order, happy paths, safety, edge). Run any non-comment line with `--prompt` and compare the reply to the inline `# expects:` notes and [`rules.py`](rules.py). Pair with JSONL logs and terminal captures for **submission or demo evidence**.
- **Unit tests** — Intent routing, safety precheck, templates non-empty, logging fingerprint behaviour.

---

## Why this version is insufficient for real users

This section is about **product and user impact**, not the technical checklist in *Limitations and assumptions* below.

- **No grounded answers** — Real customers need verified facts for *their* order, refund, or shipment. This agent cannot look up systems; it can only repeat generic or “limitation” copy, which does not resolve uncertainty or disputes.
- **Fragile language understanding** — People rephrase, use slang, mix topics, or mistype. Keyword rules misroute or fall through to `UNKNOWN`, which wastes time and erodes trust compared to a competent human or a model-backed agent.
- **No end-to-end resolution** — Templates cannot open a case in your CRM, update an order, confirm an exception, or prove a policy line applies. Escalation text is not an integrated handoff with queue context or SLAs.
- **No personalization or thread memory** — Each turn is stateless. Real support depends on what was already tried, prior messages, and account-specific context.
- **Static policy surface** — Fixed excerpts are not versioned, cited retrieval over the full policy corpus; the agent cannot defend “why this applies to you” beyond canned wording.
- **Operational gap** — There is no measured quality bar, no routing to the right tier, and no production logging/tracing beyond the minimal JSONL fingerprint designed for coursework.

This package is intentionally the **floor** of the capstone evolution path so Phases 3–6+ can show clear improvements with evidence.

---

## CLI reference

Run from **repository root** (parent of `BasicPyAgent/`):


| Flag              | Purpose                                                                       |
| ----------------- | ----------------------------------------------------------------------------- |
| *(none)*          | Start interactive REPL; empty line or EOF exits                               |
| `--prompt "text"` | One turn, print reply, exit                                                   |
| `--log-path PATH` | JSONL file for interactions (default: `BasicPyAgent/logs/interactions.jsonl`) |
| `--no-log`        | Disable logging for that session                                              |


```bash
PYTHONPATH=. python3 -m BasicPyAgent --help
```

---

## How to run

### Prerequisites

- **Python 3.10+** (match `wm_api` / capstone root). Prefer `**python3.11`**.
- `**Policy Documents/**` at repo root (sibling of `BasicPyAgent/`). If files are missing, return/pickup templates fall back to short built-in strings.

### Virtual environment

Use the **same** `.venv` and `requirements.txt` as the rest of the capstone (see `[wm_api/README.md](../wm_api/README.md)` *Virtual environment and dependencies*).

```bash
cd /path/to/capstoneProject          # repository root
source .venv/bin/activate            # Windows: .venv\Scripts\activate
PYTHONPATH=. python3 -m BasicPyAgent              # REPL
PYTHONPATH=. python3 -m BasicPyAgent --prompt "What is the return policy?"
```

### Run tests

```bash
cd /path/to/capstoneProject
PYTHONPATH=. python3 -m unittest discover -s BasicPyAgent/tests -p 'test_*.py' -v
```

### Phase 2 PDF report

Generates a submission-style PDF: two baseline limitations with full sample Q&A, log-style metadata per turn, why the build is insufficient for real users, and reproduction commands.

**Dependency:** `fpdf2` (declared in the repo root [`requirements.txt`](../requirements.txt)). Install into your venv, then:

```bash
cd /path/to/capstoneProject
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. python3 BasicPyAgent/scripts/generate_phase2_report.py
```

Default output: `BasicPyAgent/reports/BasicPyAgent_Phase2_Report.pdf`. Override with `--out /path/to/file.pdf`. Optional: `--font-size 11`. Add `--extra-appendix` to append full Q+A blocks for the extra demo scenarios (pickup, cancel info, semantic UNKNOWN, router ordering, second safety refusal).

**Phase 3 vs Phase 2 (Markdown evidence):** `PYTHONPATH=.:src python BasicPyAgent/scripts/generate_phase2_vs_phase3_report.py` writes `BasicPyAgent/reports/Phase2_vs_Phase3_Report.md` (paired prompts from `src/walle/data/eval_prompts.txt`; Phase 3 rows need a real `OPENAI_API_KEY`).

**PDF export:** `PYTHONPATH=. python BasicPyAgent/scripts/phase2_vs_phase3_md_to_pdf.py` writes `BasicPyAgent/reports/Phase2_vs_Phase3_Report.pdf` from that Markdown (requires `fpdf2`).

**Fonts:** `fpdf2` wheels may not ship DejaVu. The script looks for `DejaVuSans.ttf` under `BasicPyAgent/fonts/`, common Linux paths, then macOS `Arial Unicode.ttf`. Override with `BASICPYAGENT_FONT_REGULAR` (and optional `BASICPYAGENT_FONT_BOLD`). If none are found, it falls back to built-in Helvetica and normalizes text to Latin-1.

---

## Limitations and assumptions (Phase 2 by design)

1. **No LLM** — No semantic paraphrase, no multi-step reasoning beyond fixed copy (Phase 3 adds LLM).
2. **No retrieval / RAG** — Only fixed snippets loaded from policy files at startup (Phase 4 adds embeddings + search).
3. **No tools / APIs** — Cannot call `[wm_api](../wm_api/README.md)` for real `order_id` status; order questions get a **limitation** response (Phase 5 adds tool calling).
4. **Brittle routing** — Typos and synonyms often map to `UNKNOWN` or the wrong bucket; see `demo_prompts.txt`.
5. **No conversation memory** — Each turn is stateless (Phase 6 adds memory/planning).
6. **Logs** — `logs/*.jsonl` is gitignored; rotate or delete files locally for demos.

---

## Project layout (for navigation)

Repository root:

```
capstoneProject/
  requirements.txt
  .venv/
  Policy Documents/           # policy .txt files (shared with capstone)
  wm_api/                     # mock CX APIs (future tool target)
    README.md
  BasicPyAgent/
    README.md                 ← this file
    scripts/
      generate_phase2_report.py   # PDF report generator (needs fpdf2)
    reports/                  # default output for Phase 2 PDF (see README)
    __main__.py               # python -m BasicPyAgent
    cli.py                    # argparse + REPL
    agent.py                  # Agent.run_turn orchestration
    rules.py                  # intent patterns
    templates.py              # TEMPLATES + optional policy excerpts
    safety.py                 # precheck_user_input
    logging_config.py         # JSONL + fingerprint
    demo_prompts.txt          # limitation demo lines
    logs/                     # interactions.jsonl (local; gitignored)
    tests/
      test_rules.py
```

---

## For AI agents (short)

- **Scope:** Phase 2 only — no HTTP tool calls; do not expect `wm_api` integration here (see Phase 5 in the capstone brief).
- **Authoritative code:** `[agent.py](agent.py)`, `[rules.py](rules.py)`, `[templates.py](templates.py)`, `[safety.py](safety.py)` override this README if they diverge.
- **Evidence:** Run lines from `[demo_prompts.txt](demo_prompts.txt)` with `--prompt`; collect redacted JSONL lines from `logs/` for limitation write-ups.
- **Live data:** Use `[wm_api](../wm_api/README.md)` OpenAPI when building tool-using agents; this README’s quick reference already points there for mock CX APIs.

