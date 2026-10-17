"""Jade command-line entry point (``jade`` console script)."""
from __future__ import annotations

import argparse
import sys

from .cli import (
    build_context,
    generate_briefing,
    generate_chart,
    generate_options,
    generate_weekly,
    run_as_script,
)
from .config import JadeConfig


def main(argv: list[str] | None = None) -> int:
    # Ensure emoji/UTF-8 output works on Windows consoles (incl. PyInstaller .exe,
    # whose sys.stdout may not support reconfigure).
    import os

    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            ctypes.windll.kernel32.SetConsoleCP(65001)
        except Exception:  # noqa: BLE001
            pass

    class _UTF8Stream:
        def __init__(self, wrapped):
            self._w = wrapped

        def write(self, s):
            if isinstance(s, str):
                encoded = s.encode("utf-8", "replace")
                buf = getattr(self._w, "buffer", None)
                if buf is not None:
                    buf.write(encoded)
                    return len(s)  # TextIO contract: return char count
                return self._w.write(encoded)
            buf = getattr(self._w, "buffer", None)
            if buf is not None:
                return buf.write(s)
            return self._w.write(s)

        def flush(self):
            buf = getattr(self._w, "buffer", None)
            if buf is not None:
                buf.flush()
            else:
                self._w.flush()

        def __getattr__(self, name):
            return getattr(self._w, name)

    try:
        if sys.stdout is not None:
            sys.stdout = _UTF8Stream(sys.stdout)
        if sys.stderr is not None:
            sys.stderr = _UTF8Stream(sys.stderr)
    except Exception:  # noqa: BLE001
        pass

    argv = argv if argv is not None else sys.argv[1:]
    parser = argparse.ArgumentParser(prog="jade", description="Jade — local-first AI financial assistant (portfolio, budgeting, net worth & goals)")
    parser.add_argument(
        "--audit-network",
        action="store_true",
        default=False,
        help="Enable network audit logging (logs all outbound HTTP requests)",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("briefing", help="Daily financial briefing")
    sub.add_parser("weekly", help="Weekly performance summary")
    sub.add_parser("options", help="Options data for watchlist")
    sub.add_parser("chart", help="Generate 30-day portfolio chart")

    p_add = sub.add_parser("add", help="Add a position")
    p_add.add_argument("symbol")
    p_add.add_argument("quantity", type=float)
    p_add.add_argument("--cost", type=float, default=0.0)
    p_add.add_argument("--date", default=None)
    p_add.add_argument("--portfolio", default="default")

    p_rm = sub.add_parser("remove", help="Remove a position")
    p_rm.add_argument("symbol")
    p_rm.add_argument("--portfolio", default="default")

    sub.add_parser("list", help="List positions")
    p_watch = sub.add_parser("watch", help="Add to watchlist")
    p_watch.add_argument("symbol")

    p_unwatch = sub.add_parser("unwatch", help="Remove from watchlist")
    p_unwatch.add_argument("symbol")

    p_imp = sub.add_parser("import", help="Import CSV")
    p_imp.add_argument("kind", choices=["holdings", "expenses"])
    p_imp.add_argument("csv_file")

    p_alert = sub.add_parser("alert", help="Add / list / remove a price alert")
    p_alert.add_argument("symbol", nargs="?", default=None)
    p_alert.add_argument(
        "condition", nargs="?", choices=["above", "below", "pct_change", "volume_spike"], default=None
    )
    p_alert.add_argument("threshold", nargs="?", type=float, default=None)
    p_alert.add_argument("--channel", default="terminal")
    p_alert.add_argument("--list", action="store_true", help="List existing alerts")
    p_alert.add_argument("--remove", type=int, default=None, metavar="ID", help="Remove alert by ID")

    sub.add_parser("tui", help="Launch the Textual dashboard")
    sub.add_parser("web", help="Launch the FastAPI web dashboard")

    p_train = sub.add_parser("train-anomaly", help="Train Isolation Forest volume anomaly model")
    p_train.add_argument("--symbol", required=True, help="Ticker symbol to train on")
    p_train.add_argument("--period", default="1y", help="History period (default: 1y)")

    args = parser.parse_args(argv)

    if args.command is None:
        # No subcommand: behave like the legacy launcher (freeform / interactive).
        return run_as_script([sys.argv[0]] + argv)

    cfg = JadeConfig.load()
    warnings = cfg.validate()
    for w in warnings:
        print(f"⚠️ {w}")

    conn, store, provider, _ = build_context(cfg, audit_network=args.audit_network)

    if args.command == "briefing":
        print(generate_briefing(store, provider))
    elif args.command == "weekly":
        print(generate_weekly(store, provider))
    elif args.command == "options":
        print(generate_options(store, provider))
    elif args.command == "chart":
        print(generate_chart(store, provider))
    elif args.command == "add":
        store.add_position(args.symbol.upper(), args.quantity, args.cost, args.date, args.portfolio)
        print(f"✅ Added {args.symbol.upper()} x{args.quantity}")
    elif args.command == "remove":
        store.remove_position(args.symbol.upper(), args.portfolio)
        print(f"🗑️ Removed {args.symbol.upper()}")
    elif args.command == "list":
        for p in store.list_positions():
            print(f"  {p.symbol}: {p.quantity} @ {p.cost_basis}")
    elif args.command == "watch":
        store.add_watch(args.symbol.upper())
        print(f"👀 Watching {args.symbol.upper()}")
    elif args.command == "unwatch":
        store.remove_watch(args.symbol.upper())
        print(f"🚫 Stopped watching {args.symbol.upper()}")
    elif args.command == "import":
        from .data.importers import import_expenses_csv, import_holdings_csv

        if args.kind == "holdings":
            n = import_holdings_csv(conn, args.csv_file)
        else:
            n = import_expenses_csv(conn, args.csv_file)
        print(f"✅ Imported {n} rows from {args.csv_file}")
    elif args.command == "alert":
        from .alerts import AlertRules

        rules = AlertRules(conn)
        if args.list:
            for r in rules.list_rules():
                state = "triggered" if r["triggered"] else "active"
                print(f"  #{r['id']} {r['symbol']} {r['condition']} {r['threshold']} [{r['channel']}] ({state})")
        elif args.remove is not None:
            rules.remove_rule(args.remove)
            print(f"🗑️ Removed alert #{args.remove}")
        elif args.symbol and args.condition and args.threshold is not None:
            rules.add_rule(args.symbol.upper(), args.condition, args.threshold, args.channel)
            print(f"🔔 Alert added: {args.symbol.upper()} {args.condition} {args.threshold}")
        else:
            print("Usage: jade alert SYMBOL CONDITION THRESHOLD | --list | --remove ID")
    elif args.command == "tui":
        from .tui.app import run

        run()
    elif args.command == "web":
        from .web.app import run_server

        run_server()
    elif args.command == "train-anomaly":
        from .ml.anomaly import VolumeAnomalyDetector
        from .data import YFinanceProvider

        symbol = args.symbol.upper()
        print(f"📊 Fetching {symbol} volume history ({args.period})...")
        yf_prov = YFinanceProvider()
        hist = yf_prov.get_history(symbol, period=args.period)
        if not hist:
            print(f"❌ No history data returned for {symbol}.")
            return 1
        volumes = [h["volume"] for h in hist]
        print(f"   Got {len(volumes)} data points. Training Isolation Forest...")
        detector = VolumeAnomalyDetector(symbol)
        result = detector.train(volumes)
        if "error" in result:
            print(f"❌ Training failed: {result['error']}")
            return 1
        detector.save()
        print(f"✅ Model trained for {symbol}")
        print(f"   Samples: {result['samples']}")
        print(f"   Contamination: {result['contamination']}")
        print(f"   Saved to: {result['model_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
