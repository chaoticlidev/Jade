"""Jade command-line launcher.

Entry point for running Jade from the command line (e.g. ``python jade_cli.py``).
Dispatches to the real argparse-based CLI in ``jade.main``. (Big Boss integration
was cancelled, so this is no longer a freeform/legacy launcher.)
"""
import sys

from jade.main import main

if __name__ == "__main__":
    raise SystemExit(main())
