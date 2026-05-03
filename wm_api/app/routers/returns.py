from __future__ import annotations

import sqlite3
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from ..db import get_db
from ..repositories import oms as oms_repo
from ..repositories import returns as returns_repo
from ..schemas import ReturnCreate, row_as_dict

router = APIRouter()


def _new_return_id() -> str:
    return f"RET-{uuid.uuid4().hex[:12].upper()}"


@router.get("/orders/{order_id}/returns")
def list_returns_for_order(
    order_id: str,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> list[dict[str, Any]]:
    if not oms_repo.get_order(conn, order_id):
        raise HTTPException(status_code=404, detail="Order not found")
    rows = returns_repo.list_returns_for_order(conn, order_id)
    return [row_as_dict(r) for r in rows]


@router.get("/{return_id}")
def get_return(
    return_id: str,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> dict[str, Any]:
    row = returns_repo.get_return(conn, return_id)
    if not row:
        raise HTTPException(status_code=404, detail="Return not found")
    return row_as_dict(row)


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_return(
    body: ReturnCreate,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> dict[str, Any]:
    if not oms_repo.get_order(conn, body.order_id):
        raise HTTPException(status_code=404, detail="Order not found")
    return_id = _new_return_id()
    st = body.status or "requested"
    try:
        returns_repo.insert_return(conn, return_id, body.order_id, body.reason, st)
        conn.commit()
    except sqlite3.IntegrityError as e:
        conn.rollback()
        raise HTTPException(status_code=409, detail=str(e)) from e
    except sqlite3.Error as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e
    row = returns_repo.get_return(conn, return_id)
    assert row is not None
    return row_as_dict(row)
