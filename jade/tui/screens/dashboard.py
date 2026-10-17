"""Dashboard screen for the Jade TUI."""
from __future__ import annotations

from typing import TYPE_CHECKING

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Header, Footer, Label, Input

from ..widgets.sparkline import Sparkline

if TYPE_CHECKING:
    from ..app import JadeTUI
    from ...portfolio import PortfolioStore


class DashboardScreen(Screen):
    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical():
            yield Label("💎 Jade — Dashboard", id="title")
            yield Label("", id="total")
            yield Sparkline([], id="spark")
            yield DataTable(id="positions")
            yield Input(placeholder="Type a command (briefing, weekly, options, chart, help)...", id="command_input")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#positions", DataTable)
        table.add_columns("Symbol", "Qty", "Price", "Value", "Chg%")
        self.refresh_data()

    def refresh_data(self) -> None:
        app: JadeTUI = self.app  # type: ignore[assignment]
        store: PortfolioStore = app.store
        value = store.value()
        gain = value["total_gain"]
        gain_pct = value["total_gain_percent"]
        direction = "↑" if gain >= 0 else "↓"
        color = "green" if gain >= 0 else "red"
        self.query_one("#total", Label).update(
            f"Total: [bold]${value['total_value']:,.2f}[/]  "
            f"Gain/Loss: [{color}]{direction} ${gain:,.2f} ({gain_pct:+.2f}%)[/]"
        )
        spark = self.query_one("#spark", Sparkline)
        spark.data = [p["value"] for p in value["positions"]]
        table = self.query_one("#positions", DataTable)
        table.clear()
        for p in value["positions"]:
            chg = p["change_percent"]
            chg_color = "green" if chg >= 0 else "red"
            table.add_row(
                p["symbol"], str(p["quantity"]), f"${p['price']:.2f}",
                f"${p['value']:,.2f}", f"[{chg_color}]{chg:+.2f}%[/]",
            )
