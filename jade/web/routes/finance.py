"""Web API for debt, metrics, wishlists, and currency conversion."""
from __future__ import annotations

import csv
import io

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from ...config import JadeConfig
from ...currency import CurrencyManager
from ...data.importers.csv_importer import csv_safe_field
from ...debt import DebtTracker
from ...metrics import FinancialMetrics
from ...wishlist import WishlistTracker

router = APIRouter()


class ConvertRequest(BaseModel):
    amount: float
    base: str
    quote: str


class WishlistIn(BaseModel):
    list_name: str = Field(max_length=200)
    item: str = Field(max_length=300)
    price: float = 0.0
    category: str = "Uncategorized"
    url: str = Field(default="", max_length=1000)


class WishlistUpdate(BaseModel):
    list_name: str | None = None
    item: str | None = None
    price: float | None = None
    category: str | None = None
    url: str | None = None
    bought: bool | None = None


@router.get("/api/debt/summary")
def debt_summary(request: Request) -> dict:
    cfg = JadeConfig.load()
    annual = cfg.annual_income if cfg.annual_income > 0 else None
    return DebtTracker(request.app.state.conn).summary(annual_income=annual)


@router.get("/api/metrics")
def metrics(request: Request) -> dict:
    return FinancialMetrics(request.app.state.conn).calculate()


@router.get("/api/wishlists")
def wishlists(request: Request) -> list[dict]:
    return [item.__dict__ for item in WishlistTracker(request.app.state.conn).view()]


@router.post("/api/wishlists")
def add_wishlist(request: Request, body: WishlistIn) -> dict:
    tracker = WishlistTracker(request.app.state.conn)
    try:
        item_id = tracker.add(
            body.list_name.strip(), body.item.strip(), body.price,
            body.url, body.category,
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Wishlist name is required")
    return {"status": "ok", "id": item_id}


@router.get("/api/wishlists/export", response_class=PlainTextResponse)
def export_wishlists(request: Request) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["list_name", "item", "category", "price", "url", "status"])
    for item in WishlistTracker(request.app.state.conn).view():
        writer.writerow([
            csv_safe_field(value)
            for value in (
                item.list_name, item.item, item.category,
                item.price, item.url, item.status,
            )
        ])
    return buffer.getvalue()


@router.put("/api/wishlists/{item_id}")
def update_wishlist(request: Request, item_id: int, body: WishlistUpdate) -> dict:
    tracker = WishlistTracker(request.app.state.conn)
    current = next((item for item in tracker.view() if item.id == item_id), None)
    if current is None:
        raise HTTPException(status_code=404, detail="Wishlist item not found")
    tracker.update(
        item_id,
        body.list_name if body.list_name is not None else current.list_name,
        body.item if body.item is not None else current.item,
        body.price if body.price is not None else current.price,
        body.category if body.category is not None else current.category,
        body.url if body.url is not None else current.url,
    )
    if body.bought is not None:
        tracker.set_bought(item_id, body.bought)
    return {"status": "ok", "id": item_id}


@router.delete("/api/wishlists/{item_id}")
def delete_wishlist(request: Request, item_id: int) -> dict:
    if not WishlistTracker(request.app.state.conn).delete(item_id):
        raise HTTPException(status_code=404, detail="Wishlist item not found")
    return {"status": "ok", "deleted_id": item_id}


@router.post("/api/convert")
def convert(request: Request, body: ConvertRequest) -> dict:
    cfg = JadeConfig.load()
    manager = CurrencyManager(
        cache_file=cfg.fx_cache_path,
        ttl_seconds=cfg.fx_cache_ttl_seconds,
        timeout=cfg.fx_timeout_seconds,
    )
    return manager.convert(body.amount, body.base, body.quote)
