---
name: Alerts JSON to CSV/Excel
overview: Add a Python script in the workspace that parses [Alerts.txt](/Users/h0t01cp/Documents/myTools/Alerts.txt) (concatenated JSON objects in mixed formats), flattens nested values for tabular output, and writes CSV and/or Excel with a union of all keys across rows.
todos:
  - id: add-parser
    content: Implement concatenated JSON parser (raw_decode + C# doubled-quote fallback + skip/guard)
    status: completed
  - id: flatten-rows
    content: Union keys, flatten nested dict/list to JSON strings for cells
    status: completed
  - id: write-outputs
    content: "Add CLI: write CSV (utf-8-sig) and optional xlsx via openpyxl"
    status: completed
  - id: validate
    content: Run on Alerts.txt; verify counts and sample rows
    status: completed
isProject: false
---

# Alerts.txt to CSV/Excel export

## Input format (from [Alerts.txt](/Users/h0t01cp/Documents/myTools/Alerts.txt))

- **Not** a JSON array: many top-level objects are **concatenated** back-to-back with optional whitespace/newlines between them.
- **Two JSON dialects** appear in the same file:
  - **Standard JSON**: keys/strings use a single `"` (e.g. line 37, 130).
  - **C#-style escaping**: keys and string values use doubled quotes `""` (e.g. lines 1–12, 59–129). This is **not** valid JSON until `""` is normalized to `"` for that object only.
- **Edge cases**: Some lines append non-JSON text after a valid object (e.g. `} where id=106;` on lines 359–362). The standard approach is to parse only the JSON value and ignore trailing junk.
- **Nested values**: Some alerts have `query` as a **string**, others as a **nested object** (Elasticsearch DSL, e.g. lines 67–125, 154). For a flat table, nested `dict`/`list` values should be stored as a **single cell** using `json.dumps(...)` (compact, UTF-8).

```mermaid
flowchart LR
  readFile[Read Alerts.txt]
  parseLoop[Parse next object]
  stdJson[json.JSONDecoder.raw_decode]
  csharpFix[C# fix: try closing braces]
  flatten[Flatten row: nested to JSON string]
  unionCols[Union of all keys as columns]
  outCsv[Write CSV]
  outXlsx[Write xlsx]
  readFile --> parseLoop
  parseLoop --> stdJson
  stdJson -->|success| flatten
  stdJson -->|JSONDecodeError| csharpFix
  csharpFix -->|success| flatten
  csharpFix -->|fail| parseLoop
  flatten --> unionCols
  unionCols --> outCsv
  unionCols --> outXlsx
```



## Parsing strategy

1. **Primary path**: Walk the file with `[json.JSONDecoder().raw_decode](https://docs.python.org/3/library/json.html#json.JSONDecoder.raw_decode)` from the current index (after skipping whitespace). This correctly parses each **standard** JSON object and stops where the object ends, so trailing  `where id=106;` is naturally ignored.
2. **C#-style objects** (when `raw_decode` fails at a `{` that looks like `{\s*""`): For each candidate closing `}` position in **increasing** index order, take the substring from the opening `{` to that `}`, apply **only** `s.replace('""', '"')`, then `json.loads`. Take the **first** successful parse (shortest valid top-level object). This avoids applying the replace to valid JSON regions where `""` can mean an **empty string** (which a global replace would break).
3. **Garbage / unparseable bytes**: If both fail, advance one character (or scan to the next `{`) and optionally record a warning count so you know if anything was skipped.
4. **Rows**: Append each parsed `dict` to a list.

## Tabular shape

- Build the **sorted union of all keys** seen across objects (or preserve first-seen order via `dict` insertion order) so columns cover every alert type.
- **Cell values**: `str` / `int` / `bool` / `None` as usual; `**dict` and `list`** → `json.dumps(value, ensure_ascii=False)` so Excel/CSV stay flat.
- Optional: add a `**_source_row**` or `**_index**` column (0-based row index in output) for traceability.

## Output files and dependencies


| Output            | Implementation                                                                                                                                                                                  |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **CSV**           | `[csv](https://docs.python.org/3/library/csv.html)` module, `utf-8-sig` encoding (Excel-friendly BOM on Windows).                                                                               |
| **Excel (.xlsx)** | `[openpyxl](https://openpyxl.readthedocs.io/)` `Workbook` + one sheet (e.g. `Alerts`), or `**pandas`** + `openpyxl` if you prefer one-liner `DataFrame.to_excel` — slightly heavier dependency. |


Recommendation: **stdlib CSV** + **openpyxl** for xlsx keeps the script straightforward without requiring pandas unless you already use it.

## Deliverables (after you approve)

- New script: e.g. `[/Users/h0t01cp/Documents/myTools/alerts_to_tabular.py](/Users/h0t01cp/Documents/myTools/alerts_to_tabular.py)` with:
  - CLI: `python alerts_to_tabular.py [--input Alerts.txt] [--csv out.csv] [--xlsx out.xlsx]` (require at least one of `--csv` / `--xlsx`; default input path next to the script or cwd).
  - Summary print: number of objects parsed, warnings for skipped bytes (if any).
- Optional `[requirements.txt](/Users/h0t01cp/Documents/myTools/requirements.txt)` listing `openpyxl` (only needed for Excel).

## Validation

- Run the script against the existing [Alerts.txt](/Users/h0t01cp/Documents/myTools/Alerts.txt) and confirm row count is reasonable (hundreds of objects expected from file size) and spot-check a few known lines (e.g. early Solr alerts, a RAP alert near the end, one nested-`query` object).

