"""Goals web API routes - CRUD for financial goals."""
from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

router = APIRouter()


class GoalIn(BaseModel):
    name: str = Field(max_length=200)
    target: float
    current: float = 0.0


class GoalUpdate(BaseModel):
    current: float


@router.get("/api/goals")
def goals_list(request: Request):
    from ...portfolio import GoalTracker

    tracker = GoalTracker(request.app.state.conn)
    return [g.__dict__ for g in tracker.list_goals()]


@router.post("/api/goals")
def goals_set(request: Request, body: GoalIn):
    from ...portfolio import GoalTracker

    tracker = GoalTracker(request.app.state.conn)
    tracker.set(body.name, body.target, body.current)
    return {"status": "ok", "goal": body.name}


@router.put("/api/goals/{name}")
def goals_update(request: Request, name: str, body: GoalUpdate):
    from ...portfolio import GoalTracker

    tracker = GoalTracker(request.app.state.conn)
    tracker.update(name, body.current)
    return {"status": "ok", "goal": name}