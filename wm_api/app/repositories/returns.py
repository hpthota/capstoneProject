from __future__ import annotations

import sqlite3


def get_return(conn: sqlite3.Connection, return_id: str) -> sqlite3.Row | None:
    cur = conn.execute("SELECT * FROM returns WHERE return_id = ?", (return_id,))
    return cur.fetchone()


def list_returns_for_order(conn: sqlite3.Connection, order_id: str) -> list[sqlite3.Row]:
    cur = conn.execute(
        "SELECT * FROM returns WHERE order_id = ? ORDER BY return_id",
        (order_id,),
    )
    return cur.fetchall()


def insert_return(
    conn: sqlite3.Connection,
    return_id: str,
    order_id: str,
    reason: str,
    status: str,
) -> None:
    conn.execute(
        """
        INSERT INTO returns (return_id, order_id, reason, status)
        VALUES (?, ?, ?, ?)
        """,
        (return_id, order_id, reason, status),
    )
