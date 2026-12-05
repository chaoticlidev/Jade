"""In-memory / on-disk cache for market data quotes and history."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Optional


class DataCache:
    def __init__(
        self,
        ttl_seconds: int = 300,
        cache_file: str | None = None,
        now=None,
    ):
        self.ttl = ttl_seconds
        self.cache_file = Path(cache_file) if cache_file else None
        # Wall-clock timestamps are persisted to disk, so reloads compare like
        # for like. A caller may inject a clock for deterministic tests.
        self._now = now or time.time
        self._store: dict[str, tuple[float, Any]] = {}
        self._load()

    def put(self, key: str, value: Any) -> None:
        self._store[key] = (self._now(), value)
        self._save()

    def get(self, key: str) -> Optional[Any]:
        if key not in self._store:
            return None
        timestamp, value = self._store[key]
        # A zero TTL must expire immediately even when both calls land in the
        # same clock tick, so the boundary is inclusive.
        if self._now() - timestamp >= self.ttl:
            self._store.pop(key, None)
            return None
        return value

    def _load(self) -> None:
        if not self.cache_file or not self.cache_file.exists():
            return
        try:
            self._store = json.loads(self.cache_file.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - cache corruption must not break callers
            self._store = {}

    def _save(self) -> None:
        if not self.cache_file:
            return
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(
                json.dumps(self._store, default=str), encoding="utf-8"
            )
        except Exception:  # noqa: BLE001 - a cache write is best effort
            pass
