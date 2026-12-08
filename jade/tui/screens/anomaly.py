"""Transaction anomaly screen for the Jade TUI."""
from __future__ import annotations

from typing import TYPE_CHECKING

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Input, Label

from ...ml import TransactionAnomalyDetector

if TYPE_CHECKING:
    from ..app import JadeTUI

HELP_TEXT = (
    "Enter an amount and optional category, separated by a comma, to check it "
    "against a trained Isolation Forest. Press esc to return."
)


class AnomalyScreen(Screen):
    """Show Isolation Forest training state and one detection result."""

    CSS = """
    #anomaly_title { color: $primary; text-style: bold; padding: 1 0 0 1; }
    #anomaly_status { color: $secondary; padding: 0 1 1 1; }
    #anomaly_exchange { height: auto; padding: 1; border: solid $secondary; }
    #anomaly_result { color: $foreground; padding: 1 0; }
    #anomaly_input { dock: bottom; height: 3; margin: 0 1 1 1; }
    """
    BINDINGS = [
        Binding("question_mark", "show_help", "Help"),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self):
        super().__init__()
        self._detector: TransactionAnomalyDetector | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical():
            yield Label("Transaction Anomaly", id="anomaly_title")
            yield Label("Loading...", id="anomaly_status")
            with Vertical(id="anomaly_exchange"):
                yield Label("", id="anomaly_result")
            yield Input(
                placeholder="amount, category (e.g. 500, Groceries)",
                id="anomaly_input",
            )
        yield Footer()

    def on_mount(self) -> None:
        app: JadeTUI = self.app  # type: ignore[assignment]
        self._detector = TransactionAnomalyDetector()
        status = self.query_one("#anomaly_status", Label)
        if not self._detector.is_trained:
            try:
                result = self._detector.train(app.conn)
                if "error" in result:
                    status.update("Not trained: " + result["error"])
                else:
                    status.update(
                        f"Trained on {result['samples']} transactions"
                    )
            except ImportError:
                status.update("Not available: install scikit-learn (pip install -e .)")
        else:
            status.update("Isolation Forest trained")

        self.query_one("#anomaly_input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "anomaly_input":
            return
        event.stop()
        if self._detector is None or not self._detector.is_trained:
            self.query_one("#anomaly_result", Label).update("Train the detector first")
            return
        parts = [part.strip() for part in event.value.split(",")]
        try:
            amount = float(parts[0])
        except (ValueError, IndexError):
            self.query_one("#anomaly_result", Label).update("Enter a valid amount")
            return
        category = parts[1] if len(parts) > 1 and parts[1] else "Uncategorized"
        result = self._detector.detect_anomaly(amount, category)
        verdict = "Anomaly" if result["anomaly"] else "Normal"
        self.query_one("#anomaly_result", Label).update(
            f"{verdict} (score {result['score']})"
        )
        event.input.value = ""

    def action_show_help(self) -> None:
        self.query_one("#anomaly_result", Label).update(HELP_TEXT)

    def action_back(self) -> None:
        self.app.action_switch_dashboard()
