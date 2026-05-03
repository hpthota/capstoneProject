---
name: ShpCap snapshot script
overview: Add a Python utility under `pyutils/ShpCapBackfill/` that reads store IDs and timezones from the CSV, orders calls per Instructions.txt (EST/AST first, then CST, MST, PST, then remaining zones), invokes the cosmos snapshot API with a strictly enforced 50-requests-per-rolling-minute cap, writes successful store IDs to an append-only log with per-line flush, and uses `requests` aligned with existing pyutils HTTP patterns.
todos:
  - id: add-script
    content: "Add run_snapshot_backfill.py: CSV load, timezone order, POST + headers, sliding-window 50/min limiter, stdout logging"
    status: completed
  - id: success-log
    content: Append+flush success log (store id per line, timestamp optional); open in line-buffered or flush after each write
    status: completed
  - id: cli-flags
    content: "Add argparse: --dry-run, --limit, --start-date, --csv, --success-log path with sensible default"
    status: completed
isProject: false
---

# ShpCapBackfill cosmos snapshot runner

## Requirements (from [Instructions.txt](pyutils/ShpCapBackfill/Instructions.txt))

- **Input**: All stores in [StoreTimezone_List.csv](pyutils/ShpCapBackfill/StoreTimezone_List.csv) (`StoreId`, `TIMEZONE`).
- **API**: `POST` with empty body (matches `curl --data ''`) to  
`http://caps-cosmos-api-wcnp-read.prod.walmart.com/caps-app/capservices/baas/cosmos/snapshot`  
with query params: `storeIds=<id>`, `startDate=2026-04-07`, `numOfDay=BAKERY_PICKUP:0,PHARMACY_IMMUNIZATION:0,DEFAULT:10` (use `requests`/`urllib.parse` so encoding is correct; do not hand-copy the percent-encoded string unless preferred).
- **Headers**: `WM_CONSUMER.TENANT_ID: 0`, `Content-Type: application/json`, `x-o-segment: oaoh`, `WM_QOS.CORRELATION_ID: testprodsnapshot1` (as in instructions).
- **Rate (strict)**: **At most 50 API calls in any rolling 60-second window** — not merely “~1.2s apart” on average. Implement a **sliding window**: keep a deque (or list) of monotonic timestamps for the last calls; before each request, drop entries older than 60s; if the window already has 50 timestamps, **sleep until the oldest expires** (so bursts early in a minute cannot exceed 50/min). This matches “strictly enforce 50 stores per min.”
- **Order**: Process **EST**, then **AST**, then **CST**, **MST**, **PST**, then any other values present in the file (**AKST**, **HST**) in a fixed trailing order; **unknown** `TIMEZONE` values last (alphabetically or as-is) with a log warning so nothing is dropped silently.

## Implementation sketch

- **New file**: e.g. `[pyutils/ShpCapBackfill/run_snapshot_backfill.py](pyutils/ShpCapBackfill/run_snapshot_backfill.py)` (single script; `__main`__ entrypoint).
- **CSV loading**: `csv.DictReader` on `StoreTimezone_List.csv` next to the script (path via `pathlib` relative to `__file`__). Skip the header row naturally; ignore blank rows; coerce `StoreId` to string for the URL.
- **Sorting**: Build a list of `(priority, store_id)` where `priority` comes from a dict mapping `TIMEZONE` → integer (EST=0, AST=1, CST=2, MST=3, PST=4, AKST=5, HST=6, unknown=99 with secondary sort on timezone string and store id for stability).
- **HTTP**: `requests.Session().post(url, headers=..., data="", timeout=..., verify=False)` — `**verify=False`** matches existing internal API scripts in this repo (`[pyutils/store_capacity_refresh_and_validation/script.py](pyutils/store_capacity_refresh_and_validation/script.py)`, `[pyutils/store_lmp_oe_validation/script.py](pyutils/store_lmp_oe_validation/script.py)`).
- **Throttle**: Before each `session.post`, call `acquire()` on a sliding window: deque of monotonic timestamps, max length 50, drop entries older than 60s; if at capacity, sleep until the oldest timestamp is outside the window, then append `now` and proceed. Timestamp is recorded **immediately before** the request is sent so **outbound** rate is strictly ≤50/min in any rolling 60s window.
- **Success log (live)**: Dedicated file (default e.g. `snapshot_success_<timestamp>.log` under `ShpCapBackfill/`, overridable via `--success-log`). On each **successful** call (e.g. HTTP 2xx and optionally body check if API contract is known — otherwise 2xx only), **append one line** (e.g. `store_id` or `ISO8601,store_id`), then `**file.flush()`** (and `os.fsync(f.fileno())` only if disk durability across crashes is required — usually `flush()` is enough for “constantly updated” visibility). Do not buffer a batch of successes in memory for this file.
- **Observability**: `logging` to stdout for all attempts (store id, timezone, status, errors on failure). Success file is the audit trail of completed stores only.
- **Optional CLI flags** (small, useful for validation): `--dry-run` (print order and URLs without calling), `--limit N` (first N stores after sort), `--start-date YYYY-MM-DD` (default `2026-04-07`), `--csv PATH` (default bundled CSV), `--success-log PATH`. Keeps the script safe to test without hitting all ~4.6k stores.

## Dependencies

- `**requests`** — already listed in [pyutils/requirements.txt](pyutils/requirements.txt). No need to add `pandas` for this two-column CSV.

## Out of scope (unless you want them later)

- Retries/backoff (not in Instructions.txt); can add if the API is flaky.
- Parallel workers — would conflict with a strict global cap unless a shared limiter is used; **sequential execution + sliding window** keeps the limiter trivially correct.

