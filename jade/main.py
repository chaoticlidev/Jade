"""Jade command-line entry point (``jade`` console script)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .cli import (
    build_context,
    generate_briefing,
    generate_chart,
    generate_options,
    generate_weekly,
    run_as_script,
)
from .config import (
    ConfigError,
    JadeConfig,
    default_config_path,
    ensure_default_config,
    get_setting,
    load_config_document,
    set_setting,
    write_config_document,
)


def _handle_config(args) -> int:
    """Implement ``jade config`` without opening the database or network."""
    import os
    from pathlib import Path

    path = (
        Path(os.path.expanduser(os.path.expandvars(args.path)))
        if args.path
        else default_config_path()
    )

    if args.init:
        target = ensure_default_config(path, force=args.force)
        print(f"Config file: {target}")
        return 0

    try:
        data = load_config_document(path)
        if args.get:
            print(get_setting(data, args.get))
        elif args.set:
            set_setting(data, args.set[0], args.set[1])
            write_config_document(path, data)
            print(f"Updated {args.set[0]}")
        else:
            try:
                import tomli_w

                print(tomli_w.dumps(data), end="")
            except ImportError:
                for section, values in data.items():
                    print(f"[{section}]")
                    for key, value in values.items():
                        print(f"{key} = {value}")
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    return 0


def _handle_ml(args) -> int:
    """Implement ``jade ml`` without starting providers or the network."""
    from .database.connection import get_connection, init_schema
    from .ml.categorizer import ExpenseCategorizer

    cfg = JadeConfig.load()
    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    try:
        init_schema(conn)
        categorizer = ExpenseCategorizer(conn=conn)

        if args.ml_action == "retrain":
            if args.model == "transaction-anomaly":
                from .ml.transaction_anomaly import TransactionAnomalyDetector

                result = TransactionAnomalyDetector().train(conn)
                if "error" in result:
                    print(f"Retrain failed: {result['error']}", file=sys.stderr)
                    return 1
                print(
                    f"Trained transaction anomaly model on {result['samples']} "
                    f"expenses across {len(result['categories'])} categories."
                )
                return 0
            if args.model == "volume-anomaly":
                if not args.symbol:
                    print("Volume training requires --symbol", file=sys.stderr)
                    return 2
                from .ml.anomaly import train_volume_anomaly

                result = train_volume_anomaly(conn, args.symbol)
                if "error" in result:
                    print(f"Retrain failed: {result['error']}", file=sys.stderr)
                    return 1
                print(
                    f"Trained volume anomaly model for {result['symbol']} "
                    f"on {result['samples']} rows."
                )
                return 0
            result = categorizer.train(force=True)
            if "error" in result:
                print(f"Retrain failed: {result['error']}", file=sys.stderr)
                return 1
            print(
                f"Trained categorizer on {result['samples']} labeled transactions "
                f"across {len(result['categories'])} categories."
            )
            return 0

        status = categorizer.status()
        print(f"Categorizer trained: {status['trained']}")
        print(f"Labeled transactions: {status['available_labels']}")
        print(f"Training rows used: {status['trained_rows']}")
        print(f"Retrain needed: {status['needs_retrain']}")
        print(f"Confidence threshold: {status['confidence_threshold']}")
        print(f"Seed rules: {status['seed_rules']}")

        from .ml.transaction_anomaly import TransactionAnomalyDetector

        tx_status = TransactionAnomalyDetector().status()
        ceiling = tx_status["amount_ceiling"]
        print(f"Transaction anomaly trained: {tx_status['trained']}")
        print(f"Transaction anomaly categories: {len(tx_status['categories'])}")
        print(
            "Transaction anomaly amount ceiling: "
            f"{ceiling if ceiling is not None else 'n/a'}"
        )

        models_dir = Path.home() / ".jade" / "models"
        volume_symbols = sorted(
            path.stem.removeprefix("volume_anomaly_")
            for path in models_dir.glob("volume_anomaly_*.pkl")
        )
        print(
            "Volume anomaly models: "
            f"{', '.join(volume_symbols) if volume_symbols else 'none'}"
        )
        return 0
    except ImportError as exc:
        print(f"ML unavailable: {exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()


def _handle_finance(args) -> int:
    """Run local finance commands without starting providers or the network."""
    import os
    from pathlib import Path

    from .config import JadeConfig
    from .database.connection import get_connection, init_schema

    cfg = JadeConfig.load()
    command = args.command
    if command == "convert":
        from .currency import CurrencyManager

        manager = CurrencyManager(
            cache_file=os.path.expanduser(os.path.expandvars(cfg.fx_cache_path)),
            ttl_seconds=cfg.fx_cache_ttl_seconds,
            timeout=cfg.fx_timeout_seconds,
        )
        try:
            result = manager.convert(args.amount, args.base, args.quote)
        except Exception as exc:  # noqa: BLE001 - report a clean CLI error
            print(f"Conversion failed: {exc}", file=sys.stderr)
            return 1
        print(
            f"{result['amount']} {result['base']} = {result['converted']} "
            f"{result['quote']} (rate {result['rate']})"
        )
        return 0

    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    try:
        init_schema(conn)

        if command == "debt":
            from .debt import DebtTracker

            tracker = DebtTracker(conn)
            if args.debt_action == "add":
                tracker.add(
                    args.name,
                    args.balance,
                    creditor=args.creditor,
                    interest_rate=args.rate,
                    minimum_payment=args.payment,
                    due_date=args.due or "",
                )
                print(f"Added debt: {args.name}")
            elif args.debt_action == "list":
                for debt in tracker.list():
                    print(
                        f"{debt.id}: {debt.name} balance={debt.balance} "
                        f"rate={debt.interest_rate}"
                    )
            else:
                summary = tracker.summary(annual_income=args.annual_income)
                print(f"Total debt: {summary['total_debt']}")
                print(f"Active debts: {summary['count']}")
                print(f"Monthly payments: {summary['monthly_payments']}")
                ratio = summary["debt_to_income"]
                print(f"Debt-to-income: {'no data' if ratio is None else ratio}")
            return 0

        if command == "metrics":
            from .metrics import FinancialMetrics

            values = FinancialMetrics(conn).calculate()
            for name, value in values.items():
                print(f"{name}: {value}")
            return 0

        if command == "import":
            from .data.importers import (
                CsvImportError,
                import_expenses_csv,
                import_holdings_csv,
                import_wishlist_csv,
            )

            try:
                if args.kind == "holdings":
                    count = import_holdings_csv(conn, args.csv_file)
                elif args.kind == "wishlist":
                    if not args.list:
                        print("Wishlist import requires --list NAME", file=sys.stderr)
                        return 2
                    count = import_wishlist_csv(conn, args.csv_file, args.list)
                else:
                    count = import_expenses_csv(conn, args.csv_file)
            except CsvImportError as exc:
                print(f"Import failed: {exc}", file=sys.stderr)
                return 2
            print(f"Imported {count} row(s) from {args.csv_file}")
            return 0

        if command == "export":
            from .data.importers import export_expenses_csv

            path = Path(os.path.expanduser(os.path.expandvars(args.csv_file)))
            export_expenses_csv(conn, str(path))
            print(f"Exported expenses to {path}")
            return 0

        if command == "wishlist":
            from .wishlist import WishlistTracker

            tracker = WishlistTracker(conn)
            if args.wishlist_action == "create":
                tracker.create(args.name)
                print(f"Wishlist ready: {args.name}")
            elif args.wishlist_action == "add":
                tracker.add(args.name, args.item, price=args.price, url=args.url or "")
                print(f"Added {args.item} to {args.name}")
            elif args.wishlist_action == "buy":
                bought = tracker.buy(args.name, args.item)
                print(f"Marked {args.item} as bought" if bought else "Item not found")
            elif args.wishlist_action == "import":
                from .data.importers import CsvImportError, import_wishlist_csv

                try:
                    count = import_wishlist_csv(conn, args.csv_file, args.name)
                except CsvImportError as exc:
                    print(f"Import failed: {exc}", file=sys.stderr)
                    return 2
                print(f"Imported {count} item(s) into {args.name}")
            else:
                items = tracker.view(args.name)
                if not items:
                    print("no data")
                for item in items:
                    print(f"{item.list_name}: {item.item} price={item.price} status={item.status}")
            return 0
    finally:
        conn.close()
    return 0


def _handle_ask(args) -> int:
    """Implement one-shot and interactive assistant modes."""
    from pathlib import Path

    from .ai.assistant import Assistant
    from .cli import build_model_chain
    from .database.connection import get_connection, init_schema
    from .security import KeyManager

    cfg = JadeConfig.load()
    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    try:
        init_schema(conn)
        keys = KeyManager(config_dir=Path(cfg.keystore_path).parent)
        chain = build_model_chain(cfg, keys)
        assistant = Assistant(conn=conn, chain=chain)

        def answer(question: str) -> None:
            result = assistant.ask(question)
            print(result.text)

        if args.question:
            answer(args.question)
            return 0

        print(f"Jade assistant ({assistant.status()['label']}). Type 'exit' to quit.")
        while True:
            try:
                question = input("jade> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return 0
            if question.lower() in {"exit", "quit"}:
                return 0
            if question:
                answer(question)
    finally:
        conn.close()


def _handle_ai(args) -> int:
    """Configure model credentials without touching market data providers."""
    import getpass
    from pathlib import Path

    from .cli import MODEL_KEY_NAMES, build_model_chain
    from .security import KeyManager

    cfg = JadeConfig.load()
    keys = KeyManager(config_dir=Path(cfg.keystore_path).parent)

    if args.ai_action == "status":
        chain = build_model_chain(cfg, keys)
        for provider in chain.providers:
            print(f"{provider.name}: {provider.availability.value}")
        if not chain.providers:
            print("no data")
        return 0

    names = sorted(MODEL_KEY_NAMES)
    provider = args.provider
    if not provider:
        print("Available providers: " + ", ".join(names))
        try:
            provider = input("Provider: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return 0
    if provider not in MODEL_KEY_NAMES:
        print(f"Unknown provider: {provider}", file=sys.stderr)
        return 2

    key_name = MODEL_KEY_NAMES[provider]
    api_key = args.key
    if not api_key:
        try:
            api_key = getpass.getpass(f"{key_name}: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
    if not api_key:
        print("An API key is required.", file=sys.stderr)
        return 2

    backend = keys.set(key_name, api_key)
    print(f"Stored {key_name} in the {backend}.")
    print("Run `jade ask \"what is my net worth?\"` to try it.")
    return 0


def main(argv: list[str] | None = None) -> int:
    from .error_reporting import install_default_hook

    install_default_hook()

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
                # A plain text stream (for example StringIO in tests) cannot
                # accept bytes, so hand back the original string.
                return self._w.write(s)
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
    parser = argparse.ArgumentParser(prog="jade", description="Jade - local-first AI financial assistant (portfolio, budgeting, net worth & goals)")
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
    p_imp.add_argument("kind", choices=["holdings", "expenses", "wishlist"])
    p_imp.add_argument("csv_file")
    p_imp.add_argument("--list", dest="list", default=None, help="Wishlist name")

    p_export = sub.add_parser("export", help="Export data to CSV")
    p_export.add_argument("kind", choices=["expenses"])
    p_export.add_argument("csv_file")

    p_debt = sub.add_parser("debt", help="Track debts")
    debt_sub = p_debt.add_subparsers(dest="debt_action", required=True)
    p_debt_add = debt_sub.add_parser("add", help="Add a debt")
    p_debt_add.add_argument("name")
    p_debt_add.add_argument("balance", type=float)
    p_debt_add.add_argument("--creditor", default="")
    p_debt_add.add_argument("--rate", type=float, default=0.0, help="Annual interest rate")
    p_debt_add.add_argument("--payment", type=float, default=0.0, help="Minimum monthly payment")
    p_debt_add.add_argument("--due", default=None)
    debt_sub.add_parser("list", help="List active debts")
    p_debt_summary = debt_sub.add_parser("summary", help="Summarize debt")
    p_debt_summary.add_argument("--annual-income", type=float, default=None)

    sub.add_parser("metrics", help="Show seven headline financial metrics")

    p_convert = sub.add_parser("convert", help="Convert between currencies")
    p_convert.add_argument("amount", type=float)
    p_convert.add_argument("base")
    p_convert.add_argument("quote")

    p_wish = sub.add_parser("wishlist", help="Manage wishlists")
    wish_sub = p_wish.add_subparsers(dest="wishlist_action", required=True)
    p_wish_create = wish_sub.add_parser("create", help="Create a wishlist")
    p_wish_create.add_argument("name")
    p_wish_add = wish_sub.add_parser("add", help="Add an item")
    p_wish_add.add_argument("name")
    p_wish_add.add_argument("item")
    p_wish_add.add_argument("--price", type=float, default=0.0)
    p_wish_add.add_argument("--url", default=None)
    p_wish_view = wish_sub.add_parser("view", help="View a wishlist")
    p_wish_view.add_argument("name", nargs="?", default=None)
    p_wish_buy = wish_sub.add_parser("buy", help="Mark an item as bought")
    p_wish_buy.add_argument("name")
    p_wish_buy.add_argument("item")
    p_wish_import = wish_sub.add_parser("import", help="Import items from CSV")
    p_wish_import.add_argument("name")
    p_wish_import.add_argument("csv_file")

    p_alert = sub.add_parser("alert", help="Add / list / remove a price alert")
    p_alert.add_argument("symbol", nargs="?", default=None)
    p_alert.add_argument(
        "condition", nargs="?", choices=["above", "below", "pct_change", "volume_spike"], default=None
    )
    p_alert.add_argument("threshold", nargs="?", type=float, default=None)
    p_alert.add_argument("--channel", default="terminal")
    p_alert.add_argument("--list", action="store_true", help="List existing alerts")
    p_alert.add_argument("--remove", type=int, default=None, metavar="ID", help="Remove alert by ID")

    p_cfg = sub.add_parser("config", help="Manage ~/.jade/config.toml")
    p_cfg.add_argument("--path", default=None, help="Path to the config file")
    p_cfg.add_argument("--init", action="store_true", help="Create config with defaults")
    p_cfg.add_argument(
        "--force", action="store_true", help="Overwrite an existing config with --init"
    )
    p_cfg.add_argument("--get", metavar="KEY", help="Print a setting, e.g. network.enforce_https")
    p_cfg.add_argument(
        "--set", nargs=2, metavar=("KEY", "VALUE"), help="Set a setting and save the file"
    )

    p_ai = sub.add_parser("ai", help="Configure AI providers")
    ai_sub = p_ai.add_subparsers(dest="ai_action", required=True)
    p_ai_setup = ai_sub.add_parser("setup", help="Store a provider API key")
    p_ai_setup.add_argument("--provider", default=None, help="Provider name")
    p_ai_setup.add_argument("--key", default=None, help="API key (prompted when omitted)")
    ai_sub.add_parser("status", help="Show configured providers")

    p_ask = sub.add_parser("ask", help="Ask the AI assistant a question")
    p_ask.add_argument("question", nargs="?", default=None)
    p_ask.add_argument(
        "--interactive", action="store_true", help="Keep prompting until exit"
    )

    sub.add_parser("tui", help="Launch the Textual dashboard")
    sub.add_parser("web", help="Launch the FastAPI web dashboard")

    p_ml = sub.add_parser("ml", help="Train and inspect local ML models")
    ml_sub = p_ml.add_subparsers(dest="ml_action", required=True)
    p_retrain = ml_sub.add_parser("retrain", help="Retrain a model on local data")
    p_retrain.add_argument(
        "model", choices=["categorizer", "transaction-anomaly", "volume-anomaly"]
    )
    p_retrain.add_argument("--symbol", default=None, help="Symbol for volume-anomaly")
    ml_sub.add_parser("status", help="Show local ML model status")

    p_train = sub.add_parser("train-anomaly", help="Train Isolation Forest volume anomaly model")
    p_train.add_argument("--symbol", required=True, help="Ticker symbol to train on")
    p_train.add_argument("--period", default="1y", help="History period (default: 1y)")

    args = parser.parse_args(argv)

    if args.command == "config":
        return _handle_config(args)

    if args.command == "ml":
        return _handle_ml(args)

    if args.command in {"debt", "metrics", "import", "export", "convert", "wishlist"}:
        return _handle_finance(args)

    if args.command == "ai":
        return _handle_ai(args)

    if args.command == "ask":
        return _handle_ask(args)

    if args.command is None:
        # No subcommand: behave like the legacy launcher (freeform / interactive).
        return run_as_script([sys.argv[0]] + argv)

    cfg = JadeConfig.load()
    warnings = cfg.validate()
    for w in warnings:
        print(f"{w}")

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
        print(f"Added {args.symbol.upper()} x{args.quantity}")
    elif args.command == "remove":
        store.remove_position(args.symbol.upper(), args.portfolio)
        print(f"Removed {args.symbol.upper()}")
    elif args.command == "list":
        for p in store.list_positions():
            print(f"  {p.symbol}: {p.quantity} @ {p.cost_basis}")
    elif args.command == "watch":
        store.add_watch(args.symbol.upper())
        print(f"Watching {args.symbol.upper()}")
    elif args.command == "unwatch":
        store.remove_watch(args.symbol.upper())
        print(f"Stopped watching {args.symbol.upper()}")
    elif args.command == "alert":
        from .alerts import AlertRules

        rules = AlertRules(conn)
        if args.list:
            for r in rules.list_rules():
                state = "triggered" if r["triggered"] else "active"
                print(f"  #{r['id']} {r['symbol']} {r['condition']} {r['threshold']} [{r['channel']}] ({state})")
        elif args.remove is not None:
            rules.remove_rule(args.remove)
            print(f"Removed alert #{args.remove}")
        elif args.symbol and args.condition and args.threshold is not None:
            rules.add_rule(args.symbol.upper(), args.condition, args.threshold, args.channel)
            print(f"Alert added: {args.symbol.upper()} {args.condition} {args.threshold}")
        else:
            print("Usage: jade alert SYMBOL CONDITION THRESHOLD | --list | --remove ID")
    elif args.command == "tui":
        from .tui.app import run

        run()
    elif args.command == "web":
        from .web.app import run_server

        run_server()
    elif args.command == "train-anomaly":
        from .data import YFinanceProvider
        from .ml.anomaly import VolumeAnomalyDetector

        symbol = args.symbol.upper()
        print(f"Fetching {symbol} volume history ({args.period})...")
        yf_prov = YFinanceProvider()
        hist = yf_prov.get_history(symbol, period=args.period)
        if not hist:
            print(f"No history data returned for {symbol}.")
            return 1
        volumes = [h["volume"] for h in hist]
        print(f"   Got {len(volumes)} data points. Training Isolation Forest...")
        detector = VolumeAnomalyDetector(symbol)
        result = detector.train(volumes)
        if "error" in result:
            print(f"Training failed: {result['error']}")
            return 1
        detector.save()
        print(f"Model trained for {symbol}")
        print(f"   Samples: {result['samples']}")
        print(f"   Contamination: {result['contamination']}")
        print(f"   Saved to: {result['model_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
