"""FastAPI application for Jade."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse

from ..cli import build_context
from .routes import expenses, goals, imports, portfolio

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


@asynccontextmanager
async def lifespan(app: FastAPI):
    conn, store, provider, cfg = build_context()
    app.state.store = store
    app.state.provider = provider
    app.state.conn = conn
    try:
        yield
    finally:
        if conn is not None:
            conn.close()


app = FastAPI(title="Jade", version="1.2.0", lifespan=lifespan)

app.include_router(portfolio.router)
app.include_router(expenses.router)
app.include_router(goals.router)
app.include_router(imports.router)


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    import uvicorn

    uvicorn.run(app, host=host, port=port)