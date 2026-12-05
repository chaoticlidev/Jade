"""Persistent LLM cost accounting with a UTC monthly period."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..errors import Availability, ProviderRateLimitError


class CostTracker:
    """Track spending per UTC month and over the lifetime of the install.

    A corrupt state file is quarantined as ``*.corrupt`` rather than silently
    overwritten, so the data can still be inspected.
    """

    def __init__(
        self,
        path: str | Path,
        monthly_limit: float | None = None,
        now=None,
    ):
        self.path = Path(path)
        self.monthly_limit = monthly_limit
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._data: dict[str, Any] = {}
        self._load()

    @property
    def period(self) -> str:
        return self._now().strftime("%Y-%m")

    def _blank(self) -> dict[str, Any]:
        return {"period": self.period, "period_spent": 0.0, "lifetime_spent": 0.0}

    def _quarantine(self) -> None:
        candidate = Path(str(self.path) + ".corrupt")
        suffix = 1
        while candidate.exists():
            candidate = Path(f"{self.path}.corrupt.{suffix}")
            suffix += 1
        os.replace(self.path, candidate)

    def _load(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._data = self._blank()
            self._save()
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("cost state must be an object")
            for key in ("period_spent", "lifetime_spent"):
                data[key] = float(data[key])
            if not isinstance(data.get("period"), str):
                raise ValueError("period must be a string")
            self._data = data
        except (OSError, ValueError, TypeError, KeyError):
            self._quarantine()
            self._data = self._blank()
            self._save()

    def _save(self) -> None:
        fd, tmp_name = tempfile.mkstemp(dir=self.path.parent, prefix="costs.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, sort_keys=True)
            os.replace(tmp_name, self.path)
        except BaseException:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def _rollover(self) -> None:
        if self._data.get("period") != self.period:
            self._data["period"] = self.period
            self._data["period_spent"] = 0.0
            self._save()

    @property
    def period_spent(self) -> float:
        self._rollover()
        return float(self._data["period_spent"])

    @property
    def lifetime_spent(self) -> float:
        self._rollover()
        return float(self._data["lifetime_spent"])

    def record(self, cost: float) -> None:
        """Add a cost to the current period and lifetime totals."""
        self._rollover()
        amount = float(cost)
        self._data["period_spent"] = float(self._data["period_spent"]) + amount
        self._data["lifetime_spent"] = float(self._data["lifetime_spent"]) + amount
        self._save()

    def check_limit(self) -> None:
        """Raise when the configured monthly budget has been reached."""
        if self.monthly_limit is None:
            return
        spent = self.period_spent
        if spent >= self.monthly_limit:
            raise ProviderRateLimitError(
                f"Monthly cost limit of ${self.monthly_limit:.2f} reached for "
                f"{self.period} (spent ${spent:.2f}). Resets when the UTC month changes.",
                availability=Availability.TEMPORARILY_UNAVAILABLE,
            )
