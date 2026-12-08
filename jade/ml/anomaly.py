"""Isolation Forest volume anomaly detector for Jade.

Replaces the Z-score statistics-based detector with a proper ML model.
The old Z-score detector is preserved as a fallback in
``jade.portfolio.tracker.check_volume_anomaly``.
"""
from __future__ import annotations

import math
import pickle
from pathlib import Path


def _models_dir() -> Path:
    """Return ``~/.jade/models/``, creating it if needed."""
    d = Path.home() / ".jade" / "models"
    d.mkdir(parents=True, exist_ok=True)
    return d


class VolumeAnomalyDetector:
    """Isolation Forest-based volume anomaly detector.

    Usage::

        det = VolumeAnomalyDetector("AAPL")
        if det.is_trained:
            result = det.predict(1_500_000)
            # {'anomaly': True, 'score': -0.42}
        else:
            det.train([1000, 1200, 900, ...])
            det.save()
    """

    def __init__(self, symbol: str):
        self.symbol = symbol.upper()
        self._model = None
        self._model_path = _models_dir() / f"volume_anomaly_{self.symbol}.pkl"
        self._load()

    # -- persistence ----------------------------------------------------------

    def _load(self) -> None:
        if self._model_path.exists():
            # SECURITY: Verify the model path resolves inside ~/.jade/models/
            # before loading pickle data.  pickle.load() can execute arbitrary
            # code — never load untrusted .pkl files.
            resolved = self._model_path.resolve()
            models_dir = _models_dir().resolve()
            if not resolved.is_relative_to(models_dir):
                raise PermissionError(
                    f"Refusing to load model from outside ~/.jade/models/: {resolved}"
                )
            try:
                with open(self._model_path, "rb") as fh:
                    self._model = pickle.load(fh)  # noqa: S301 — trusted local file only
            except Exception:  # noqa: BLE001
                self._model = None

    def save(self) -> None:
        """Persist the trained model to ``~/.jade/models/``."""
        if self._model is None:
            return
        _models_dir()  # ensure dir exists
        with open(self._model_path, "wb") as fh:
            pickle.dump(self._model, fh)

    # -- training -------------------------------------------------------------

    @property
    def is_trained(self) -> bool:
        return self._model is not None

    def train(self, historical_volumes: list[float], contamination: float = 0.05) -> dict:
        """Fit an IsolationForest on *historical_volumes*.

        Returns a summary dict with sample count, anomaly threshold, etc.
        """
        try:
            import numpy as np
            from sklearn.ensemble import IsolationForest
        except ImportError as exc:  # pragma: no cover - scikit-learn is a core dependency
            raise ImportError(
                "Volume anomaly training requires scikit-learn. Run "
                "'pip install -e .' in the active interpreter; scikit-learn is "
                "a core dependency."
            ) from exc

        # Filter out NaN / zero / negative volumes
        clean = [v for v in historical_volumes if v and not math.isnan(v) and v > 0]
        if len(clean) < 10:
            return {"error": "Not enough data points (need >= 10)", "samples": len(clean)}

        X = np.array(clean).reshape(-1, 1)
        self._model = IsolationForest(
            contamination=contamination,
            random_state=42,
            n_estimators=100,
        )
        self._model.fit(X)

        return {
            "symbol": self.symbol,
            "samples": len(clean),
            "contamination": contamination,
            "model_path": str(self._model_path),
        }

    # -- prediction -----------------------------------------------------------

    def predict(self, volume: float) -> dict:
        """Predict whether *volume* is anomalous.

        Returns ``{'anomaly': bool, 'score': float}`` where *score* is the
        Isolation Forest anomaly score (lower = more anomalous).
        """
        if self._model is None:
            return {"anomaly": False, "score": 0.0, "trained": False}

        import numpy as np

        X = np.array([[volume]])
        pred = self._model.predict(X)[0]  # -1 = anomaly, 1 = normal
        score = float(self._model.score_samples(X)[0])
        return {
            "anomaly": pred == -1,
            "score": round(score, 4),
            "trained": True,
        }

    # -- convenience ----------------------------------------------------------

    @classmethod
    def from_history(cls, symbol: str, volumes: list[float], **kwargs) -> "VolumeAnomalyDetector":
        """Create, train, and return a detector (also saves to disk)."""
        det = cls(symbol)
        det.train(volumes, **kwargs)
        det.save()
        return det


def train_volume_anomaly(
    conn,
    symbol: str,
    lookback_days: int = 365,
    contamination: float = 0.05,
    now=None,
) -> dict:
    """Train a volume anomaly model from one year of stored price history.

    This is deliberately volume only. Jade does not attempt directional price
    prediction.
    """
    from datetime import datetime, timedelta, timezone

    if now is None:
        def now():
            return datetime.now(timezone.utc)
    cutoff = (now() - timedelta(days=lookback_days)).strftime("%Y-%m-%d %H:%M:%S")
    rows = conn.execute(
        "SELECT volume FROM price_history WHERE symbol = ? AND timestamp >= ? ORDER BY timestamp",
        (symbol.upper(), cutoff),
    ).fetchall()
    volumes: list[float] = []
    for row in rows:
        value = row[0]
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if number > 0 and not math.isnan(number):
            volumes.append(number)

    detector = VolumeAnomalyDetector(symbol)
    result = detector.train(volumes, contamination=contamination)
    if "error" not in result:
        detector.save()
        result["trained"] = True
    else:
        result["trained"] = False
    result["symbol"] = symbol.upper()
    result["lookback_days"] = lookback_days
    result["prediction"] = "not supported"
    return result
