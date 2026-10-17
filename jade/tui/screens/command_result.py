"""Command result screen for the Jade TUI — shows full output in a scrollable panel."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Label, Static


class CommandResultScreen(ModalScreen[str]):
    """A modal screen that displays the full result of a command."""

    CSS = """
    CommandResultScreen {
        align: center middle;
    }

    #result-container {
        width: 90%;
        max-width: 100;
        max-height: 80%;
        border: solid $primary;
        background: $panel;
        padding: 1 2;
    }

    #result-title {
        text-style: bold;
        color: $primary;
        width: 100%;
        margin-bottom: 1;
    }

    #result-output {
        width: 100%;
        height: auto;
        min-height: 3;
    }
    """

    BINDINGS = [
        ("escape", "dismiss", "Close"),
        ("enter", "dismiss", "Close"),
        ("q", "dismiss", "Close"),
    ]

    def __init__(self, title: str, output: str) -> None:
        super().__init__()
        self._title = title
        self._output = output

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="result-container"):
            yield Static(self._title, id="result-title")
            yield Static(self._output, id="result-output")
            
