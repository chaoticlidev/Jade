"""Shared CLI reporting logic for Jade.

Ported from the original Notion-based ``stock_tracker.py`` but re-targeted at
the local-first SQLite data layer. Used by both ``jade.py`` (legacy launcher,
invoked by Big Boss) and ``jade.main`` (installed ``jade`` command).
"""
from __future__ import annotations

import math
import sys
from datetime import datetime
from io import StringIO

from .config import JadeConfig
from .database.connection import get_connection, init_schema
from .data import DataCache, ProviderManager, YFinanceProvider
from .data.providers.alpha_vantage import AlphaVantageProvider
from .portfolio import PortfolioStore


def build_context(cfg: JadeConfig | None = None, audit_network: bool = False):
    """Build (conn, store, provider) from configuration.

    When *audit_network* is True, all outbound HTTP traffic is routed through
    an ``AuditedSession`` that logs every request to ``~/.jade/network_audit.log``.
    """
    cfg = cfg or JadeConfig.load()
    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    init_schema(conn)
    cache = DataCache(ttl_seconds=cfg.cache_ttl_seconds)

    # Build an audited session for all network callers when audit is enabled.
    audited_session = None
    if audit_network:
        try:
            from .network.audit import AuditedSession
            audited_session = AuditedSession()
        except ImportError:
            pass  # requests not installed; providers will fall back to their own sessions

    providers = []
    if cfg.primary_provider == "alpha_vantage" and cfg.alpha_vantage_api_key:
        providers.append(AlphaVantageProvider(cfg.alpha_vantage_api_key, session=audited_session))
    providers.append(YFinanceProvider(audit_network=audit_network, session=audited_session))
    manager = ProviderManager(providers, cache=cache)
    store = PortfolioStore(conn, provider=manager)
    return conn, store, manager, cfg


def generate_briefing(store: PortfolioStore, provider, out: StringIO | None = None) -> str:
    buf = out or StringIO()
    today = datetime.now().strftime("%B %d, %Y")
    buf.write(f"\n💎 DAILY BRIEFING — {today}\n")
    buf.write("═" * 50 + "\n")
    buf.write("📊 PORTFOLIO SNAPSHOT\n")
    buf.write("═" * 50 + "\n")
    value = store.value()
    buf.write(f"  Total Value: ${value['total_value']:,.2f}\n")
    if value["total_cost"]:
        direction = "↑" if value["total_gain"] >= 0 else "↓"
        buf.write(
            f"  Total Gain/Loss: {direction} ${value['total_gain']:,.2f} "
            f"({value['total_gain_percent']:.2f}%)\n"
        )
    buf.write("\n")
    positions = sorted(value["positions"], key=lambda p: p["change_percent"], reverse=True)
    gainers = [p for p in positions if p["change_percent"] > 0][:3]
    if gainers:
        buf.write("  📈 Top Gainers:\n")
        for p in gainers:
            buf.write(f"    {p['symbol']}: ↑ {p['change_percent']:.2f}% (${p['value']:,.2f})\n")
        buf.write("\n")
    buf.write("═" * 50 + "\n")
    buf.write("👀 WATCHLIST\n")
    buf.write("═" * 50 + "\n")
    for sym in store.list_watchlist():
        try:
            q = provider.get_quote(sym)
            prev = q.get("previous_close", q["price"]) or q["price"]
            chg = ((q["price"] - prev) / prev * 100) if prev else 0.0
            d = "↑" if chg > 0 else "↓" if chg < 0 else "→"
            buf.write(f"  {sym}: ${q['price']:.2f} {d} {chg:.2f}%\n")
        except Exception:  # noqa: BLE001
            buf.write(f"  {sym}: Data unavailable\n")
    buf.write("\n")
    buf.write("═" * 50 + "\n")
    buf.write("☕ Have a great trading day!\n")
    buf.write("═" * 50 + "\n")
    return buf.getvalue()


