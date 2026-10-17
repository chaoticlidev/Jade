"""Portfolio screen for the Jade TUI."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Header, Footer, Label

from ...portfolio import PortfolioStore


class PortfolioScreen(Screen):
    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical():
            yield Label("📊 Portfolio", id="title")
            yield DataTable(id="table")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#table", DataTable)
        table.add_columns("Symbol", "Qty", "Cost", "Price", "Value", "Gain/Loss")
        self.refresh_data()

    def refresh_data(self) -> None:
        store: PortfolioStore = self.app.store  # type: ignore[attr-defined]
        table = self.query_one("#table", DataTable)
        table.clear()
        for p in store.value()["positions"]:
            gl = p["gain_loss"]
            gl_color = "green" if gl >= 0 else "red"
            table.add_row(
                p["symbol"], str(p["quantity"]), f"${p['cost_basis']:.2f}",
                f"${p['price']:.2f}", f"${p['value']:,.2f}",
                f"[{gl_color}]${gl:,.2f}[/]",
            )
