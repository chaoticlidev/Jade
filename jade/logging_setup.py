"""Structured logging with a SQLite sink.

Security-sensitive events (key resolution, encryption, migration) are written
as structured rows so they can be queried later. The logger never raises into
the calling code: a logging failure must not break a financial operation.
"""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import structlog

DEFAULT_LOG_DB = "~/.jade/logs.sqlite"


class SQLiteSink:
    """structlog processor that writes each event into a SQLite table."""

    def __init__(self, db_path: str | Path | None = None, table: str = "logs"):
        self.db_path = Path(
            os.path.expanduser(os.path.expandvars(str(db_path or DEFAULT_LOG_DB)))
        )
        self.table = table
        self._lock = threading.Lock()
        self._connection: sqlite3.Connection | None = None
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_table()

    def _connect(self) -> sqlite3.Connection:
        if self._connection is None:
            self._connection = sqlite3.connect(
                str(self.db_path), check_same_thread=False, timeout=5
            )
        return self._connection

    def _ensure_table(self) -> None:
        conn = self._connect()
        with self._lock:
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.table} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    level TEXT NOT NULL,
                    event TEXT NOT NULL,
                    logger TEXT,
                    context TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def write(
        self,
        level: str,
        event: str,
        logger: str,
        context: dict[str, Any],
        timestamp: str | None = None,
    ) -> None:
        """Insert one structured log row."""
        row = (
            timestamp or datetime.now(timezone.utc).isoformat(),
            str(level).upper(),
            str(event),
            str(logger),
            json.dumps(context, default=str, sort_keys=True),
        )
        with self._lock:
            conn = self._connect()
            conn.execute(
                f"INSERT INTO {self.table} (timestamp, level, event, logger, context) "
                "VALUES (?, ?, ?, ?, ?)",
                row,
            )
            conn.commit()

    def __call__(self, logger, method_name: str, event_dict: dict[str, Any]):
        data = dict(event_dict)
        level = str(data.pop("level", method_name.upper()))
        timestamp = str(data.pop("timestamp", ""))
        event = str(data.pop("event", ""))
        logger_name = str(data.pop("logger", getattr(logger, "name", "") or ""))
        try:
            self.write(level, event, logger_name, data, timestamp or None)
        except Exception:  # noqa: BLE001 - logging must never break the caller
            pass
        return event_dict

    def close(self) -> None:
        with self._lock:
            if self._connection is not None:
                self._connection.close()
                self._connection = None


def configure_logging(
    db_path: str | Path | None = None, level: int = logging.INFO
) -> SQLiteSink:
    """Configure structlog globally and return the sink for cleanup/tests."""
    sink = SQLiteSink(db_path)
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.UnicodeDecoder(),
            sink,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(file=open(os.devnull, "w", encoding="utf-8")),
        cache_logger_on_first_use=False,
    )
    return sink


def get_logger(name: str = "jade"):
    """Return a structlog bound logger, configured on demand when needed."""
    return structlog.get_logger(name)


def read_logs(db_path: str | Path, limit: int = 100) -> list[dict[str, Any]]:
    """Read recent structured log rows for inspection."""
    path = Path(os.path.expanduser(os.path.expandvars(str(db_path))))
    if not path.exists():
        return []
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT timestamp, level, event, logger, context FROM logs "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [
            {
                **dict(row),
                "context": json.loads(row["context"]),
            }
            for row in rows
        ]
    finally:
        conn.close()
