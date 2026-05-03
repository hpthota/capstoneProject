---
name: README polish rewrite
overview: Restructure [pyutils/snapshot_generation_util/README.md](pyutils/snapshot_generation_util/README.md) so operators get a fast path (what / run / expect), then reference sections stay accurate to `run_snapshot_generate.py` without repeating the same ideas in multiple places.
todos:
  - id: outline-sections
    content: "Apply new H2 order: Overview, Quick start, Input CSV, Store order, HTTP API, Rate limit, Outputs, CLI, Examples, Exit codes, Files, Troubleshooting, Customizing"
    status: completed
  - id: trim-redundancy
    content: Collapse intro + What the script does; dedupe store-order narrative; merge Success log + Stdout into Outputs
    status: completed
  - id: polish-prose
    content: Shorten opening; reduce bold/---; move throughput to Examples; blockquote internal context if needed
    status: completed
isProject: false
---

# Polished README rewrite for snapshot_generation_util

## Current strengths (keep)

- Accurate technical detail aligned with the script (GET, rate limit, CSV columns, CLI, success log, exit codes).
- Tables for CSV schema, query params, headers, options, troubleshooting, and “where to edit code” are easy to scan.
- Examples block is already copy-paste friendly.

## Pain points in the present doc

1. **Dense opening** — Line 3 packs scenario, OAR context, and four parallel concerns (scope, load, order, API) into one paragraph plus bullets. New readers must parse jargon (“ShpCapBackfill”, “staggered”) before knowing how to run anything.
2. **Redundancy** — Intro bullets overlap with [What the script does](#what-the-script-does) and [Store processing order](#store-processing-order) repeats the EST→… story after the priority table.
3. **Section order** — Prerequisites and long API spec appear before a minimal “run this first” path; many users only need dry-run + full run.
4. **Visual rhythm** — Frequent `---` breaks every short section; consider fewer dividers and stronger H2/H3 hierarchy so the doc reads as one narrative with clear chapters.
5. **Title** — “ShpCapBackfill” is internal naming; the H1 can lead with **purpose** (snapshot backfill per store) and mention the script name once.

## Recommended information architecture

Reorder into a **progressive disclosure** ladder (short → deep):


| Section (suggested H2)          | Purpose                                                                                                                                                                                                                            |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Overview**                    | One sentence: what the script does (one GET per store from CSV, rate-limited). Optional one line on *why* (reduce load / rollout order) without repeating the whole design.                                                        |
| **Quick start**                 | Prerequisites in 3 bullets max + the same venv `pip install` block + **three commands**: `--help`, `--dry-run --limit 10`, default full run. Link “see Examples” for more.                                                         |
| **Input: CSV**                  | Keep the column table + skip rules + header validation (single place).                                                                                                                                                             |
| **How stores are ordered**      | Keep **one** priority table; **one** short paragraph on unknown timezones + numeric `StoreId` tie-break; drop the duplicate “This matches the intended rollout order…” if the table caption or intro already states EST/AST first. |
| **HTTP request (snapshot API)** | Subsections: Method/URL, Query params table, Headers table, Timeout, “POST returns 405” callout. Move “edit `snapshot_headers()`” to **Customizing the script** at the end.                                                        |
| **Rate limiting**               | Keep sliding-window explanation; optional one-line “plain English”: ~50 stores/minute minimum wall time for large lists (link to throughput in Examples).                                                                          |
| **Outputs**                     | Merge **Success log** + **Stdout logging** into one H2 with H3 **Success log** / **Console (stdout)** so “what files appear” and “what I see in the terminal” live together.                                                       |
| **Command-line options**        | Single table (current content is fine).                                                                                                                                                                                            |
| **Examples**                    | Keep; optionally move the **Throughput** sentence here only (remove duplicate math if it appears elsewhere).                                                                                                                       |
| **Exit codes**                  | Keep compact table.                                                                                                                                                                                                                |
| **Files in this folder**        | Keep.                                                                                                                                                                                                                              |
| **Troubleshooting**             | Keep table.                                                                                                                                                                                                                        |
| **Customizing the script**      | Rename from “Changing behavior in code”; same table, plus pointer to `snapshot_headers()`, `build_url`, `SlidingWindowLimiter`, success check.                                                                                     |


Optional: a **2–3 line “When to use”** callout (e.g. blockquote) after Overview for internal context (OAR / manual snapshot generation) so the long sentence on line 3 does not sit in the main paragraph.

## Writing and formatting polish

- **First screen**: goal + script name + `cd` hint (run from `pyutils/snapshot_generation_util` or pass `--csv`) so path confusion is reduced.
- **Tone**: imperative for operators (“Run…”, “Use…”), declarative for reference tables.
- **Bold**: reserve for terms on first use (`StoreId`, `--dry-run`) and warnings (405, `verify=False`), not every noun in the intro.
- **Implementation trivia**: keep `urllib.parse.urlencode`, `HTTP_TIMEOUT`, and `SlidingWindowLimiter` where they help maintainers; in Overview, avoid naming stdlib details.
- **Consistency**: one convention for “default start date” (either always `2026-04-07` or “see `DEFAULT_START_DATE` in script”) to avoid drift if the constant changes later.

## What not to change without cause

- Do not drop accuracy: method GET, query-only, 50/60s window, 2xx success log, dry-run behavior, exit codes.
- Do not add large new sections (architecture diagrams) unless stakeholders ask; a simple bullet flow is enough for this utility.

## Deliverable

A single edited [README.md](pyutils/snapshot_generation_util/README.md) implementing the structure above; optionally mirror the same file to `~/Documents/snapshot_generation_util/README.md` if you maintain a duplicate copy outside the repo.