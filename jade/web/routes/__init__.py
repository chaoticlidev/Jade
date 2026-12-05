"""Web routes package."""
from __future__ import annotations

from .anomalies import router as anomalies_router
from .assets import router as assets_router
from .assistant import router as assistant_router
from .expenses import router as expenses_router
from .finance import router as finance_router
from .goals import router as goals_router
from .imports import router as imports_router
from .net_worth import router as net_worth_router
from .portfolio import router as portfolio_router
from .settings import router as settings_router
from .subscriptions import router as subscriptions_router

__all__ = [
    "anomalies_router",
    "assets_router",
    "assistant_router",
    "expenses_router",
    "finance_router",
    "goals_router",
    "imports_router",
    "net_worth_router",
    "portfolio_router",
    "settings_router",
    "subscriptions_router",
]
