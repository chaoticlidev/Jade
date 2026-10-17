"""Web routes package."""
from __future__ import annotations

from .expenses import router as expenses_router
from .goals import router as goals_router
from .imports import router as imports_router
from .portfolio import router as portfolio_router

__all__ = ["expenses_router", "goals_router", "imports_router", "portfolio_router"]