"""Background price-checking scheduler for alerts."""
from __future__ import annotations

import sqlite3
import time
from datetime import datetime
from threading import Thread

from .channels import dispatch
from .rules import AlertRules


class AlertScheduler:
    def __init__(
        self,
        conn: sqlite3.Connection,
        provider,
        interval_minutes: int = 15,
        telegram_token: str = "",
        telegram_chat_id: str = "",
    ):
        self.conn = conn
        self.provider = provider
        self.interval = interval_minutes * 60
        self.telegram_token = telegram_token
        self.telegram_chat_id = telegram_chat_id
        self._thread: Thread | None = None
        self._running = False

    def _tick(self) -> None:
        rules = AlertRules(self.conn)
        cur = self.conn.execute("SELECT DISTINCT symbol FROM alerts")
        for (symbol,) in cur.fetchall():
            try:
                quote = self.provider.get_quote(symbol)
            except Exception:  # noqa: BLE001
                continue
            for rule in rules.evaluate(quote):
                msg = (
                    f"Alert {rule['condition']} {rule['threshold']} on {symbol}: "
                    f"${quote.get('price', 0):.2f}"
                )
                dispatch(
                    rule["channel"],
                    msg,
                    token=self.telegram_token,
                    chat_id=self.telegram_chat_id,
                )
                rules.mark_triggered(rule["id"])

    def _loop(self) -> None:
        while self._running:
            self._tick()
            time.sleep(self.interval)

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False

    def run_once(self) -> None:
        self._tick()
