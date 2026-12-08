"""Isolation Forest anomaly detection over historical transactions."""
from __future__ import annotations

import math
import pickle
import re
import sqlite3
from datetime import date as Date
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

MIN_SAMPLES = 10


def category_slug(category: str) -> str:
    """Turn a category label into a safe one-hot feature name."""
    slug = re.sub(r"[^a-z0-9]+", "_", (category or "").lower()).strip("_")
    return slug or "uncategorized"


def _models_dir() -> Path:
    return Path.home() / ".jade" / "models"


class TransactionAnomalyDetector:
    """Detect unusual expenses using one year of prior transactions."""

    MODEL_FILENAME = "transaction_anomaly.pkl"

    def __init__(
        self,
        model_path: str | Path | None = None,
        contamination: float = 0.1,
        now: datetime | None = None,
        allow_external: bool = False,
    ):
        self._explicit_path = model_path is not None
        self._allow_external = allow_external
        self.model_path = (
            Path(model_path) if self._explicit_path else _models_dir() / self.MODEL_FILENAME
        )
        self.contamination = contamination
        self._now = now or datetime.now
        self._model: Any = None
        self._categories: list[str] = []
        self._feature_names: list[str] = []
        self._amount_ceiling: float | None = None
        self._load()

    # -- persistence --------------------------------------------------------

    def _validate_path(self) -> None:
        root = _models_dir().resolve()
        if not self.model_path.resolve().is_relative_to(root):
            raise PermissionError("Refusing to load model from outside ~/.jade/models/")

    def _load(self) -> None:
        if not self.model_path.exists():
            return
        if not self._allow_external:
            self._validate_path()
        try:
            with open(self.model_path, "rb") as fh:
                state = pickle.load(fh)
            self._model = state["model"]
            self._categories = list(state.get("categories", []))
            self._feature_names = list(state.get("feature_names", []))
            ceiling = state.get("amount_ceiling")
            self._amount_ceiling = float(ceiling) if ceiling is not None else None
        except Exception:  # noqa: BLE001 - a corrupt model is simply ignored
            self._model = None
            self._categories = []
            self._feature_names = []
            self._amount_ceiling = None

    def save(self) -> None:
        if self._model is None:
            return
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.model_path, "wb") as fh:
            pickle.dump(
                {
                    "model": self._model,
                    "categories": self._categories,
                    "feature_names": self._feature_names,
                    "amount_ceiling": self._amount_ceiling,
                },
                fh,
            )

    @property
    def is_trained(self) -> bool:
        return self._model is not None

    @property
    def model(self):
        """The fitted estimator, exposed for feature-name inspection."""
        return self._model

    # -- features -----------------------------------------------------------

    @staticmethod
    def _parse_date(value: str | None) -> Date:
        if value:
            try:
                return Date.fromisoformat(str(value)[:10])
            except ValueError:
                pass
        return Date.today()

    def _feature_dict(
        self,
        amount: float,
        category: str,
        value_date: str | None,
        categories: list[str] | None = None,
    ) -> dict[str, float]:
        parsed = self._parse_date(value_date)
        features: dict[str, float] = {
            "amount": abs(float(amount)),
            "day_of_week": float(parsed.weekday()),
            "month": float(parsed.month),
        }
        for name in categories if categories is not None else self._categories:
            features[f"cat_{category_slug(name)}"] = 1.0 if name == category else 0.0
        return features

    def _matrix(self, features: list[dict[str, float]], names: list[str]):
        # A DataFrame gives the fitted estimator real feature names, so
        # feature_names_in_ is populated by scikit-learn itself.
        import pandas as pd

        return pd.DataFrame(
            [[row.get(name, 0.0) for name in names] for row in features], columns=names
        )

    # -- training and inference --------------------------------------------

    def train(
        self,
        conn: sqlite3.Connection,
        lookback_days: int = 365,
        contamination: float | None = None,
    ) -> dict[str, Any]:
        try:
            from sklearn.ensemble import IsolationForest
        except ImportError as exc:  # pragma: no cover - scikit-learn is a core dependency
            raise ImportError(
                "Transaction anomaly training requires scikit-learn. Run "
                "'pip install -e .' in the active interpreter; scikit-learn is "
                "a core dependency."
            ) from exc

        cutoff = (self._now() - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
        rows = conn.execute(
            "SELECT date, ABS(amount), COALESCE(category, 'Uncategorized') "
            "FROM transactions WHERE type='expense' AND date >= ?",
            (cutoff,),
        ).fetchall()
        clean = [
            (str(row[0]), float(row[1]), str(row[2]))
            for row in rows
            if row[1] is not None and math.isfinite(float(row[1])) and float(row[1]) > 0
        ]
        if len(clean) < MIN_SAMPLES:
            return {
                "error": f"Not enough transactions (need >= {MIN_SAMPLES}).",
                "samples": len(clean),
            }

        categories = sorted({category for _, _, category in clean})
        feature_rows = [
            self._feature_dict(amount, category, day, categories)
            for day, amount, category in clean
        ]
        names = sorted(feature_rows[0])
        matrix = self._matrix(feature_rows, names)

        rate = self.contamination if contamination is None else contamination
        model = IsolationForest(
            contamination=rate, random_state=42, n_estimators=100
        )
        model.fit(matrix)
        # feature_names_in_ now comes from the DataFrame columns. Inference
        # aligns one-hot columns by those names rather than dict order.

        self._model = model
        self._categories = categories
        self._feature_names = names
        # A simple amount ceiling keeps extreme charges anomalous even when
        # categorical features dominate the tree splits.
        self._amount_ceiling = max(amount for _, amount, _ in clean) * 3
        self.save()
        return {
            "trained": True,
            "samples": len(clean),
            "categories": categories,
            "contamination": rate,
            "feature_names": names,
            "amount_ceiling": round(self._amount_ceiling, 2),
            "lookback_days": lookback_days,
            "model_path": str(self.model_path),
        }

    def detect_anomaly(
        self, amount: float, category: str = "Uncategorized", value_date: str | None = None
    ) -> dict[str, Any]:
        if self._model is None:
            return {"anomaly": False, "score": 0.0, "trained": False}

        # Build the vector strictly in the order the fitted model expects.
        names = [str(name) for name in self.model.feature_names_in_]
        features = self._feature_dict(amount, category, value_date, self._categories)
        matrix = self._matrix([features], names)
        prediction = int(self._model.predict(matrix)[0])
        score = float(self._model.score_samples(matrix)[0])
        over_ceiling = (
            self._amount_ceiling is not None and abs(float(amount)) > self._amount_ceiling
        )
        return {
            "anomaly": prediction == -1 or over_ceiling,
            "score": round(score, 4),
            "trained": True,
        }

    def status(self) -> dict[str, Any]:
        return {
            "trained": self.is_trained,
            "feature_names": list(self._feature_names),
            "categories": list(self._categories),
            "contamination": self.contamination,
            "amount_ceiling": self._amount_ceiling,
            "model_path": str(self.model_path),
        }
