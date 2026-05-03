from __future__ import annotations

import sqlite3


def list_shipments_for_order(conn: sqlite3.Connection, order_id: str) -> list[sqlite3.Row]:
    cur = conn.execute(
        "SELECT * FROM shipments WHERE order_id = ? ORDER BY ship_date",
        (order_id,),
    )
    return cur.fetchall()


def get_shipment(conn: sqlite3.Connection, shipment_id: str) -> sqlite3.Row | None:
    cur = conn.execute("SELECT * FROM shipments WHERE shipment_id = ?", (shipment_id,))
    return cur.fetchone()


def list_events_for_shipment(conn: sqlite3.Connection, shipment_id: str) -> list[sqlite3.Row]:
    cur = conn.execute(
        """
        SELECT * FROM fulfillment_events
        WHERE shipment_id = ?
        ORDER BY event_time
        """,
        (shipment_id,),
    )
    return cur.fetchall()
