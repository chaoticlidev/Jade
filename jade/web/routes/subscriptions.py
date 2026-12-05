"""Subscription CRUD and user-managed types."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter()

_CADENCE_FACTOR = {
    "weekly": 52,
    "monthly": 12,
    "quarterly": 4,
    "yearly": 1,
}


class SubscriptionIn(BaseModel):
    merchant: str = Field(max_length=300)
    category: str = "Uncategorized"
    type: str = "Subscription"
    cadence: str = "monthly"
    per_charge: float = 0.0
    charges: int = 0
    last_charged: str | None = None
    status: str = "active"


class SubscriptionUpdate(BaseModel):
    merchant: str | None = None
    category: str | None = None
    type: str | None = None
    cadence: str | None = None
    per_charge: float | None = None
    charges: int | None = None
    last_charged: str | None = None
    status: str | None = None


class TypeIn(BaseModel):
    name: str = Field(max_length=200)


def _decorate(row) -> dict:
    data = dict(row)
    factor = _CADENCE_FACTOR.get(str(data.get("cadence", "")).lower(), 12)
    per_charge = float(data.get("per_charge") or 0.0)
    charges = int(data.get("charges") or 0)
    data["annual"] = round(per_charge * factor, 2)
    data["total_paid"] = round(per_charge * charges, 2)
    return data


@router.get("/api/subscriptions")
def list_subscriptions(request: Request) -> list[dict]:
    rows = request.app.state.conn.execute(
        "SELECT id, merchant, category, type, cadence, per_charge, charges, "
        "COALESCE(last_charged, '') AS last_charged, status FROM subscriptions ORDER BY id"
    ).fetchall()
    return [_decorate(row) for row in rows]


@router.post("/api/subscriptions")
def add_subscription(request: Request, body: SubscriptionIn) -> dict:
    name = body.merchant.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Merchant is required")
    conn = request.app.state.conn
    cur = conn.execute(
        "INSERT INTO subscriptions (merchant, category, type, cadence, per_charge, "
        "charges, last_charged, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            name,
            body.category or "Uncategorized",
            body.type or "Subscription",
            body.cadence or "monthly",
            float(body.per_charge),
            int(body.charges),
            body.last_charged or None,
            body.status or "active",
        ),
    )
    conn.commit()
    return {"status": "ok", "id": int(cur.lastrowid)}


@router.put("/api/subscriptions/{item_id}")
def update_subscription(request: Request, item_id: int, body: SubscriptionUpdate) -> dict:
    fields: list[str] = []
    values: list = []
    for key in (
        "merchant", "category", "type", "cadence", "per_charge", "charges",
        "last_charged", "status",
    ):
        value = getattr(body, key)
        if value is not None:
            fields.append(f"{key}=?")
            values.append(value)
    if not fields:
        raise HTTPException(status_code=400, detail="No fields to update")
    values.append(item_id)
    conn = request.app.state.conn
    cur = conn.execute(
        f"UPDATE subscriptions SET {', '.join(fields)} WHERE id=?", values
    )
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Subscription not found")
    conn.commit()
    return {"status": "ok", "id": item_id}


@router.delete("/api/subscriptions/{item_id}")
def delete_subscription(request: Request, item_id: int) -> dict:
    conn = request.app.state.conn
    cur = conn.execute("DELETE FROM subscriptions WHERE id=?", (item_id,))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Subscription not found")
    conn.commit()
    return {"status": "ok", "deleted_id": item_id}


@router.get("/api/subscription-types")
def list_types(request: Request) -> list[str]:
    rows = request.app.state.conn.execute(
        "SELECT name FROM subscription_types ORDER BY name"
    ).fetchall()
    return [str(row[0]) for row in rows]


@router.post("/api/subscription-types")
def add_type(request: Request, body: TypeIn) -> dict:
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Type name is required")
    conn = request.app.state.conn
    conn.execute("INSERT OR IGNORE INTO subscription_types (name) VALUES (?)", (name,))
    conn.commit()
    return {"status": "ok", "name": name}


@router.delete("/api/subscription-types/{name}")
def delete_type(request: Request, name: str) -> dict:
    conn = request.app.state.conn
    cur = conn.execute("DELETE FROM subscription_types WHERE name=?", (name,))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Type not found")
    conn.commit()
    return {"status": "ok", "deleted_name": name}
