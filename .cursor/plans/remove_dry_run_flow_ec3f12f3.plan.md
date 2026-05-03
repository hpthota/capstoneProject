---
name: Remove Dry Run Flow
overview: Eliminate dry-run support from the snapshot generator while preserving existing non-dry-run behavior and success-log handling.
todos:
  - id: remove-dry-run-arg
    content: Delete --dry-run argparse option and references to args.dry_run in script.
    status: completed
  - id: preserve-main-flow
    content: Ensure main execution path remains equivalent to previous non-dry-run behavior.
    status: completed
  - id: align-docs
    content: Remove dry-run example/help text from README if present to avoid stale docs.
    status: completed
  - id: verify-behavior
    content: Validate CLI/help and limited run behavior, then check lints for touched file(s).
    status: completed
isProject: false
---

# Remove Dry-Run Support from Snapshot Script

## Goal

Remove all `--dry-run` argument and code paths from the snapshot generator so the script always executes API calls and uses existing success-log behavior.

## Scope

- Primary file: `[/Users/h0t01cp/Documents/OAR/oar-caspr-utils/pyutils/snapshot_generation_util/run_snapshot_generate.py](/Users/h0t01cp/Documents/OAR/oar-caspr-utils/pyutils/snapshot_generation_util/run_snapshot_generate.py)`
- Optional doc alignment: `[/Users/h0t01cp/Documents/OAR/oar-caspr-utils/pyutils/snapshot_generation_util/README.md](/Users/h0t01cp/Documents/OAR/oar-caspr-utils/pyutils/snapshot_generation_util/README.md)`

## Planned Changes

- Remove CLI argument definition for `--dry-run` from `parse_args()`.
- Remove dry-run conditional branches in `main()`:
  - Success-log initialization guards that currently depend on `not args.dry_run`.
  - Per-store loop branch that logs `[dry-run] ...` and `continue`s.
  - Runtime check message text that references dry-run expectation.
- Keep success-log behavior based only on `--success-log` presence/default generation.
- Keep all request flow, rate limiter, headers, URL building, and error handling unchanged.

## Validation Plan

- Run script help to confirm `--dry-run` no longer appears.
- Run a small execution (`--limit N`) to verify normal flow still writes success log and performs API calls.
- Confirm no lint/type issues in the modified Python file.

