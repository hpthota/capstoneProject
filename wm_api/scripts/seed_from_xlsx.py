#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import DB_PATH, XLSX_PATH  # noqa: E402
from app.seed_db import seed_from_xlsx  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description="Load dummy CX xlsx into SQLite for wm_api.")
    p.add_argument("--db", type=Path, default=DB_PATH, help="SQLite database file to create")
    p.add_argument("--xlsx", type=Path, default=XLSX_PATH, help="Source workbook path")
    args = p.parse_args()
    seed_from_xlsx(args.db, args.xlsx)
    print(f"Seeded {args.db} from {args.xlsx}")


if __name__ == "__main__":
    main()
