from __future__ import annotations

import sqlite3


def get_product(conn: sqlite3.Connection, product_id: str) -> sqlite3.Row | None:
    cur = conn.execute("SELECT * FROM products WHERE product_id = ?", (product_id,))
    return cur.fetchone()


def list_availability(conn: sqlite3.Connection, product_id: str) -> list[sqlite3.Row]:
    cur = conn.execute(
        """
        SELECT i.product_id, i.warehouse_id, i.quantity_available, w.location
        FROM inventory i
        JOIN warehouses w ON w.warehouse_id = i.warehouse_id
        WHERE i.product_id = ?
        ORDER BY i.warehouse_id
        """,
        (product_id,),
    )
    return cur.fetchall()


def list_products(
    conn: sqlite3.Connection,
    category: str | None,
    q: str | None,
) -> list[sqlite3.Row]:
    clauses: list[str] = []
    params: list[str] = []
    if category:
        clauses.append("category = ?")
        params.append(category)
    if q:
        clauses.append("LOWER(name) LIKE ?")
        params.append(f"%{q.lower()}%")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM products {where} ORDER BY product_id"
    cur = conn.execute(sql, params)
    return cur.fetchall()
