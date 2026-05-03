from __future__ import annotations

import sqlite3
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query

from ..db import get_db
from ..repositories import catalog as catalog_repo
from ..schemas import row_as_dict

router = APIRouter()


@router.get("/products/{product_id}")
def get_product(
    product_id: str,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> dict[str, Any]:
    row = catalog_repo.get_product(conn, product_id)
    if not row:
        raise HTTPException(status_code=404, detail="Product not found")
    avail_rows = catalog_repo.list_availability(conn, product_id)
    availability = [row_as_dict(r) for r in avail_rows]
    out = row_as_dict(row)
    out["availability"] = availability
    return out


@router.get("/products")
def list_products(
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    category: str | None = Query(default=None),
    q: str | None = Query(default=None, description="Substring match on product name (case-insensitive)"),
) -> list[dict[str, Any]]:
    rows = catalog_repo.list_products(conn, category, q)
    return [row_as_dict(r) for r in rows]
