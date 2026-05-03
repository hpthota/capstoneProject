from __future__ import annotations

import sqlite3


def get_case(conn: sqlite3.Connection, case_id: str) -> sqlite3.Row | None:
    cur = conn.execute("SELECT * FROM support_cases WHERE case_id = ?", (case_id,))
    return cur.fetchone()


def insert_case(
    conn: sqlite3.Connection,
    case_id: str,
    order_id: str | None,
    issue: str,
    status: str,
) -> None:
    conn.execute(
        """
        INSERT INTO support_cases (case_id, order_id, issue, status)
        VALUES (?, ?, ?, ?)
        """,
        (case_id, order_id, issue, status),
    )
