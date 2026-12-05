"""Transaction anomaly detection API for the web dashboard."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ...ml import TransactionAnomalyDetector

router = APIRouter()


class CheckIn(BaseModel):
    amount: float
    category: str = Field(default="Uncategorized", max_length=200)
    date: str | None = Field(default=None, max_length=20)


def _detector() -> TransactionAnomalyDetector:
    return TransactionAnomalyDetector()


@router.get("/api/anomalies/status")
def anomaly_status() -> dict:
    detector = _detector()
    state = detector.status()
    state["label"] = "Trained" if state["trained"] else "Not trained"
    return state


@router.post("/api/anomalies/train")
def train_anomaly(request: Request) -> dict:
    try:
        result = TransactionAnomalyDetector().train(request.app.state.conn)
    except ImportError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/api/anomalies/check")
def check_anomaly(body: CheckIn) -> dict:
    detector = _detector()
    if not detector.is_trained:
        raise HTTPException(status_code=400, detail="Train the detector first")
    return detector.detect_anomaly(body.amount, body.category, body.date)
