"""Launch Jade's web dashboard directly (equivalent to ``jade web``)."""
import sys

from jade.main import main

if __name__ == "__main__":
    raise SystemExit(main(["web"]))
