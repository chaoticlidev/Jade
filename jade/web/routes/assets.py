"""Manual net-worth asset bucket API."""
from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

router = APIRouter()


class AssetIn(BaseModel):
    name: str = Field(max_length=200)
    value: float


@router.get("/api/assets")
def list_assets(request: Request) -> list[dict]:
    rows = request.app.state.conn.execute(
        "SELECT id, name, value FROM assets ORDER BY name"
    ).fetchall()
    return [dict(row) for row in rows]


@router.put("/api/assets")
def upsert_asset(request: Request, body: AssetIn) -> dict:
    name = body.name.strip()
    if not name:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail="Asset name is required")
    conn = request.app.state.conn
    conn.execute(
        "INSERT INTO assets (name, value) VALUES (?, ?) "
        "ON CONFLICT(name) DO UPDATE SET value=excluded.value, "
        "updated_at=datetime('now')",
        (name, float(body.value)),
    )
    conn.commit()
    return {"status": "ok", "name": name, "value": float(body.value)}


@router.delete("/api/assets/{asset_id}")
def delete_asset(request: Request, asset_id: int) -> dict:
    conn = request.app.state.conn
    cur = conn.execute("DELETE FROM assets WHERE id=?", (asset_id,))
    if cur.rowcount == 0:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Asset not found")
    conn.commit()
    return {"status": "ok", "deleted_id": asset_id}
