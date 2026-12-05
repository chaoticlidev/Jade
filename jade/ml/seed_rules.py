"""Cold-start category rules used before a statistical model exists.

Rules are ordered from specific merchant names to generic terms so a known
merchant wins over a broad keyword such as MARKET or SHOP.
"""
from __future__ import annotations

import re
from typing import Any

SEED_RULES: dict[str, str] = {
    "WHOLE FOODS": "Groceries",
    "TRADER JOES": "Groceries",
    "SAFEWAY": "Groceries",
    "KROGER": "Groceries",
    "COSTCO": "Groceries",
    "ALDI": "Groceries",
    "WALMART": "Groceries",
    "GROCERY": "Groceries",
    "SUPERMARKET": "Groceries",
    "MARKET": "Groceries",
    "FRESH": "Groceries",
    "STARBUCKS": "Dining",
    "MCDONALD": "Dining",
    "CHIPOTLE": "Dining",
    "RESTAURANT": "Dining",
    "CAFE": "Dining",
    "COFFEE": "Dining",
    "PIZZA": "Dining",
    "SUSHI": "Dining",
    "DINNER": "Dining",
    "LUNCH": "Dining",
    "BREAKFAST": "Dining",
    "TAVERN": "Dining",
    "UBER": "Transport",
    "LYFT": "Transport",
    "TAXI": "Transport",
    "TRANSIT": "Transport",
    "SUBWAY": "Transport",
    "METRO": "Transport",
    "PARKING": "Transport",
    "TOLL": "Transport",
    "GAS STATION": "Fuel",
    "SHELL": "Fuel",
    "EXXON": "Fuel",
    "CHEVRON": "Fuel",
    "FUEL": "Fuel",
    "COMCAST": "Utilities",
    "VERIZON": "Utilities",
    "ELECTRIC": "Utilities",
    "WATER BILL": "Utilities",
    "INTERNET": "Utilities",
    "PHONE": "Utilities",
    "UTILITY": "Utilities",
    "NETFLIX": "Entertainment",
    "SPOTIFY": "Entertainment",
    "CINEMA": "Entertainment",
    "MOVIE": "Entertainment",
    "THEATER": "Entertainment",
    "STEAM": "Entertainment",
    "DISNEY": "Entertainment",
    "AMAZON": "Shopping",
    "TARGET": "Shopping",
    "CLOTHING": "Shopping",
    "MALL": "Shopping",
    "EBAY": "Shopping",
    "STORE": "Shopping",
    "PHARMACY": "Health",
    "DOCTOR": "Health",
    "CLINIC": "Health",
    "DENTIST": "Health",
    "HOSPITAL": "Health",
    "MEDICAL": "Health",
    "GYM": "Health",
    "MORTGAGE": "Housing",
    "RENT": "Housing",
    "TUITION": "Education",
    "BOOKSTORE": "Education",
    "SUBSCRIPTION": "Subscriptions",
    "MEMBERSHIP": "Subscriptions",
    "AIRLINE": "Travel",
    "FLIGHT": "Travel",
    "HOTEL": "Travel",
    "AIRBNB": "Travel",
    "SALARY": "Income",
    "PAYROLL": "Income",
    "DEPOSIT": "Income",
    "REFUND": "Income",
}


def _matches(keyword: str, text: str) -> bool:
    if len(keyword) <= 3:
        return re.search(rf"\b{re.escape(keyword)}\b", text) is not None
    return keyword in text


def categorize_by_seed(description: str) -> tuple[str | None, float]:
    """Return the first matching category and its confidence, or (None, 0.0)."""
    text = (description or "").upper()
    for keyword, category in SEED_RULES.items():
        if _matches(keyword, text):
            return category, 1.0
    return None, 0.0


def seed_categories() -> list[str]:
    """Return the distinct categories represented in the seed rules."""
    return sorted(set(SEED_RULES.values()))


def seed_rule_count() -> int:
    return len(SEED_RULES)


def as_dict() -> dict[str, Any]:
    """Return a serializable snapshot for CLI status output."""
    return dict(SEED_RULES)
