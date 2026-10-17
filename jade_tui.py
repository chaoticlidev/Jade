"""Launch Jade's Textual TUI directly (equivalent to ``jade tui``)."""
import sys

from jade.main import main

if __name__ == "__main__":
    raise SystemExit(main(["tui"]))
