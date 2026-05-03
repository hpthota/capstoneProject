from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ReturnCreate(BaseModel):
    order_id: str
    reason: str
    status: str | None = Field(default="requested")


class SupportCaseCreate(BaseModel):
    order_id: str | None = None
    issue: str
    status: str | None = Field(default="open")


def row_as_dict(row: Any) -> dict[str, Any]:
    return {k: row[k] for k in row.keys()}
