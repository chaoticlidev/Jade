"""Tests for the read-only tool registry."""
from __future__ import annotations

import json

from jade.ai.tool_validator import ToolValidator
from jade.ai.tools import TOOL_REGISTRY, registered_tool_names


def test_registry_has_twelve_read_only_tools():
    assert len(TOOL_REGISTRY) == 12
    assert all(spec.read_only for spec in TOOL_REGISTRY.values())
    assert "get_net_worth" in TOOL_REGISTRY
    assert "get_expenses" in TOOL_REGISTRY
    assert "get_income" in TOOL_REGISTRY


def test_specs_are_well_formed():
    for name, spec in TOOL_REGISTRY.items():
        assert spec.name == name
        assert callable(spec.handler)
        assert spec.description
        param_names = [parameter.name for parameter in spec.parameters]
        assert len(param_names) == len(set(param_names))


def test_registered_names_are_sorted():
    names = registered_tool_names()
    assert names == sorted(names)
    assert set(names) == set(TOOL_REGISTRY)


def test_every_tool_returns_json_serializable_data(conn):
    validator = ToolValidator()
    for name in TOOL_REGISTRY:
        result = validator.run_named(name, {}, conn)
        assert result.success is True, (name, result.error)
        json.dumps(result.data)
