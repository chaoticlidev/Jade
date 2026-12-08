"""Cold-start and learned categorization of transaction descriptions."""
from __future__ import annotations

import pickle
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .seed_rules import categorize_by_seed, seed_rule_count


@dataclass(frozen=True)
class CategorizationResult:
    category: str
    confidence: float
    source: str  # "model", "seed", or "default"


def _models_dir() -> Path:
    return Path.home() / ".jade" / "models"


def _require_sklearn():
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.naive_bayes import MultinomialNB
    except ImportError as exc:  # pragma: no cover - scikit-learn is a core dependency
        raise ImportError(
            "Categorizer training requires scikit-learn. Run 'pip install -e .' "
            "in the active interpreter; scikit-learn is a core dependency."
        ) from exc
    return TfidfVectorizer, MultinomialNB


class ExpenseCategorizer:
    """Categorize expenses with Naive Bayes once enough labels exist.

    Before training, and whenever model confidence is below 0.6, the seed
    rules decide. Labels are the ``category`` values already stored on expense
    transactions.
    """

    MIN_TRAIN_ROWS = 20
    RETRAIN_AFTER = 50
    CONFIDENCE_THRESHOLD = 0.6
    DEFAULT_CATEGORY = "Uncategorized"
    MODEL_FILENAME = "expense_categorizer.pkl"

    def __init__(
        self,
        conn: sqlite3.Connection | None = None,
        model_path: str | Path | None = None,
        default_category: str | None = None,
        allow_external: bool = False,
    ):
        self.conn = conn
        self.default_category = default_category or self.DEFAULT_CATEGORY
        self._explicit_path = model_path is not None
        self._allow_external = allow_external
        self.model_path = (
            Path(model_path) if self._explicit_path else _models_dir() / self.MODEL_FILENAME
        )
        self._model: Any = None
        self._vectorizer: Any = None
        self._trained_rows = 0
        self._load()

    # -- persistence --------------------------------------------------------

    def _validate_path(self) -> None:
        root = _models_dir().resolve()
        resolved = self.model_path.resolve()
        if not resolved.is_relative_to(root):
            raise PermissionError(
                "Refusing to load model from outside ~/.jade/models/"
            )

    def _load(self) -> None:
        if not self.model_path.exists():
            return
        if not self._allow_external:
            self._validate_path()
        try:
            with open(self.model_path, "rb") as fh:
                state = pickle.load(fh)
            self._model = state["model"]
            self._vectorizer = state["vectorizer"]
            self._trained_rows = int(state.get("trained_rows", 0))
        except Exception:  # noqa: BLE001 - a corrupt model is simply ignored
            self._model = None
            self._vectorizer = None
            self._trained_rows = 0

    def save(self) -> None:
        if self._model is None:
            return
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.model_path, "wb") as fh:
            pickle.dump(
                {
                    "model": self._model,
                    "vectorizer": self._vectorizer,
                    "trained_rows": self._trained_rows,
                },
                fh,
            )

    # -- training -----------------------------------------------------------

    def _labeled_rows(self, conn: sqlite3.Connection) -> list[tuple[str, str]]:
        cur = conn.execute(
            "SELECT description, category FROM transactions "
            "WHERE type='expense' AND description IS NOT NULL "
            "AND TRIM(description) != '' AND category IS NOT NULL "
            "AND category != 'Uncategorized'"
        )
        return [(str(row[0]), str(row[1])) for row in cur.fetchall()]

    @property
    def is_trained(self) -> bool:
        return self._model is not None

    @property
    def trained_rows(self) -> int:
        return self._trained_rows

    def should_retrain(self, conn: sqlite3.Connection | None = None) -> bool:
        connection = conn or self.conn
        if connection is None or not self.is_trained:
            return False
        return len(self._labeled_rows(connection)) - self._trained_rows >= self.RETRAIN_AFTER

    def train(
        self, conn: sqlite3.Connection | None = None, force: bool = False
    ) -> dict[str, Any]:
        """Fit the model on labeled expenses, if enough labels exist.

        ``force=True`` bypasses the ``MIN_TRAIN_ROWS`` floor (the CLI retrain
        command passes it, so an explicit retrain always fits when it can).
        A forced fit still needs at least 2 rows spanning at least 2
        categories, which is the minimum MultinomialNB can learn a boundary
        from.
        """
        connection = conn or self.conn
        if connection is None:
            return {"error": "A database connection is required for training."}
        rows = self._labeled_rows(connection)
        if not force and len(rows) < self.MIN_TRAIN_ROWS:
            return {
                "error": f"Not enough labeled expenses (need >= {self.MIN_TRAIN_ROWS}).",
                "samples": len(rows),
            }
        if force and (len(rows) < 2 or len({category for _, category in rows}) < 2):
            return {
                "error": (
                    "Not enough labeled expenses to force training "
                    "(need >= 2 rows across >= 2 categories)."
                ),
                "samples": len(rows),
            }
        TfidfVectorizer, MultinomialNB = _require_sklearn()
        vectorizer = TfidfVectorizer(lowercase=True, ngram_range=(1, 2))
        features = vectorizer.fit_transform([description for description, _ in rows])
        labels = [category for _, category in rows]
        model = MultinomialNB(alpha=0.5)
        model.fit(features, labels)

        self._vectorizer = vectorizer
        self._model = model
        self._trained_rows = len(rows)
        self.save()
        return {
            "trained": True,
            "samples": len(rows),
            "categories": sorted(set(labels)),
            "model_path": str(self.model_path),
            "forced": force,
        }

    # -- inference ----------------------------------------------------------

    def categorize(self, description: str) -> CategorizationResult:
        seed_category, seed_confidence = categorize_by_seed(description)
        if self._model is None or self._vectorizer is None:
            return self._fallback(description, seed_category, seed_confidence)

        if self.should_retrain():
            try:
                self.train(force=True)
            except Exception:  # noqa: BLE001 - retrain must not break inference
                pass

        try:
            features = self._vectorizer.transform([description or ""])
            probabilities = self._model.predict_proba(features)[0]
            best = int(probabilities.argmax())
            confidence = float(probabilities[best])
            predicted = str(self._model.classes_[best])
        except Exception:  # noqa: BLE001 - fall back when the model cannot score
            return self._fallback(description, seed_category, seed_confidence)

        if confidence < self.CONFIDENCE_THRESHOLD:
            return self._fallback(description, seed_category, seed_confidence)
        return CategorizationResult(predicted, confidence, "model")

    def _fallback(
        self, description: str, seed_category: str | None, seed_confidence: float
    ) -> CategorizationResult:
        if seed_category:
            return CategorizationResult(seed_category, seed_confidence, "seed")
        return CategorizationResult(self.default_category, 0.0, "default")

    def status(self) -> dict[str, Any]:
        available = len(self._labeled_rows(self.conn)) if self.conn is not None else 0
        return {
            "trained": self.is_trained,
            "trained_rows": self._trained_rows,
            "available_labels": available,
            "needs_retrain": self.should_retrain(),
            "confidence_threshold": self.CONFIDENCE_THRESHOLD,
            "seed_rules": seed_rule_count(),
            "model_path": str(self.model_path),
        }
