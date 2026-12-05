"""Assistant screen with a single-exchange view."""
from __future__ import annotations

from typing import TYPE_CHECKING

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Input, Label

from ...ai.assistant import Assistant

if TYPE_CHECKING:
    from ..app import JadeTUI

HELP_TEXT = (
    "Ask a question about your money. Tools are read-only. "
    "Destructive requests are blocked. Press esc to return."
)


class AssistantScreen(Screen):
    """Show one question and answer at a time, with the prompt at the bottom."""

    CSS = """
    #assistant_title { color: $primary; text-style: bold; padding: 1 0 0 1; }
    #assistant_status { color: $secondary; padding: 0 1 1 1; }
    #assistant_exchange {
        height: auto;
        max-height: 80%;
        overflow-y: auto;
        padding: 1;
        border: solid $secondary;
    }
    #assistant_question { color: $accent; text-style: bold; }
    #assistant_answer { color: $foreground; padding: 1 0; }
    #assistant_input { dock: bottom; height: 3; margin: 0 1 1 1; }
    """
    BINDINGS = [
        Binding("question_mark", "show_help", "Help"),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self):
        super().__init__()
        self._assistant: Assistant | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical():
            yield Label("Jade Assistant", id="assistant_title")
            yield Label("", id="assistant_status")
            with Vertical(id="assistant_exchange"):
                yield Label("", id="assistant_question")
                yield Label("", id="assistant_answer")
            yield Input(placeholder="Ask about your finances...", id="assistant_input")
        yield Footer()

    def on_mount(self) -> None:
        app: JadeTUI = self.app  # type: ignore[assignment]
        chain = getattr(app.cfg, "model_chain", None)
        self._assistant = Assistant(conn=app.conn, chain=chain)
        self.query_one("#assistant_status", Label).update(
            f"Status: {self._assistant.status()['label']}"
        )
        self.query_one("#assistant_input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "assistant_input":
            return
        event.stop()
        question = event.value.strip()
        if not question or self._assistant is None:
            return
        result = self._assistant.ask(question)
        self.query_one("#assistant_question", Label).update(f"You: {result.question}")
        self.query_one("#assistant_answer", Label).update(result.text)
        self.query_one("#assistant_status", Label).update(
            f"Status: {result.availability_label}"
        )
        event.input.value = ""

    def action_show_help(self) -> None:
        self.query_one("#assistant_question", Label).update("Help")
        self.query_one("#assistant_answer", Label).update(HELP_TEXT)

    def action_back(self) -> None:
        self.app.action_switch_dashboard()
