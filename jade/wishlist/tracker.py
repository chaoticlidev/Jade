"""Named wishlists with wanted and purchased items."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class WishlistItem:
    id: int
    list_name: str
    item: str
    price: float
    category: str
    url: str
    status: str


class WishlistTracker:
    """Manage wishlists stored in the ``wishlists`` table."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(self, name: str) -> None:
        if not name.strip():
            raise ValueError("Wishlist name may not be empty.")

    def add(
        self,
        name: str,
        item: str,
        price: float = 0.0,
        url: str = "",
        category: str = "Uncategorized",
    ) -> int:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO wishlists (list_name, item, price, category, url) "
            "VALUES (?, ?, ?, ?, ?)",
            (name, item, float(price), category or "Uncategorized", url),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def view(self, name: str | None = None) -> list[WishlistItem]:
        columns = (
            "id, list_name, item, price, COALESCE(category, 'Uncategorized'), "
            "COALESCE(url, ''), status"
        )
        if name:
            cur = self.conn.execute(
                f"SELECT {columns} FROM wishlists WHERE list_name = ? ORDER BY id",
                (name,),
            )
        else:
            cur = self.conn.execute(
                f"SELECT {columns} FROM wishlists ORDER BY list_name, id"
            )
        return [
            WishlistItem(
                id=int(row[0]),
                list_name=str(row[1]),
                item=str(row[2]),
                price=float(row[3] or 0.0),
                category=str(row[4] or "Uncategorized"),
                url=str(row[5] or ""),
                status=str(row[6]),
            )
            for row in cur.fetchall()
        ]

    def buy(self, name: str, item: str) -> bool:
        cur = self.conn.execute(
            "UPDATE wishlists SET status='bought' WHERE list_name=? AND item=? AND status='wanted'",
            (name, item),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def set_bought(self, item_id: int, bought: bool) -> bool:
        status = "bought" if bought else "wanted"
        cur = self.conn.execute(
            "UPDATE wishlists SET status=? WHERE id=?", (status, item_id)
        )
        self.conn.commit()
        return cur.rowcount > 0

    def update(
        self,
        item_id: int,
        name: str,
        item: str,
        price: float,
        category: str,
        url: str,
    ) -> bool:
        cur = self.conn.execute(
            "UPDATE wishlists SET list_name=?, item=?, price=?, category=?, url=? WHERE id=?",
            (name, item, float(price), category or "Uncategorized", url, item_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def delete(self, item_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM wishlists WHERE id=?", (item_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def lists(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT list_name FROM wishlists ORDER BY list_name"
        ).fetchall()
        return [str(row[0]) for row in rows]
