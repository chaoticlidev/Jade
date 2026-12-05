"""CSV import API routes — upload holdings or expenses CSV."""
from __future__ import annotations

import os
import tempfile

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from ...logging_setup import get_logger

router = APIRouter()
MAX_UPLOAD_BYTES = 5_000_000
log = get_logger("jade.web.imports")


async def _import_upload(request: Request, file: UploadFile, kind: str) -> dict:
    """Import an uploaded CSV without leaving the temporary file behind."""
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")

    tmp_path: str | None = None
    try:
        content = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="CSV file is too large")
        with tempfile.NamedTemporaryFile(mode="wb", suffix=".csv", delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        from ...data.importers import import_expenses_csv, import_holdings_csv

        importer = import_holdings_csv if kind == "holdings" else import_expenses_csv
        count = importer(request.app.state.conn, tmp_path)
        return {"status": "ok", "imported": count, "kind": kind}
    except HTTPException:
        raise
    except Exception as exc:
        log.warning("csv.import_failed", kind=kind, error=str(exc))
        raise HTTPException(status_code=400, detail="CSV import failed") from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.post("/api/import/holdings")
async def import_holdings(request: Request, file: UploadFile = File(...)):
    return await _import_upload(request, file, "holdings")


@router.post("/api/import/expenses")
async def import_expenses(request: Request, file: UploadFile = File(...)):
    return await _import_upload(request, file, "expenses")
