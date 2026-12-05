"""Shared display formatting for values that may be missing or non-finite."""
from __future__ import annotations

import math
from typing import Any

N_A = "N/A"


def is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return True
    return False


def display_value(value: Any) -> str:
    """Render a value for a UI, using ``N/A`` for missing or non-finite data."""
    if is_missing(value):
        return N_A
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def sanitize_json(value: Any) -> Any:
    """Replace non-finite numbers so tool results stay strict JSON."""
    if is_missing(value):
        return N_A
    if isinstance(value, dict):
        return {key: sanitize_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_json(item) for item in value]
    return value