def generate_weekly(store: PortfolioStore, provider, out: StringIO | None = None) -> str:
    buf = out or StringIO()
    today = datetime.now().strftime("%B %d, %Y")
    buf.write(f"\n📈 WEEKLY PERFORMANCE SUMMARY — {today}\n\n")
    value = store.value()
    buf.write("  All Positions This Week:\n")
    for p in sorted(value["positions"], key=lambda x: x["change_percent"], reverse=True):
        buf.write(
            f"    {p['symbol']}: {p['change_percent']:+.2f}% | "
            f"${p['price']:.2f} × {p['quantity']} = ${p['value']:,.2f}\n"
        )
    buf.write("\n  Paste this into an LLM and ask: 'Rate my trading performance this week.'\n")
    buf.write(f"  Portfolio Value: ${value['total_value']:,.2f}\n")
    buf.write("═" * 50 + "\n")
    return buf.getvalue()


def _fmt_price(val: float) -> str:
    """Format a price value, showing 'N/A' for zero, missing, or NaN data."""
    if val is None:
        return "N/A"
    try:
        f = float(val)
    except (TypeError, ValueError):
        return "N/A"
    if math.isnan(f) or not f:
        return "N/A"
    return f"${f:.2f}"


def _fmt_vol(val: int | float) -> str:
    """Format volume, showing 'N/A' for zero, missing, or NaN data."""
    if val is None:
        return "N/A"
    try:
        f = float(val)
    except (TypeError, ValueError):
        return "N/A"
    if math.isnan(f) or not f:
        return "N/A"
    return str(int(f))


def generate_options(store: PortfolioStore, provider, out: StringIO | None = None) -> str:
    buf = out or StringIO()
    today = datetime.now().strftime("%B %d, %Y")
    buf.write(f"\n📊 OPTIONS DATA — {today}\n\n")
    for sym in store.list_watchlist():
        buf.write(f"═" * 50 + "\n")
        buf.write(f"🎯 {sym} OPTIONS\n")
        buf.write("═" * 50 + "\n")
        try:
            data = provider.get_options(sym)
            expirations = data.get("expirations", [])
            if not expirations:
                buf.write(f"  No options data available for {sym}.\n\n")
                continue
            buf.write(f"  Nearest Expiration: {expirations[0]}\n")
            chain = data.get("chain", {})
            for kind, label in (("calls", "CALLS (betting up)"), ("puts", "PUTS (betting down)")):
                rows = chain.get(kind, [])
                if rows:
                    buf.write(f"\n  📈 {label}:\n")
                    for r in rows:
                        buf.write(
                            f"    {_fmt_price(r['strike'])} last {_fmt_price(r['last_price'])} "
                            f"bid {_fmt_price(r['bid'])} ask {_fmt_price(r['ask'])} vol {_fmt_vol(r['volume'])}\n"
                        )
            try:
                price = provider.get_quote(sym).get("price", 0)
                buf.write(f"\n  💰 Current {sym} Price: {_fmt_price(price)}\n\n")
            except Exception:  # noqa: BLE001
                buf.write(f"\n  💰 Current {sym} Price: N/A\n\n")
        except Exception as e:  # noqa: BLE001
            buf.write(f"  Error fetching options for {sym}: {e}\n\n")
    buf.write("═" * 50 + "\n")
    buf.write("📅 Options data is delayed 15-20 minutes.\n")
    buf.write("═" * 50 + "\n")
    return buf.getvalue()


def generate_chart(store: PortfolioStore, provider, out: StringIO | None = None) -> str:
    buf = out or StringIO()
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        buf.write("\n⚠️ matplotlib is required for chart generation (`pip install matplotlib`).\n")
        return buf.getvalue()

    # Write chart to a dedicated exports folder so it doesn't get lost.
    from pathlib import Path

    exports_dir = Path.home() / ".jade" / "exports"
    exports_dir.mkdir(parents=True, exist_ok=True)

    buf.write("\n📊 Generating portfolio chart...\n")
    values: list = []
    for pos in store.list_positions():
        try:
            hist = provider.get_history(pos.symbol, period="1mo")
            closes = [h["close"] for h in hist]
            for i, c in enumerate(closes):
                if i >= len(values):
                    values.append(0.0)
                values[i] += c * pos.quantity
        except Exception:  # noqa: BLE001
            pass
    if not values:
        buf.write("  Not enough data to generate chart.\n")
        return buf.getvalue()
    plt.figure(figsize=(10, 5))
    plt.plot(range(len(values)), values, color="#7FA98C", linewidth=2)
    plt.title("Portfolio Value — Last 30 Days")
    plt.xlabel("Trading Day")
    plt.ylabel("Value (USD)")
    chart_path = exports_dir / "portfolio_chart.png"
    plt.savefig(str(chart_path), dpi=150, bbox_inches="tight")
    plt.close()
    buf.write(f"\n  Chart saved: {chart_path.resolve()}\n")
    return buf.getvalue()


