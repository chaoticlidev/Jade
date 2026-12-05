"""Edge cases: NaN display, zero positions, and bounded CSV batches."""
from __future__ import annotations

from jade.ai.tool_validator import ToolValidator
from jade.data.importers import import_expenses_csv
from jade.formatting import N_A, display_value, sanitize_json


def test_non_finite_values_render_as_na():
    assert display_value(float("nan")) == N_A
    assert display_value(float("inf")) == N_A
    assert display_value(None) == N_A
    assert display_value("no data") == "no data"
    assert display_value(0.0) == "0.0"


def test_sanitize_json_replaces_nan_in_nested_data():
    data = {"net_worth": float("nan"), "rows": [1.0, float("inf")]}
    result = sanitize_json(data)
    assert result == {"net_worth": N_A, "rows": [1.0, N_A]}


def test_tool_result_with_nan_is_failure_free(conn):
    from jade.ai.tools import ToolSpec

    spec = ToolSpec(
        name="nan_probe",
        description="probe",
        parameters=(),
        handler=lambda connection, arguments: {"value": float("nan")},
    )
    result = ToolValidator().run(spec, {}, conn)
    assert result.success is True
    assert result.data == {"value": N_A}


def test_zero_positions_give_zero_portfolio_value(conn):
    result = ToolValidator().run_named("get_portfolio_value", {}, conn)
    assert result.data == {"total_value": 0.0, "positions": 0}


def test_large_csv_is_imported_in_chunks(conn, tmp_path):
    from jade.data.importers import csv_importer

    original = csv_importer.CHUNK_SIZE
    csv_importer.CHUNK_SIZE = 7
    try:
        path = tmp_path / "large.csv"
        lines = ["Date,Amount,Description"]
        lines.extend(f"2026-01-01,{index}.00,Item {index}" for index in range(25))
        path.write_text("\n".join(lines), encoding="utf-8")
        count = import_expenses_csv(conn, str(path))
        assert count == 25
        assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 25
    finally:
        csv_importer.CHUNK_SIZE = original
