from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "cx_mock.db"
DEFAULT_XLSX_PATH = BASE_DIR / "customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx"

DB_PATH = Path(os.environ.get("WM_API_DB", str(DEFAULT_DB_PATH)))
XLSX_PATH = Path(os.environ.get("WM_API_XLSX", str(DEFAULT_XLSX_PATH)))
