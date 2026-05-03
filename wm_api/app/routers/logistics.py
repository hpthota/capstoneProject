from __future__ import annotations

import sqlite3
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from ..db import get_db
from ..repositories import logistics as logistics_repo
from ..schemas import row_as_dict

router = APIRouter()


@router.get("/orders/{order_id}/shipments")
def list_shipments_for_order(
    order_id: str,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> list[dict[str, Any]]:
    rows = logistics_repo.list_shipments_for_order(conn, order_id)
    return [row_as_dict(r) for r in rows]


@router.get("/shipments/{shipment_id}")
def get_shipment(
    shipment_id: str,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> dict[str, Any]:
    row = logistics_repo.get_shipment(conn, shipment_id)
    if not row:
        raise HTTPException(status_code=404, detail="Shipment not found")
    events = [row_as_dict(r) for r in logistics_repo.list_events_for_shipment(conn, shipment_id)]
    out = row_as_dict(row)
    out["events"] = events
    return out
