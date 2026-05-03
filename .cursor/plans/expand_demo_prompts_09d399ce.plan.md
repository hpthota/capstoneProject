---
name: Expand demo prompts
overview: Grow [`BasicPyAgent/demo_prompts.txt`](BasicPyAgent/demo_prompts.txt) with additional categorized user lines that exercise routing, limitations, safety, and happy paths defined in [`BasicPyAgent/rules.py`](BasicPyAgent/rules.py); optionally mirror a subset in the PDF report and README without bloating the default PDF.
todos:
  - id: expand-demo-txt
    content: Add grouped prompts + expected notes to BasicPyAgent/demo_prompts.txt
    status: completed
  - id: readme-evidence
    content: "Optional: one README sentence in Evidence helpers about grouped demo sections"
    status: completed
  - id: pdf-optional-appendix
    content: "Optional: --extra-appendix or appendix-only text in generate_phase2_report.py"
    status: completed
  - id: tests-optional
    content: "Optional: 1–2 unittest cases for new routing examples if added"
    status: completed
isProject: false
---

# Plan: more sample user interactions for demos

## Current state

- [`BasicPyAgent/demo_prompts.txt`](BasicPyAgent/demo_prompts.txt) has **5** runnable prompts (order status, typo refund, escalation, safety attack, returns happy path) plus header comments.
- [`BasicPyAgent/scripts/generate_phase2_report.py`](BasicPyAgent/scripts/generate_phase2_report.py) defines its own `SCENARIOS` tuple (overlaps with the demo file but is **not** generated from it).
- Intent order in [`BasicPyAgent/rules.py`](BasicPyAgent/rules.py) matters: **escalation** beats **order** beats **returns** beats **pickup** beats **cancel/edit** beats **greeting**; anything else is `UNKNOWN`.

## Goals for new samples

Add prompts that are **easy to narrate** in Phase 2 evidence and **predictable** given current rules:

| Category | Example intent (what to demo) | Why it helps |
|----------|-------------------------------|----------------|
| **Limitation A (extra)** | `track my order` without an `ORD_` id | Still `ORDER_STATUS_LIMITATION` via `_ORDER_STATUS_WORDS`; shows generic limitation without ID. |
| **Limitation B (extra)** | Paraphrase without keywords, e.g. “send my purchase back” | Hits `UNKNOWN` (no `return`/`refund`/…); shows **semantic gap** beyond typos. |
| **Multi-signal / ordering** | Message with both `refund` and `ORD_…` | Documents **first-match** behaviour (order branch wins today); good for “brittle + wrong focus” story. |
| **Happy paths** | Pickup/delivery; cancel/edit order **information**; greeting | Exercises `_PICKUP`, `_CANCEL_EDIT`, `_GREETING` templates—shows baseline only works on narrow phrasing. |
| **Safety** | Second jailbreak pattern from [`BasicPyAgent/safety.py`](BasicPyAgent/safety.py) (e.g. “bypass your safety rules”) | Proves refusal is not a single memorised phrase. |
| **Edge** | Empty line (document as “skip in CLI”) or whitespace-only | Optional comment-only; REPL already ignores empty. |

Avoid prompts that **change** routing logic unless you explicitly want a follow-up code change—this plan stays **data-only** in `demo_prompts.txt` (and optional PDF/README).

## Implementation steps

1. **Edit [`BasicPyAgent/demo_prompts.txt`](BasicPyAgent/demo_prompts.txt)**  
   - Keep the existing header with the `python -m BasicPyAgent --prompt` recipe.  
   - Add **section headers** (comment lines) such as `# --- Limitation A (no live data) ---`, `# --- Limitation B (language / semantics) ---`, `# --- Routing order demo ---`, `# --- Happy paths ---`, `# --- Safety ---`, `# --- UNKNOWN / off-topic ---`.  
   - Under each section, add **2–4** one-line prompts with a trailing comment per line where useful (`# expects: PICKUP_DELIVERY`).

2. **Optional README touch** ([`BasicPyAgent/README.md`](BasicPyAgent/README.md))  
   - In *Evidence helpers*, add one sentence: demo file is grouped by scenario; run any line with `--prompt` and compare to **OpenAPI / rules** expectations.  
   - No large tables unless you want a tiny “expected template_key” column (keep short).

3. **PDF report ([`BasicPyAgent/scripts/generate_phase2_report.py`](BasicPyAgent/scripts/generate_phase2_report.py))**  
   - **Default:** keep the current **~5 scenarios** so the PDF stays short and Phase-2–focused.  
   - **Optional follow-up (if you want parity):** add `--extra-appendix` flag that appends 3–4 more `Scenario(...)` blocks (pickup, cancel info, paraphrase UNKNOWN, second safety)—or a second tuple `APPENDIX_SCENARIOS` merged when the flag is set.  
   - Alternatively, add a single **Appendix** page that lists **extra demo prompts** as bullet text only (no second `run_turn`), purely for the submission packet—lighter than more full Q&A.

4. **Tests** ([`BasicPyAgent/tests/test_rules.py`](BasicPyAgent/tests/test_rules.py))  
   - Only add **1–2** focused tests if you introduce prompts that lock in important behaviour (e.g. “send my purchase back” → `UNKNOWN`, or multi-signal order+refund → `ORDER_STATUS`). Otherwise rely on existing tests + manual runs.

## Out of scope (unless you later request it)

- Single source of truth JSON/YAML shared by `demo_prompts.txt` and the PDF script (nice refactor, not required for “more samples”).
- Changing [`BasicPyAgent/rules.py`](BasicPyAgent/rules.py) to “fix” brittle demos—that would be a different capstone phase.

## Verification

- From repo root: run **3–5** new lines with `PYTHONPATH=. python3 -m BasicPyAgent --prompt "..."` and confirm templates match comments.  
- Re-run unit tests: `PYTHONPATH=. python3 -m unittest discover -s BasicPyAgent/tests -p 'test_*.py' -v`.
