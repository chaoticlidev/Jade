"""Machine learning modules for Jade."""
from __future__ import annotations

from .anomaly import VolumeAnomalyDetector, train_volume_anomaly
from .categorizer import CategorizationResult, ExpenseCategorizer
from .seed_rules import SEED_RULES, categorize_by_seed, seed_rule_count
from .transaction_anomaly import TransactionAnomalyDetector, category_slug

__all__ = [
    "CategorizationResult",
    "ExpenseCategorizer",
    "SEED_RULES",
    "TransactionAnomalyDetector",
    "VolumeAnomalyDetector",
    "categorize_by_seed",
    "category_slug",
    "seed_rule_count",
    "train_volume_anomaly",
]
