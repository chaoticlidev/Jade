"""Custom sparkline widget for the TUI."""
from __future__ import annotations

from textual.widget import Widget


class Sparkline(Widget):
    """Render a tiny inline bar representation of a series."""

    def __init__(self, data: list[float], **kwargs):
        super().__init__(**kwargs)
        self.data = data

    def render(self) -> str:
        if not self.data:
            return "[dim]no data[/]"
        lo, hi = min(self.data), max(self.data)
        span = (hi - lo) or 1
        bars = "▁▂▃▄▅▆▇█"
        out = ""
        for v in self.data:
            idx = int(((v - lo) / span) * (len(bars) - 1))
            out += bars[idx]
        return out
