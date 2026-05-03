---
name: snapshot store source toggle
overview: Add a store-source switch so default runs target selectStores.csv in file order while an explicit all-stores flag restores full-list behavior with current sorting. Keep request, rate-limit, and logging logic unchanged.
todos:
  - id: add-cli-flag
    content: Add --all-stores boolean argument and source-selection constants in run_snapshot_generate.py
    status: completed
  - id: wire-store-selection
    content: Implement default selectStores.csv flow preserving file order and all-stores override preserving current full-list sorting
    status: completed
  - id: update-docs
    content: Update README command examples and option descriptions for new default and override behavior
    status: completed
  - id: verify-behavior
    content: Run read-only validation steps for argument paths and expected store-source selection logs
    status: completed
isProject: false
---

# Snapshot Store Source Toggle Plan

## Goal

Change `run_snapshot_generate.py` so:

- Running with no arguments processes only stores listed in `selectStores.csv`.
- Running with `--all-stores true` processes all stores using the existing full-list flow.

## Files To Update

- [/Users/h0t01cp/Documents/OAR/oar-caspr-utils/pyutils/snapshot_generation_util/run_snapshot_generate.py](/Users/h0t01cp/Documents/OAR/oar-caspr-utils/pyutils/snapshot_generation_util/run_snapshot_generate.py)
- [/Users/h0t01cp/Documents/OAR/oar-caspr-utils/pyutils/snapshot_generation_util/README.md](/Users/h0t01cp/Documents/OAR/oar-caspr-utils/pyutils/snapshot_generation_util/README.md)

## Implementation Approach

- Add a new constant for `selectStores.csv` next to existing CSV constants.
- Add a new CLI argument `--all-stores` (boolean-like parser for `true/false`, default `false`).
- Introduce store-source resolution in `main()`:
  - If `--all-stores true`: load/sort using existing `load_stores()` against full list CSV (`StoreTimezone_List.csv` behavior as today).
  - Else (default): read store IDs directly from `selectStores.csv` and execute in the exact row order from that file (no timezone context or timezone-based sorting for this mode).
- Preserve existing `--limit` semantics after the final store list is constructed.
- Keep all networking, headers, rate limit, and success logging unchanged.

## Validation Plan

- Verify argument parsing paths:
  - `python run_snapshot_generate.py` uses `selectStores.csv`.
  - `python run_snapshot_generate.py --all-stores true` uses full list.
- Confirm select-store mode preserves `selectStores.csv` row order exactly.
- Dry-check counts/log messages to confirm selected-vs-all source choice is visible in startup logs.
- Ensure existing options (`--start-date`, `--success-log`, `--limit`) continue to function with both modes.

## Docs Updates

- Update examples and option descriptions in README:
  - Default select-store run.
  - Full-store run with `--all-stores true`.
  - Clarify interaction between source selection and `--limit`.

