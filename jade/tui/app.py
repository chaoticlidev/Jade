"""Main Textual application for Jade."""
from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header, Input

from ..cli import build_context, handle_input
from .screens import (
    AnomalyScreen,
    AssistantScreen,
    BudgetScreen,
    DashboardScreen,
    PortfolioScreen,
    SettingsScreen,
)
from .screens.command_result import CommandResultScreen


class JadeTUI(App):
    CSS = """
    $primary: #7FA98C;
    $secondary: #5E7E68;
    $accent: #8FB89C;
    $warning: #C9A86A;
    $error: #C27A7A;
    $success: #7FA98C;
    $foreground: #EAF1EA;
    $background: #1B2A20;
    $surface: #243329;
    $panel: #2C3B30;

    Screen { background: $background; color: $foreground; }
    Header { background: $surface; color: $primary; dock: top; }
    Footer { background: $surface; color: $secondary; dock: bottom; }
    #title { text-style: bold; color: $primary; width: 100%; content-align: center top; padding: 1 0; }
    #total { color: $foreground; width: 100%; padding: 0 1; }
    .section-label { color: $primary; text-style: bold; padding: 1 0 0 1; }
    #spending_total { color: $foreground; width: 100%; padding: 0 1; }
    DataTable { background: $panel; color: $foreground; border: solid $secondary; width: 100%; }
    DataTable > .datatable--header { background: $surface; color: $primary; text-style: bold; }
    DataTable > .datatable--cursor { background: $secondary; color: $foreground; }
    Label { color: $foreground; }
    Switch { color: $primary; }
    Button { background: $secondary; color: $foreground; border: solid $primary; }
    Button:hover { background: $primary; }
    Input { background: $panel; color: $foreground; border: solid $secondary; }
    Input:focus { border: solid $primary; }
    #command_input { dock: bottom; height: 3; margin: 0 1 1 1; }
    #alerts_label { color: $primary; text-style: bold; padding: 1 0; }
    #channels_label { color: $secondary; }
    """
    BINDINGS = [
        Binding("d", "switch_dashboard", "Dashboard"),
        Binding("p", "switch_portfolio", "Portfolio"),
        Binding("b", "switch_budget", "Budget"),
        Binding("s", "switch_settings", "Settings"),
        Binding("a", "switch_assistant", "Assistant"),
        Binding("n", "switch_anomaly", "Anomaly"),
        Binding("q", "quit", "Quit"),
        Binding("slash", "focus_command", "Command", show=True),
    ]

    def __init__(self):
        super().__init__()
        self.conn, self.store, self.provider, self.cfg = build_context()

    def compose(self) -> ComposeResult:
        yield Header()
        yield Footer()

    def on_mount(self) -> None:
        self.push_screen(DashboardScreen())

    def action_switch_dashboard(self) -> None:
        self.switch_screen(DashboardScreen())

    def action_switch_portfolio(self) -> None:
        self.switch_screen(PortfolioScreen())

    def action_switch_budget(self) -> None:
        self.switch_screen(BudgetScreen())

    def action_switch_settings(self) -> None:
        self.switch_screen(SettingsScreen())

    def action_switch_assistant(self) -> None:
        self.switch_screen(AssistantScreen())

    def action_switch_anomaly(self) -> None:
        self.switch_screen(AnomalyScreen())

    def action_focus_command(self) -> None:
        self.query_one("#command_input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text:
            return
        result = handle_input(text, self.store, self.provider)
        self.push_screen(CommandResultScreen(title=f"Jade - {text}", output=result))
        event.input.value = ""


def run() -> None:
    JadeTUI().run()