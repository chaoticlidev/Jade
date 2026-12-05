"""Assistant API routes."""
from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...ai.assistant import Assistant

router = APIRouter()


class AskRequest(BaseModel):
    question: str = Field(max_length=2000)


@router.post("/api/ask")
def ask(request: Request, body: AskRequest) -> dict:
    assistant = Assistant(
        conn=request.app.state.conn,
        chain=getattr(request.app.state, "model_chain", None),
    )
    return assistant.ask(body.question).to_dict()


@router.get("/api/assistant/status")
def status(request: Request) -> dict:
    assistant = Assistant(
        conn=request.app.state.conn,
        chain=getattr(request.app.state, "model_chain", None),
    )
    return assistant.status()
