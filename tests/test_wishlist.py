"""Tests for wishlist tracking."""
from __future__ import annotations

from jade.wishlist import WishlistTracker


def test_create_add_view(conn):
    tracker = WishlistTracker(conn)
    tracker.create("birthday")
    tracker.add("birthday", "Keyboard", price=120.0, url="https://discord.com/item")
    items = tracker.view("birthday")
    assert len(items) == 1
    assert items[0].item == "Keyboard"
    assert items[0].price == 120.0
    assert items[0].status == "wanted"
    assert tracker.lists() == ["birthday"]


def test_add_duplicate_is_ignored(conn):
    tracker = WishlistTracker(conn)
    tracker.add("home", "Lamp", 20.0)
    tracker.add("home", "Lamp", 25.0)
    assert len(tracker.view("home")) == 1
    assert tracker.view("home")[0].price == 20.0


def test_buy_marks_item(conn):
    tracker = WishlistTracker(conn)
    tracker.add("home", "Lamp", 20.0)
    assert tracker.buy("home", "Lamp") is True
    assert tracker.view("home")[0].status == "bought"
    assert tracker.buy("home", "Lamp") is False


def test_view_all_and_empty(conn):
    tracker = WishlistTracker(conn)
    assert tracker.view() == []
    tracker.add("home", "Lamp", 20.0)
    tracker.add("gifts", "Book", 15.0)
    assert {item.list_name for item in tracker.view()} == {"home", "gifts"}


def test_import_items(conn, tmp_path):
    from jade.data.importers import import_wishlist_csv

    path = tmp_path / "wish.csv"
    path.write_text("item,price\nLamp,20\nChair,75\n", encoding="utf-8")
    count = import_wishlist_csv(conn, str(path), "home")
    assert count == 2
    assert len(WishlistTracker(conn).view("home")) == 2