def handle_input(text: str, store: PortfolioStore, provider) -> str:
    """Handle a freeform command string."""
    buf = StringIO()
    t = text.lower()
    if "--briefing" in t or "briefing" in t or "morning" in t:
        return generate_briefing(store, provider, buf)
    if "--weekly" in t or "weekly" in t or "week" in t:
        return generate_weekly(store, provider, buf)
    if "--options" in t or "options" in t or "strike" in t:
        return generate_options(store, provider, buf)
    if "--chart" in t or "chart" in t:
        return generate_chart(store, provider, buf)
    if "help" in t or "?" in t:
        buf.write("💎 **Jade Commands:**\n")
        buf.write("  • `briefing` — Daily financial snapshot\n")
        buf.write("  • `weekly` — Weekly performance analysis\n")
        buf.write("  • `options` — Options data for watchlist\n")
        buf.write("  • `chart` — Generate 30-day portfolio chart\n")
        buf.write("  • `add [SYMBOL] [QTY]` — Add a position\n")
        buf.write("  • `remove [SYMBOL]` — Remove a position\n")
        buf.write("  • `list` — List all positions\n")
        buf.write("  • `watch [SYMBOL]` — Add to watchlist\n")
        buf.write("  • `unwatch [SYMBOL]` — Remove from watchlist\n")
        return buf.getvalue()
    # --- Mutating Commands (Add / Remove / Watch) ---
    if "add " in t:
        parts = text.split()
        if len(parts) >= 2:
            symbol = parts[1].upper()
            qty = float(parts[2]) if len(parts) > 2 else 1
            store.add_position(symbol, qty)
            return f"Added {symbol} (Qty: {qty})"

    if "remove " in t:
        parts = text.split()
        if len(parts) >= 2:
            symbol = parts[1].upper()
            store.remove_position(symbol)
            return f"Removed {symbol}"

    if "watch " in t:
        parts = text.split()
        if len(parts) >= 2:
            symbol = parts[1].upper()
            store.add_watch(symbol)
            return f"Now watching {symbol}"

    if "unwatch " in t:
        parts = text.split()
        if len(parts) >= 2:
            symbol = parts[1].upper()
            store.remove_watch(symbol)
            return f"Stopped watching {symbol}"

    if "list" in t:
        value = store.value()
        buf.write("💎 **Portfolio:**\n")
        for p in value["positions"]:
            buf.write(f"  {p['symbol']}: {p['quantity']} shares @ ${p['price']:.2f}\n")
        if not value["positions"]:
            buf.write("  *No positions added yet.*\n")
        return buf.getvalue()

    # Default: quick financial check
    buf.write(f"\n💎 Quick Financial Check — {datetime.now().strftime('%B %d, %Y')}\n")
    value = store.value()
    for p in value["positions"][:5]:
        buf.write(f"  {p['symbol']}: ${p['price']:.2f} ({p['quantity']} shares = ${p['value']:.2f})\n")
    buf.write(f"\n**Total (Top 5):** ${value['total_value']:,.2f}\n")
    buf.write("\n_Type `help` for more commands._\n")
    return buf.getvalue()


def run_as_script(argv: list[str]) -> int:
    """Entry used by ``jade.py`` (Big Boss) and ``jade`` command default path."""
    cfg = JadeConfig.load()
    conn, store, provider, _ = build_context(cfg)
    if len(argv) > 1:
        text = " ".join(argv[1:])
        try:
            sys.stdout.write(handle_input(text, store, provider))
        except Exception as e:  # noqa: BLE001
            sys.stdout.write(f"❌ Error running Jade: {e}\n")
        return 0
    # Interactive fallback
    sys.stdout.write(f"\n💎 Jade — {datetime.now().strftime('%Y-%m-%d')}\n")
    sys.stdout.write(generate_briefing(store, provider))
    return 0
