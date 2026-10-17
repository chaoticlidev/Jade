"""Financial goal tracking."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass
class Goal:
    name: str
    target: float
    current: float = 0.0


class GoalTracker:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS goals (
                name TEXT PRIMARY KEY,
                target REAL NOT NULL,
                current REAL DEFAULT 0
            )
            """
        )
        self.conn.commit()

    def set(self, name: str, target: float, current: float = 0.0) -> None:
        self.conn.execute(
            "INSERT INTO goals (name, target, current) VALUES (?, ?, ?) "
            "ON CONFLICT(name) DO UPDATE SET target=excluded.target, current=excluded.current",
            (name, target, current),
        )
        self.conn.commit()

    def update(self, name: str, current: float) -> None:
        self.conn.execute("UPDATE goals SET current=? WHERE name=?", (current, name))
        self.conn.commit()

    def list_goals(self) -> list[Goal]:
        cur = self.conn.execute("SELECT name, target, current FROM goals")
        return [Goal(*row) for row in cur.fetchall()]
