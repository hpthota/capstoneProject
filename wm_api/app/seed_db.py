from __future__ import annotations

import sqlite3
from pathlib import Path

from .xlsx_stdlib import iter_workbook_sheets


def seed_from_xlsx(db_path: Path, xlsx_path: Path) -> None:
    if not xlsx_path.is_file():
        raise FileNotFoundError(f"XLSX not found: {xlsx_path}")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    try:
        for sheet_name, rows in iter_workbook_sheets(xlsx_path):
            if not rows:
                continue
            raw_headers = rows[0]
            headers: list[str] = []
            for i, h in enumerate(raw_headers):
                if h is None or str(h).strip() == "":
                    headers.append(f"col_{i}")
                else:
                    headers.append(str(h).strip())
            col_defs = ", ".join(f'"{h}" TEXT' for h in headers)
            conn.execute(f'CREATE TABLE "{sheet_name}" ({col_defs})')
            quoted_cols = ", ".join(f'"{h}"' for h in headers)
            placeholders = ", ".join("?" * len(headers))
            insert_sql = f'INSERT INTO "{sheet_name}" ({quoted_cols}) VALUES ({placeholders})'
            for row in rows[1:]:
                if row is None or all(c is None or str(c).strip() == "" for c in row):
                    continue
                values = list(row[: len(headers)])
                if len(values) < len(headers):
                    values.extend([None] * (len(headers) - len(values)))
                db_row: list[str | None] = []
                for v in values:
                    if v is None:
                        db_row.append(None)
                    else:
                        db_row.append(str(v))
                conn.execute(insert_sql, db_row)
        conn.commit()
    finally:
        conn.close()
