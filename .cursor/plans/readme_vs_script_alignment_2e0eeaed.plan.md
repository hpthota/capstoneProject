---
name: README vs script alignment
overview: "The README at `~/Documents/snapshot_generation_util/README.md` (and the identical copy in the repo) is out of date versus `run_snapshot_generate.py`: it documents POST and the wrong script filename. The script uses GET and matches most other README sections (CSV, ordering, rate limit, CLI, success log)."
todos:
  - id: fix-api-method
    content: "Rewrite README Snapshot API + intro bullets: GET, no body; drop POST/curl --data"
    status: completed
  - id: rename-script-refs
    content: Replace run_snapshot_backfill.py with run_snapshot_generate.py in all README sections
    status: completed
  - id: rate-limit-wording
    content: Change 'POST' to 'GET' or 'request' in rate-limit section
    status: completed
  - id: exit-codes-optional
    content: Optionally document SystemExit for bad CSV headers (exit 1)
    status: completed
  - id: sync-copies
    content: Apply same README edits to Documents copy and repo pyutils/.../README.md if both should match
    status: completed
isProject: false
---

# Align README with `run_snapshot_generate.py`

## Source of truth

Treat [pyutils/snapshot_generation_util/run_snapshot_generate.py](pyutils/snapshot_generation_util/run_snapshot_generate.py) as authoritative. Key implementation facts:

- **HTTP method:** `session.get(url, ...)` ([lines 236–241](pyutils/snapshot_generation_util/run_snapshot_generate.py)) — **not** POST. The module docstring explicitly states the snapshot resource on the read host is GET and that `curl --data ''` would send POST and yield 405.
- **Executable name:** On disk the script is `**run_snapshot_generate.py`**. The README (and the script’s own examples in `__doc`__) still say `**run_snapshot_backfill.py`** — that is a naming mismatch for operators following the docs.

## Discrepancies to fix in the README


| Area                                         | README today                                       | Script behavior                                    |
| -------------------------------------------- | -------------------------------------------------- | -------------------------------------------------- |
| API                                          | POST, empty body, `curl --data ''`                 | GET; query string only (`build_url` + `urlencode`) |
| Bullets / “What the script does”             | POST                                               | GET after rate limiter acquire                     |
| Rate limiting section                        | “Before each POST”                                 | Before each **GET** (or neutral “request”)         |
| Filename                                     | `run_snapshot_backfill.py` everywhere              | `run_snapshot_generate.py`                         |
| Header edit pointer                          | `snapshot_headers()` in `run_snapshot_backfill.py` | Same function in `run_snapshot_generate.py`        |
| “Files in this folder” / examples / `--help` | `run_snapshot_backfill.py`                         | `run_snapshot_generate.py`                         |
| “Changing behavior in code”                  | References `run_snapshot_backfill.py`              | References `run_snapshot_generate.py`              |


## What already matches (no change needed unless you want polish)

- CSV columns (`StoreId`, `TIMEZONE`), default path, skip empty IDs, header validation error.
- Timezone sort order (EST→AST→CST→MST→PST→AKST→HST, unknown last with one warning); numeric `StoreId` sort within group.
- Base URL, `numOfDay`, default `startDate`, headers, `HTTP_TIMEOUT` 120, `verify=False` + urllib3 warning suppression.
- Sliding window: 50 calls / 60s on `time.monotonic()`, acquire before send.
- Success log: 2xx only, default `snapshot_success_<UTC_YYYYMMDD_HHMMSS>.log`, format, flush, `--dry-run` skips HTTP and success log (no rate limiting in dry-run).
- CLI table: `--csv`, `--start-date`, `--limit`, `--dry-run`, `--success-log` match `parse_args()`.
- Exit `0` on completion; `1` when CSV path missing — **optional README addition:** invalid CSV headers trigger `SystemExit` with a clear message (typically exit code `1`), which the README could mention for completeness.

## Files to update

1. `**[/Users/h0t01cp/Documents/snapshot_generation_util/README.md](file:///Users/h0t01cp/Documents/snapshot_generation_util/README.md)`** — apply the edits above so your standalone copy matches the script.
2. `**[pyutils/snapshot_generation_util/README.md](pyutils/snapshot_generation_util/README.md)`** — same content if you want repo docs to stay in sync (currently identical to the Documents copy).

## Optional follow-up (script, not README)

The script’s module docstring and `Examples::` still reference `run_snapshot_backfill.py` ([lines 15–17](pyutils/snapshot_generation_util/run_snapshot_generate.py)). Updating those to `run_snapshot_generate.py` would make `python run_snapshot_generate.py --help` and copy-paste examples self-consistent; scope this only if you want docs and docstring aligned in one change set.

## Suggested README wording for the API section (concise)

- State **Method: GET** with the same base URL and query parameters table.
- Remove POST / empty body / `curl --data ''`; add a short note that parameters are query-only and POST is not used (aligns with the script comment about 405).

No code changes are required for correctness of *behavior* — this is documentation alignment only.