"""Expenses and budget web API routes with full CRUD."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

router = APIRouter()


class ExpenseIn(BaseModel):
    date: str
    amount: float
    category: str | None = None
    description: str = ""
    account: str = ""


class ExpenseUpdate(BaseModel):
    date: str | None = None
    amount: float | None = None
    category: str | None = None
    description: str | None = None
    account: str | None = None


@router.get("/api/expenses")
def expenses_list(request: Request, limit: int = Query(100, ge=1, le=1000)):
    from ...budget import BudgetTracker

    tracker = BudgetTracker(request.app.state.conn)
    return [e.__dict__ for e in tracker.list_expenses(limit=limit)]


@router.post("/api/expenses")
def expenses_add(request: Request, body: ExpenseIn):
    from ...budget import BudgetTracker

    tracker = BudgetTracker(request.app.state.conn)
    tracker.add_expense(
        body.date,
        body.amount,
        category=body.category,
        description=body.description,
        account=body.account,
    )
    return {"status": "ok"}


@router.delete("/api/expenses/{expense_id}")
def expenses_delete(request: Request, expense_id: int):
    conn = request.app.state.conn
    cur = conn.execute(
        "DELETE FROM transactions WHERE id=? AND type='expense'", (expense_id,)
    )
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Expense not found")
    conn.commit()
    return {"status": "ok", "deleted_id": expense_id}


@router.put("/api/expenses/{expense_id}")
def expenses_update(request: Request, expense_id: int, body: ExpenseUpdate):
    conn = request.app.state.conn
    fields = []
    values = []
    for key in ("date", "amount", "category", "description", "account"):
        val = getattr(body, key, None)
        if val is not None:
            fields.append(f"{key}=?")
            # The API exposes positive magnitudes; persistence uses signed rows.
            values.append(-abs(val) if key == "amount" else val)
    if not fields:
        raise HTTPException(status_code=400, detail="No fields to update")
    values.append(expense_id)
    cur = conn.execute(
        f"UPDATE transactions SET {', '.join(fields)} WHERE id=? AND type='expense'",
        values,
    )
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Expense not found")
    conn.commit()
    return {"status": "ok", "updated_id": expense_id}


@router.get("/api/expenses/categories")
def expenses_categories(request: Request, month: str | None = None):
    from ...budget import BudgetTracker

    tracker = BudgetTracker(request.app.state.conn)
    return {"categories": tracker.spend_by_category(month)}


@router.get("/api/expenses/summary")
def expenses_summary(request: Request, month: str | None = None):
    from ...budget import BudgetReports, BudgetTracker

    tracker = BudgetTracker(request.app.state.conn)
    reports = BudgetReports(tracker)
    summary = reports.monthly_summary(month or "2026-07")
    top = reports.top_categories(month, limit=10)
    summary["top_categories"] = top
    return summary