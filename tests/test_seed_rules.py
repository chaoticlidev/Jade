"""Tests for the cold-start seed rule layer."""
from __future__ import annotations

from jade.ml.seed_rules import (
    SEED_RULES,
    categorize_by_seed,
    seed_categories,
    seed_rule_count,
)


def test_has_about_fifty_rules():
    assert seed_rule_count() >= 50
    assert len(SEED_RULES) == seed_rule_count()


def test_whole_foods_maps_to_groceries():
    assert categorize_by_seed("WHOLE FOODS MARKET") == ("Groceries", 1.0)


def test_matching_is_case_insensitive():
    assert categorize_by_seed("whole foods") == ("Groceries", 1.0)
    assert categorize_by_seed("Netflix Subscription") == ("Entertainment", 1.0)


def test_short_keywords_use_word_boundaries():
    assert categorize_by_seed("a gym membership") == ("Health", 1.0)
    assert categorize_by_seed("gymnastics class") == (None, 0.0)


def test_unknown_description_has_no_match():
    assert categorize_by_seed("something completely random") == (None, 0.0)


def test_categories_are_distinct_and_sorted():
    categories = seed_categories()
    assert categories == sorted(categories)
    assert len(categories) == len(set(categories))
