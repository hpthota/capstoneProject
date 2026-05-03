---
name: Externalize Inputs And Outputs
overview: Replace hardcoded `SAMPLE_INPUTS` in `main.py` with file-driven incident loading and persist workflow results to timestamped output files for report history.
todos:
  - id: create-input-file
    content: Create `incident_report.txt` with one incident per line (migrated from hardcoded list).
    status: completed
  - id: refactor-main-io
    content: Refactor `main.py` to load incidents from file and write results to timestamped `prioritization_output_*.txt` files.
    status: completed
  - id: verify-run
    content: Run `python main.py` and verify output file creation and case/result consistency.
    status: completed
isProject: false
---

# Plan: Externalize Incidents and Persist Results

## Scope

- Update `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 12/mini project/supply_chain_crew_submission/main.py](/Users/h0t01cp/Documents/IITM Agentic%20AI/Week%2012/mini%20project/supply_chain_crew_submission/main.py)` so it no longer hardcodes incidents.
- Add input file `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 12/mini project/supply_chain_crew_submission/incident_report.txt](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2012/mini%20project/supply_chain_crew_submission/incident_report.txt)`.
- Write all per-case workflow results to timestamped files like `[/Users/h0t01cp/Documents/IITM Agentic AI/Week 12/mini project/supply_chain_crew_submission/prioritization_output_YYYYMMDD_HHMMSS.txt](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Week%2012/mini%20project/supply_chain_crew_submission/prioritization_output_YYYYMMDD_HHMMSS.txt)`.

## Planned Changes

- In `main.py`, replace the current in-code list:
  - `SAMPLE_INPUTS = [ ... ]`
  - and the loop `for i, incident in enumerate(SAMPLE_INPUTS, start=1):`
- Add a small helper function to read incidents from `incident_report.txt`:
  - one incident per non-empty line
  - trim whitespace
  - ignore blank lines
- Refactor the runner function (currently `print_sample_runs`) into a file-based flow:
  - load incidents from `incident_report.txt`
  - run `run_incident_flow()` for each incident
  - collect serialized JSON output (`result.model_dump()`)
  - create a runtime timestamp string using `datetime.now().strftime("%Y%m%d_%H%M%S")`
  - write formatted results to `prioritization_output_<timestamp>.txt`
  - optionally keep console prints for progress visibility, while file becomes the canonical output artifact
- Add defensive behavior:
  - clear message if `incident_report.txt` is missing or empty
  - never overwrite previous outputs; each run creates a new timestamped file

## File Content Plan

- `incident_report.txt` will contain the current 8 sample incidents (one per line), migrated from `main.py`.
- `prioritization_output_<timestamp>.txt` format per case:
  - case separator
  - original incident text
  - pretty-printed JSON result

## Validation

- Run `python main.py` and verify:
  - incidents are read from `incident_report.txt`
  - a new timestamped output file is created on each run
  - number of output cases matches number of non-empty input lines
  - workflow behavior remains unchanged for same incident inputs

