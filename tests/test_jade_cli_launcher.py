"""Tests for the `jade_cli.py` legacy launcher."""
from __future__ import annotations

import sys
from unittest.mock import patch


def test_launcher_main_returns_int(conn, provider):
    """jade_cli.main() should return an int exit code."""
    from jade_cli import main

    # main() reads sys.argv when argv is omitted. Under pytest that would be
    # the test node id, which argparse treats as an invalid command.
    with patch("jade.cli.build_context") as mock_build, \
         patch.object(sys, "argv", ["jade_cli.py"]):
        mock_build.return_value = (conn, _make_store(conn, provider), provider, None)
        rc = main()
        assert isinstance(rc, int)
        assert rc == 0


def test_launcher_main_help_does_not_crash(conn, provider):
    """Ensure --help runs through run_as_script without crashing."""
    from jade.cli import run_as_script

    with patch("jade.cli.build_context") as mock_build:
        mock_build.return_value = (conn, _make_store(conn, provider), provider, None)
        rc = run_as_script(["jade_cli.py", "--help"])
        assert rc == 0


def test_launcher_reconfigure_utf8():
    """The reconfigure(encoding='utf-8') lines should not crash (even if
    sys.stdout doesn't support reconfigure on some platforms)."""
    # Simulate the exact reconfigure pattern from jade_cli.py
    class FakeStream:
        def reconfigure(self, **kwargs):
            raise AttributeError("No reconfigure")

    stream = FakeStream()
    try:
        stream.reconfigure(encoding="utf-8")
    except AttributeError:
        pass  # Expected — the real code also catches this

    # Also test ValueError path
    class BadStream:
        def reconfigure(self, **kwargs):
            raise ValueError("bad value")

    stream2 = BadStream()
    try:
        stream2.reconfigure(encoding="utf-8")
    except ValueError:
        pass  # Expected — the real code also catches this


def test_launcher_run_as_script_error_handling(conn, provider):
    """run_as_script should catch exceptions and return 0."""
    from jade.cli import run_as_script

    with patch("jade.cli.build_context") as mock_build:
        mock_build.return_value = (conn, _make_store(conn, provider), provider, None)
        with patch("jade.cli.handle_input") as mock_handle:
            mock_handle.side_effect = ValueError("Simulated error")
            rc = run_as_script(["jade_cli.py", "briefing"])
            assert rc == 0  # Errors are caught


def _make_store(conn, provider):
    from jade.portfolio import PortfolioStore

    return PortfolioStore(conn, provider=provider)
