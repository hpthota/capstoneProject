---
name: ShpCapBackfill script QA
overview: Quality review of [run_snapshot_backfill.py](pyutils/ShpCapBackfill/run_snapshot_backfill.py) against [Instructions.txt](pyutils/ShpCapBackfill/Instructions.txt), with concrete documentation additions to improve clarity for entry- and mid-level engineers—without changing behavior unless you later choose to address noted risks.
todos:
  - id: expand-module-docstring
    content: "Expand top-of-file docstring: Instructions ref, 50/min, deps, example CLI (--dry-run, --limit)"
    status: completed
  - id: document-constants-tz
    content: Comment NUM_OF_DAY; fix TZ_PRIORITY comment (include AST + Instructions alignment)
    status: completed
  - id: docstrings-helpers
    content: Add docstrings to store_sort_key, load_stores; optional one-liners on build_url/snapshot_headers
    status: completed
  - id: tls-and-main-comments
    content: Comment verify=False + urllib3; add short phase comments in main()
    status: completed
  - id: optional-assert-hardening
    content: (Optional) Replace assert success_fp with explicit check if -O safety matters
    status: completed
isProject: false
---

# QA review: `run_snapshot_backfill.py` vs Instructions

## Compliance with [Instructions.txt](pyutils/ShpCapBackfill/Instructions.txt)


| Requirement                                     | Implementation                                                                       | Notes                                                                                                                                                                            |
| ----------------------------------------------- | ------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| One snapshot call per `StoreId` from the CSV    | `load_stores` + loop over `(store_id, tz)`                                           | Uses `StoreId` and `TIMEZONE` from [StoreTimezone_List.csv](pyutils/ShpCapBackfill/StoreTimezone_List.csv) (header matches sample).                                              |
| Same API host/path and query shape              | `BASE_URL` + `build_url` with `storeIds`, `startDate`, `numOfDay`                    | Matches the curl URL structure.                                                                                                                                                  |
| Same headers and empty body                     | `snapshot_headers()` + `data=""`                                                     | Aligns with curl headers; POST body is empty.                                                                                                                                    |
| Stagger: **50 stores per minute**               | `SlidingWindowLimiter(max_calls=50, window_sec=60.0)` + `acquire()` before each POST | Rolling window is **stricter** than a naive “50 then wait 60s” bucket; it correctly caps *any* 60s window at 50 calls.                                                           |
| **EST and AST first**, then CST, MST, PST, etc. | `TZ_PRIORITY` then sort key `(priority, tz_name, store_sort_key)`                    | EST/AST/CST/MST/PST order matches instructions; AKST/HST are ordered after PST (reasonable “etc.”). Unknown timezones get priority `99` and a **warning**—good for data quality. |


**Minor doc gap vs Instructions:** Instructions show `curl` (often GET); the script uses `requests.post` with the same URL and headers. That is equivalent for many gateways, but a one-line comment in `main()` or `build_url` (“equivalent to the provided curl; POST with empty body”) would help juniors who compare line-by-line to the doc.

---

## Readability and maintainability (entry / mid-level)

**Strengths**

- Clear separation: CSV load, URL build, headers, CLI, main loop.
- `SlidingWindowLimiter` has a focused class docstring and obvious parameters.
- `argparse` help text is usable; defaults mirror Instructions (`startDate`, CSV path).
- Logging is structured (`store=`, `tz=`, `status=`).

**Gaps that documentation (not refactors) should address**

1. **Module-level story** — The one-line `__doc`__ is accurate but thin. New readers need: purpose (backfill snapshot per store), pointer to Instructions, dependency note (`requests`, `urllib3`), and a 2–3 bullet “how to run” (`--dry-run`, `--limit`, success log).
2. **Constants** — `NUM_OF_DAY` encodes business meaning (`BAKERY_PICKUP:0,...`) that is opaque without a short comment or reference to the API/curl example.
3. `**TZ_PRIORITY`** — The comment “EST first, then CST…” is **incomplete** (AST is between EST and CST). Align the comment with [Instructions.txt](pyutils/ShpCapBackfill/Instructions.txt) verbatim or cite the file.
4. `**store_sort_key`** — Behavior (numeric `StoreId` sorts numerically, non-numeric sorts as string) is non-obvious; a one-line docstring prevents “why tuple `(0,int)` vs `(1,s)`?” confusion.
5. `**load_stores`** — Worth a docstring: required columns, skip empty `StoreId`, uppercase timezone for priority lookup, sort order (priority → tz → store), warning for unknown zones.
6. `**verify=False` + `urllib3.disable_warnings**` — This matches “get the job done” against internal TLS but is a **security/ops footgun**. Juniors should see an explicit comment: why it is set, that it is intentional for this environment, and that production-hardening might use proper certs or a corporate CA bundle.
7. `**assert success_fp is not None`** — Logically safe given `dry_run` / success log setup, but `assert` can be stripped with `python -O`. A short comment (“invariant: success log opened when not dry-run”) or a narrow `if success_fp is None: raise RuntimeError(...)` would be clearer for maintainers who worry about `-O`; scope this as optional hardening, not required for “documentation only.”
8. `**main()` flow** — 3–4 short section comments (load + truncate, open success log, rate limit + request loop, cleanup) improve scanability without bloating the file.

**Out of scope for “documentation suggestions” unless you want behavior changes**

- Correlation ID is static (`testprodsnapshot1` per Instructions)—fine for the stated run, but multiple parallel runs would be indistinguishable in logs.
- No retry/backoff on transient failures (only log and `continue`)—acceptable for a backfill utility if documented as intentional.

---

## Recommended inline documentation (concrete placements)

1. **Replace/expand** the file docstring (lines 1–2) to include: reference to Instructions, rate limit summary, and example commands.
2. **After `BASE_URL` / `NUM_OF_DAY` / `DEFAULT_START_DATE`**: one line each tying to the curl example where non-obvious.
3. **Fix/extend** the `TZ_PRIORITY` block comment to include AST and point to Instructions ordering.
4. **Add docstrings**: `store_sort_key`, `load_stores`, optionally `build_url` / `snapshot_headers` (one line each).
5. `**SlidingWindowLimiter`**: optional second sentence—“Implements the 50 calls/minute requirement from Instructions.”
6. **Before `verify=False`**: comment on TLS verification choice.
7. **Inside `main()`**: brief phase comments before the `try` and before the `for` loop.

No new markdown files are required unless you want README cross-links updated later ([README.md](pyutils/ShpCapBackfill/README.md) already exists and can stay the long-form home).

---

## Summary

The script **implements** [Instructions.txt](pyutils/ShpCapBackfill/Instructions.txt) correctly for URL shape, headers, rate limiting, and timezone ordering. For **entry/mid maintainability**, the highest-value changes are a richer module docstring, accurate `TZ_PRIORITY` commentary, docstrings on `load_stores` / `store_sort_key`, explanation of `NUM_OF_DAY`, and an explicit note on `verify=False`—plus optional `main()` section comments.