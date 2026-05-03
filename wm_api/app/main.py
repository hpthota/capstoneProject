from __future__ import annotations

from fastapi import FastAPI

from .routers import catalog, logistics, oms, returns, support

app = FastAPI(
    title="Walle Tools",
    description="Mock OMS, logistics, catalog, returns, and support-case APIs backed by SQLite.",
    version="0.1.0",
)

app.include_router(oms.router, prefix="/api/oms", tags=["oms"])
app.include_router(logistics.router, prefix="/api/logistics", tags=["logistics"])
app.include_router(catalog.router, prefix="/api/catalog", tags=["catalog"])
app.include_router(returns.router, prefix="/api/returns", tags=["returns"])
app.include_router(support.router, prefix="/api/support", tags=["support"])


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
