"""FastAPI application for Jade."""
from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from ..cli import build_context
from ..logging_setup import get_logger
from .routes import (
    anomalies,
    assets,
    assistant,
    expenses,
    finance,
    goals,
    imports,
    net_worth,
    portfolio,
    settings,
    subscriptions,
)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

# Per-process values. They are regenerated on every start, so a page from a
# previous run cannot issue state-changing requests to a new process.
CSRF_TOKEN = secrets.token_urlsafe(32)
CSP_NONCE = secrets.token_urlsafe(16)
# Starlette 1.x removed TrustedHostMiddleware, so the equivalent check lives in
# security_middleware below. "testserver" is used by the bundled TestClient.
ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "testserver"})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

log = get_logger("jade.web.security")


@asynccontextmanager
async def lifespan(app: FastAPI):
    conn, store, provider, cfg = build_context()
    app.state.store = store
    app.state.provider = provider
    app.state.conn = conn
    app.state.model_chain = getattr(cfg, "model_chain", None)
    try:
        yield
    finally:
        if conn is not None:
            conn.close()


app = FastAPI(
    title="Jade",
    version="1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

@app.middleware("http")
async def security_middleware(request: Request, call_next):
    """Reject unknown hosts, cross-origin access, and unauthorised writes."""
    host_header = request.headers.get("host") or ""
    host = host_header.split(":")[0].strip("[]")
    if host and host not in ALLOWED_HOSTS:
        return JSONResponse(status_code=400, content={"detail": "Invalid host"})

    # Derive the expected origin from the validated Host so any loopback port
    # works while a different site or port is still rejected.
    origin = request.headers.get("origin")
    if origin and origin != f"http://{host_header}":
        return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})

    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site and fetch_site not in {"same-origin", "none"}:
        return JSONResponse(status_code=403, content={"detail": "Request site not allowed"})

    if request.method not in SAFE_METHODS:
        if request.headers.get("x-jade-csrf") != CSRF_TOKEN:
            return JSONResponse(status_code=403, content={"detail": "Invalid CSRF token"})

    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        f"script-src 'self' 'nonce-{CSP_NONCE}'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
    )
    return response


app.include_router(assistant.router)
app.include_router(portfolio.router)
app.include_router(net_worth.router)
app.include_router(finance.router)
app.include_router(expenses.router)
app.include_router(goals.router)
app.include_router(imports.router)
app.include_router(assets.router)
app.include_router(anomalies.router)
app.include_router(subscriptions.router)
app.include_router(settings.router)


@app.get("/api/csrf")
def csrf_token() -> dict:
    """Return the per-process CSRF token for the bundled page only."""
    return {"token": CSRF_TOKEN}


@app.get("/")
def index():
    with open(os.path.join(STATIC_DIR, "index.html"), "r", encoding="utf-8") as fh:
        html = fh.read()
    return HTMLResponse(html.replace("__JADE_CSP_NONCE__", CSP_NONCE))


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    import uvicorn

    uvicorn.run(app, host=host, port=port)
