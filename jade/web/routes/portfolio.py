"""Portfolio web API routes with full CRUD and analytics."""
from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter()


class PositionIn(BaseModel):
    symbol: str
    quantity: float = 1.0
    cost_basis: float = 0.0
    purchase_date: str | None = None


class WatchIn(BaseModel):
    symbol: str


@router.get("/api/portfolio")
def portfolio_list(request: Request):
    store = request.app.state.store
    return store.value()


@router.post("/api/portfolio/positions")
def portfolio_add(request: Request, body: PositionIn):
    store = request.app.state.store
    store.add_position(
        body.symbol.upper(),
        body.quantity,
        cost_basis=body.cost_basis,
        purchase_date=body.purchase_date,
    )
    return {"status": "ok", "symbol": body.symbol.upper()}


@router.delete("/api/portfolio/positions/{symbol}")
def portfolio_remove(request: Request, symbol: str):
    store = request.app.state.store
    store.remove_position(symbol.upper())
    return {"status": "ok", "symbol": symbol.upper()}


@router.get("/api/portfolio/watchlist")
def watchlist_list(request: Request):
    store = request.app.state.store
    return {"watchlist": store.list_watchlist()}


@router.post("/api/portfolio/watchlist")
def watchlist_add(request: Request, body: WatchIn):
    store = request.app.state.store
    store.add_watch(body.symbol.upper())
    return {"status": "ok", "symbol": body.symbol.upper()}


@router.delete("/api/portfolio/watchlist/{symbol}")
def watchlist_remove(request: Request, symbol: str):
    store = request.app.state.store
    store.remove_watch(symbol.upper())
    return {"status": "ok", "symbol": symbol.upper()}


@router.get("/api/portfolio/analytics")
def portfolio_analytics(request: Request):
    from ...portfolio import PortfolioAnalytics

    store = request.app.state.store
    conn = request.app.state.conn
    value = store.value()
    symbols = [p["symbol"] for p in value["positions"]]
    metrics = PortfolioAnalytics(conn)
    results = {}
    for sym in symbols:
        m = metrics.metrics(sym)
        results[sym] = {
            "daily_return": round(m.daily_return, 6),
            "weekly_return": round(m.weekly_return, 6),
            "monthly_return": round(m.monthly_return, 6),
            "sharpe": round(m.sharpe, 4),
            "max_drawdown": round(m.max_drawdown, 4),
        }
    alloc = metrics.allocation(value)
    return {"metrics": results, "allocation": alloc, "positions": value["positions"]}


@router.get("/api/portfolio/analytics/{symbol}")
def symbol_analytics(request: Request, symbol: str):
    from ...portfolio import PortfolioAnalytics

    conn = request.app.state.conn
    m = PortfolioAnalytics(conn).metrics(symbol.upper())
    return {
        "symbol": symbol.upper(),
        "daily_return": round(m.daily_return, 6),
        "weekly_return": round(m.weekly_return, 6),
        "monthly_return": round(m.monthly_return, 6),
        "sharpe": round(m.sharpe, 4),
        "max_drawdown": round(m.max_drawdown, 4),
    }