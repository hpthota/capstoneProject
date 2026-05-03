from __future__ import annotations

import sqlite3
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from ..db import get_db
from ..repositories import oms as oms_repo
from ..schemas import row_as_dict

router = APIRouter()


def _order_summary(row: sqlite3.Row) -> dict[str, Any]:
    return row_as_dict(row)


@router.get("/orders/{order_id}")
def get_order(
    order_id: str,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> dict[str, Any]:
    order = oms_repo.get_order(conn, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    customer = oms_repo.get_customer(conn, order["customer_id"])
    items = [row_as_dict(r) for r in oms_repo.list_order_items(conn, order_id)]
    out = row_as_dict(order)
    out["customer"] = row_as_dict(customer) if customer else None
    out["items"] = items
    return out


@router.get("/customers/{customer_id}/orders")
def list_customer_orders(
    customer_id: str,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> list[dict[str, Any]]:
    cust = oms_repo.get_customer(conn, customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found")
    return [_order_summary(r) for r in oms_repo.list_orders_for_customer(conn, customer_id)]


@router.post("/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> dict[str, Any]:
    order = oms_repo.get_order(conn, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    status_val = (order["status"] or "").strip().upper()
    if status_val == "CANCELLED":
        items = [row_as_dict(r) for r in oms_repo.list_order_items(conn, order_id)]
        out = row_as_dict(order)
        out["customer"] = row_as_dict(oms_repo.get_customer(conn, order["customer_id"]))
        out["items"] = items
        return out
    if oms_repo.order_is_shipped(conn, order_id):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ORDER_ALREADY_SHIPPED",
                "message": "Cannot cancel: order has shipped (shipment with ship_date exists).",
            },
        )
    try:
        oms_repo.set_order_status(conn, order_id, "CANCELLED")
        conn.commit()
    except sqlite3.Error as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e
    order2 = oms_repo.get_order(conn, order_id)
    assert order2 is not None
    items = [row_as_dict(r) for r in oms_repo.list_order_items(conn, order_id)]
    out = row_as_dict(order2)
    out["customer"] = row_as_dict(oms_repo.get_customer(conn, order2["customer_id"]))
    out["items"] = items
    return out
