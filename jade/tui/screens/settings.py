"""Settings screen for the Jade TUI."""
from __future__ import annotations

import os
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Header, Footer, Label, Button, Switch

from ...config import JadeConfig

try:
    import tomllib as _toml_load  # Python 3.11+
except ModuleNotFoundError:
    import tomli as _toml_load  # type: ignore

try:
    import tomli_w as _toml_dump
except ModuleNotFoundError:
    _toml_dump = None  # type: ignore


def _toml_value(v) -> str:
    """Format a Python value as a TOML value string (fallback serializer)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return f'"{v}"'
    if isinstance(v, list):
        inner = ", ".join(_toml_value(item) for item in v)
        return f"[{inner}]"
    return str(v)


class SettingsScreen(Screen):
    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical():
            yield Label("⚙️ Settings", id="title")
            yield Label("", id="info")
            yield Label("🔔 Alerts", id="alerts_label")
            yield Switch(value=False, id="alerts_toggle")
            yield Label("", id="alerts_status")
            yield Label("", id="channels_label")
        yield Footer()

    def on_mount(self) -> None:
        cfg = JadeConfig.load()
        self.query_one("#info", Label).update(
            f"DB: {cfg.resolved_db_path()}\n"
            f"Primary provider: {cfg.primary_provider}\n"
            f"Base currency: {cfg.base_currency}"
        )
        toggle = self.query_one("#alerts_toggle", Switch)
        toggle.value = cfg.alerts_enabled
        self._update_alerts_status(cfg.alerts_enabled, cfg.alert_channels)

    def _update_alerts_status(self, enabled: bool, channels: list[str]) -> None:
        status = "ENABLED" if enabled else "DISABLED"
        color = "green" if enabled else "red"
        self.query_one("#alerts_status", Label).update(
            f"Status: [{color}]{status}[/]"
        )
        self.query_one("#channels_label", Label).update(
            f"Channels: {', '.join(channels) if channels else 'none'}"
        )

    def _persist_alerts_enabled(self, enabled: bool) -> None:
        """Persist the ``alerts.enabled`` toggle using proper TOML parse+write.

        Instead of fragile line-based string matching (which could overwrite
        the wrong ``enabled`` key in another section), we parse the full TOML,
        update only ``data["alerts"]["enabled"]``, and serialize the result.
        """
        cfg_path = Path.home() / ".jade" / "config.toml"
        cfg_path.parent.mkdir(parents=True, exist_ok=True)

        # Read existing config or start empty
        data: dict = {}
        if cfg_path.exists():
            with open(cfg_path, "rb") as fh:
                data = _toml_load.load(fh)

        # Update the [alerts] section safely — keyed by section, not line scan
        if "alerts" not in data:
            data["alerts"] = {}
        data["alerts"]["enabled"] = enabled

        # Write back with tomli_w if available, else use a minimal fallback
        if _toml_dump is not None:
            cfg_path.write_text(_toml_dump.dumps(data), encoding="utf-8")
        else:
            lines: list[str] = []
            for key, val in data.items():
                if isinstance(val, dict):
                    lines.append(f"[{key}]")
                    for k, v in val.items():
                        lines.append(f"{k} = {_toml_value(v)}")
                    lines.append("")
                else:
                    lines.append(f"{key} = {_toml_value(val)}")
            cfg_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def on_switch_changed(self, event) -> None:
        """Handle the alerts toggle switch."""
        if event.switch.id == "alerts_toggle":
            enabled = event.value
            self._persist_alerts_enabled(enabled)

            cfg = JadeConfig.load()
            self._update_alerts_status(enabled, cfg.alert_channels)
