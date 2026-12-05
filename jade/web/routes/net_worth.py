"""Net worth snapshot and breakdown API."""
from __future__ import annotations

from fastapi import APIRouter, Request

from ...networth import net_worth_breakdown, record_snapshot

router = APIRouter()


@router.get("/api/net-worth")
def net_worth(request: Request) -> list[dict]:
    """Return recorded snapshots, newest first, or an empty list."""
    rows = request.app.state.conn.execute(
        "SELECT date, total_value, breakdown_json FROM net_worth_snapshots ORDER BY date DESC"
    ).fetchall()
    return [dict(row) for row in rows]


@router.get("/api/net-worth/summary")
def net_worth_summary(request: Request) -> dict:
    """Return the current breakdown across all asset components."""
    return net_worth_breakdown(request.app.state.conn)


@router.post("/api/net-worth/snapshot")
def net_worth_snapshot(request: Request) -> dict:
    """Record or replace today's snapshot, then return the breakdown."""
    return record_snapshot(request.app.state.conn)
