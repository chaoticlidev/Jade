"""Tests for ToolValidator argument handling and failure isolation."""
from __future__ import annotations

from jade.ai.tool_validator import ToolResult, ToolValidator
from jade.ai.tools import TOOL_REGISTRY


def test_coerces_numeric_string(conn):
    result = ToolValidator().run_named("get_expenses", {"limit": "50"}, conn)
    assert result.success is True
    assert result.arguments["limit"] == 50
    assert isinstance(result.arguments["limit"], int)


def test_rejects_non_numeric_value(conn):
    result = ToolValidator().run_named("get_expenses", {"limit": "abc"}, conn)
    assert result.success is False
    assert isinstance(result, ToolResult)
    assert "integer" in result.error.lower()
    assert result.tool == "get_expenses"


def test_rejects_unknown_arguments(conn):
    result = ToolValidator().run_named("get_net_worth", {"bogus": 1}, conn)
    assert result.success is False
    assert "Unknown argument" in result.error
    assert "bogus" in result.error


def test_fills_defaults(conn):
    result = ToolValidator().run_named("get_transactions", {}, conn)
    assert result.success is True
    assert result.arguments["limit"] == 100
    assert result.arguments["type"] == ""


def test_coerces_bool_and_float(conn):
    from jade.ai.tools import ToolParameter, ToolSpec

    seen = {}

    def handler(connection, arguments):
        seen.update(arguments)
        return {}

    spec = ToolSpec(
        name="probe",
        description="probe",
        parameters=(
            ToolParameter("flag", bool),
            ToolParameter("ratio", float),
        ),
        handler=handler,
    )
    result = ToolValidator().run(spec, {"flag": "true", "ratio": "1.5"}, conn)
    assert result.success is True
    assert seen == {"flag": True, "ratio": 1.5}


def test_missing_required_argument(conn):
    from jade.ai.tools import ToolParameter, ToolSpec

    spec = ToolSpec(
        name="needs_value",
        description="probe",
        parameters=(ToolParameter("value", str, required=True),),
        handler=lambda connection, arguments: {},
    )
    result = ToolValidator().run(spec, {}, conn)
    assert result.success is False
    assert "Missing required" in result.error


def test_tool_exception_becomes_failure(conn):
    from jade.ai.tools import ToolSpec

    def broken(connection, arguments):
        raise RuntimeError("query failed")

    spec = ToolSpec(name="broken", description="probe", parameters=(), handler=broken)
    result = ToolValidator().run(spec, {}, conn)
    assert result.success is False
    assert "RuntimeError" in result.error


def test_non_serializable_result_becomes_failure(conn):
    from jade.ai.tools import ToolSpec

    spec = ToolSpec(
        name="bad_result",
        description="probe",
        parameters=(),
        handler=lambda connection, arguments: {"raw": object()},
    )
    result = ToolValidator().run(spec, {}, conn)
    assert result.success is False
    assert "JSON" in result.error


def test_unknown_tool_name_is_a_failure(conn):
    result = ToolValidator().run_named("delete_everything", {}, conn)
    assert result.success is False
    assert "Unknown tool" in result.error


def test_to_dict_is_serializable(conn):
    result = ToolValidator().run_named("get_portfolio_value", {}, conn)
    assert result.to_dict()["success"] is True
    assert set(TOOL_REGISTRY) >= {"get_portfolio_value"}
