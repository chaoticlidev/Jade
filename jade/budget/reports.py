"""Spending analysis reports."""
from __future__ import annotations

from .tracker import BudgetTracker


class BudgetReports:
    def __init__(self, tracker: BudgetTracker):
        self.tracker = tracker

    def monthly_summary(self, month: str) -> dict:
        by_cat = self.tracker.spend_by_category(month)
        total = sum(by_cat.values())
        return {"month": month, "total": total, "by_category": by_cat}

    def top_categories(self, month: str | None = None, limit: int = 5) -> list[tuple]:
        by_cat = self.tracker.spend_by_category(month)
        return sorted(by_cat.items(), key=lambda x: x[1], reverse=True)[:limit]
