"""Budget screen for the Jade TUI - expenses and spending categories."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Header, Footer, Label

from ...budget import BudgetTracker


class BudgetScreen(Screen):
    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical():
            yield Label("Budget & Expenses", id="title")
            yield Label("", id="spending_total")
            yield DataTable(id="categories")
            yield Label("Recent Transactions", classes="section-label")
            yield DataTable(id="expenses")
        yield Footer()

    def on_mount(self) -> None:
        cat_table = self.query_one("#categories", DataTable)
        cat_table.add_columns("Category", "Total")
        exp_table = self.query_one("#expenses", DataTable)
        exp_table.add_columns("Date", "Amount", "Category", "Description")
        self.refresh_data()

    def refresh_data(self) -> None:
        conn = self.app.conn
        tracker = BudgetTracker(conn)

        by_cat = tracker.spend_by_category()
        total = sum(by_cat.values())
        self.query_one("#spending_total", Label).update(
            f"Total Spending: [bold]${total:,.2f}[/]"
        )

        cat_table = self.query_one("#categories", DataTable)
        cat_table.clear()
        for cat, amt in sorted(by_cat.items(), key=lambda x: x[1], reverse=True):
            cat_table.add_row(cat, f"${amt:,.2f}")

        exp_table = self.query_one("#expenses", DataTable)
        exp_table.clear()
        for e in tracker.list_expenses(limit=20):
            color = "green" if e.amount >= 0 else ""
            sign = "+" if e.amount >= 0 else ""
            exp_table.add_row(
                e.date,
                f"[{color}]{sign}${e.amount:,.2f}[/]" if color else f"{sign}${e.amount:,.2f}",
                e.category,
                e.description[:40] if e.description else "",
            )