from __future__ import annotations

import os
import sqlite3
from collections.abc import Generator
from pathlib import Path

from .config import DEFAULT_DB_PATH


def get_db_path() -> Path:
    return Path(os.environ.get("WM_API_DB", str(DEFAULT_DB_PATH)))


def connect() -> sqlite3.Connection:
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> Generator[sqlite3.Connection, None, None]:
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
