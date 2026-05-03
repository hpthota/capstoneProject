from __future__ import annotations

import sqlite3


def get_order(conn: sqlite3.Connection, order_id: str) -> sqlite3.Row | None:
    cur = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,))
    return cur.fetchone()


def list_order_items(conn: sqlite3.Connection, order_id: str) -> list[sqlite3.Row]:
    cur = conn.execute(
        "SELECT * FROM order_items WHERE order_id = ? ORDER BY product_id",
        (order_id,),
    )
    return cur.fetchall()


def get_customer(conn: sqlite3.Connection, customer_id: str) -> sqlite3.Row | None:
    cur = conn.execute("SELECT * FROM customers WHERE customer_id = ?", (customer_id,))
    return cur.fetchone()


def list_orders_for_customer(conn: sqlite3.Connection, customer_id: str) -> list[sqlite3.Row]:
    cur = conn.execute(
        "SELECT * FROM orders WHERE customer_id = ? ORDER BY order_date",
        (customer_id,),
    )
    return cur.fetchall()


def order_is_shipped(conn: sqlite3.Connection, order_id: str) -> bool:
    """Shipped if any shipment row has a non-empty ship_date (PRD pre-ship cancel rule)."""
    cur = conn.execute(
        """
        SELECT 1 FROM shipments
        WHERE order_id = ?
          AND ship_date IS NOT NULL
          AND TRIM(ship_date) != ''
        LIMIT 1
        """,
        (order_id,),
    )
    return cur.fetchone() is not None


def set_order_status(conn: sqlite3.Connection, order_id: str, status: str) -> None:
    conn.execute(
        "UPDATE orders SET status = ? WHERE order_id = ?",
        (status, order_id),
    )
