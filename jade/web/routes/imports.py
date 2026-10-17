"""CSV import API routes — upload holdings or expenses CSV."""
from __future__ import annotations

import tempfile

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

router = APIRouter()


@router.post("/api/import/holdings")
async def import_holdings(request: Request, file: UploadFile = File(...)):
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")
    try:
        content = await file.read()
        with tempfile.NamedTemporaryFile(mode="wb", suffix=".csv", delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name
        from ...data.importers import import_holdings_csv

        n = import_holdings_csv(request.app.state.conn, tmp_path)
        return {"status": "ok", "imported": n, "kind": "holdings"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/api/import/expenses")
async def import_expenses(request: Request, file: UploadFile = File(...)):
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")
    try:
        content = await file.read()
        with tempfile.NamedTemporaryFile(mode="wb", suffix=".csv", delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name
        from ...data.importers import import_expenses_csv

        n = import_expenses_csv(request.app.state.conn, tmp_path)
        return {"status": "ok", "imported": n, "kind": "expenses"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
