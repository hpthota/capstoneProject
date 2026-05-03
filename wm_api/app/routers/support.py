from __future__ import annotations

import sqlite3
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from ..db import get_db
from ..repositories import support as support_repo
from ..schemas import SupportCaseCreate, row_as_dict

router = APIRouter()


def _new_case_id() -> str:
    return f"CASE-{uuid.uuid4().hex[:12].upper()}"


@router.get("/cases/{case_id}")
def get_case(
    case_id: str,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> dict[str, Any]:
    row = support_repo.get_case(conn, case_id)
    if not row:
        raise HTTPException(status_code=404, detail="Support case not found")
    return row_as_dict(row)


@router.post("/cases", status_code=status.HTTP_201_CREATED)
def create_case(
    body: SupportCaseCreate,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> dict[str, Any]:
    case_id = _new_case_id()
    st = body.status or "open"
    try:
        support_repo.insert_case(conn, case_id, body.order_id, body.issue, st)
        conn.commit()
    except sqlite3.Error as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e
    row = support_repo.get_case(conn, case_id)
    assert row is not None
    return row_as_dict(row)
