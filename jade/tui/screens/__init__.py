"""TUI screens package."""
from __future__ import annotations

from .anomaly import AnomalyScreen
from .assistant import AssistantScreen
from .budget import BudgetScreen
from .dashboard import DashboardScreen
from .portfolio import PortfolioScreen
from .settings import SettingsScreen

__all__ = [
    "AnomalyScreen",
    "AssistantScreen",
    "BudgetScreen",
    "DashboardScreen",
    "PortfolioScreen",
    "SettingsScreen",
]