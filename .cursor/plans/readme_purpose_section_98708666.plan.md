---
name: README purpose section
overview: Update [BasicPyAgent/README.md](BasicPyAgent/README.md) with an explicit demo/limitation purpose up front and a new section explaining why the Phase 2 baseline is not suitable for real end users, without duplicating the whole technical limitations list.
todos:
  - id: readme-purpose
    content: Add Purpose subsection + tighten Quick reference **What** row in BasicPyAgent/README.md
    status: completed
  - id: readme-insufficient
    content: Add 'Why this version is insufficient for real users' H2 with user/product bullets; place after Features
    status: completed
  - id: readme-polish
    content: "Optional: Evidence helpers sentence; restore minimal 'For AI agents' if file ends abruptly"
    status: completed
isProject: false
---

# README updates: purpose and real-user gap

## Target file

[BasicPyAgent/README.md](BasicPyAgent/README.md)

## 1. Add **Purpose** (near the top)

Insert a short section immediately after the H1 title (before *Quick reference*), titled **Purpose** (or **What this is for**), with plain-language bullets:

- Capstone **Phase 2** artefact: **demo / teaching only**, not production support software.
- Primary goal: make **baseline limitations visible** (pattern-only routing, no live data, no semantic understanding) with reproducible runs and logs—aligned with the course requirement to show why later phases (LLM, RAG, tools, memory) matter.
- Optional one-line: do not expose as a customer-facing channel without the later safety and integration work.

**Quick reference table:** Tighten the **What** row to echo this (e.g. add “demo-only; illustrates Phase 2 limitations”) so skimmers see it in the table too.

## 2. Add **Why this version is insufficient for real users**

Add a dedicated H2 section (recommended placement: **after** *Features* and **before** *CLI reference*, so “what it does” flows into “why it is not enough”, then “how to run”). Content should be **product/user-oriented**, complementing—not replacing—the existing **Limitations and assumptions (Phase 2 by design)** section (which stays as the technical checklist).

Suggested bullets (concise, 5–7 lines total):

- **No grounded answers** for account-specific questions (orders, refunds in flight); users need verified facts, not generic copy.
- **Language and intent fragility**; real users vary phrasing; misroutes erode trust and can delay resolution.
- **No end-to-end resolution**; templates cannot open cases, update systems, or confirm policy exceptions—only point or escalate in the abstract.
- **No personalization or context** across turns; real support depends on thread state and prior actions.
- **Static policy surface**; excerpts are not retrieval over authoritative, versioned policy with citations.
- **Operational gap**; no SLAs, handoff integration, or human-in-the-loop workflow beyond fixed escalation text.

Close with one sentence: this package is the intentional **floor** for the capstone evolution path (Phases 3–6+).

## 3. Optional small edits

- In *Evidence helpers*, add half a sentence tying `demo_prompts.txt` + logs to **submission / demo evidence** for limitation storytelling.
- If the file is missing the trailing **For AI agents** block from an earlier version, **do not** restore the full block unless you want redundancy; the new Purpose + insufficiency sections cover the human narrative. Optionally re-append a **short** “For AI agents” stub (3–4 bullets) after *Project layout* if you want parity with [wm_api/README.md](wm_api/README.md)—only if space allows without bloat.

## 4. Out of scope

- No code changes to `BasicPyAgent` runtime behaviour.
- Do not edit the attached plan file or other READMEs unless you explicitly expand scope later.
