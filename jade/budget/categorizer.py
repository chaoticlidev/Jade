"""Smart expense categorization (rules + optional Ollama)."""
from __future__ import annotations

from .tracker import BudgetTracker


class Categorizer:
    # Simple keyword rules; Ollama is used as a fallback when installed.
    RULES = {
        "Food": ["restaurant", "cafe", "grocery", "coffee", "food", "pizza", "sushi"],
        "Transport": ["uber", "lyft", "gas", "fuel", "transit", "parking"],
        "Utilities": ["electric", "water", "internet", "phone", "utility"],
        "Entertainment": ["netflix", "spotify", "cinema", "movie", "game"],
        "Shopping": ["amazon", "store", "shop", "clothing"],
        "Health": ["pharmacy", "doctor", "clinic", "gym", "medical"],
    }

    def __init__(self, tracker: BudgetTracker, ollama=None):
        self.tracker = tracker
        self.ollama = ollama

    def categorize(self, description: str) -> str:
        text = description.lower()
        for category, keywords in self.RULES.items():
            if any(k in text for k in keywords):
                return category
        if self.ollama is not None:
            try:
                suggestion = self.ollama.classify(description)
                if suggestion:
                    return suggestion
            except Exception:  # noqa: BLE001
                pass
        return self.tracker.default_category
