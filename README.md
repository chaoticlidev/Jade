# 💎 Jade — Local-First AI Financial Assistant

![🔒 No Data Exfiltration (Verified)](https://github.com/user/jade/actions/workflows/network-audit.yml/badge.svg)

Jade is a local-first, general-purpose financial assistant. It evolved from
"Stock Tracker", a single-user Notion-based price logger, into a modular Python
application that stores your data in a local SQLite database (optionally
encrypted with SQLCipher) and pulls market data from Alpha Vantage and
yfinance.

## Features

- **Local-first storage** — SQLite database, no required cloud accounts.
- **Pluggable data providers** — Alpha Vantage (optional API key) with yfinance fallback.
- **Portfolio tracking** — positions, live valuation, gain/loss, allocations.
- **Performance analytics** — daily/weekly/monthly returns, Sharpe ratio, max drawdown.
- **ML anomaly detector** — Isolation Forest volume anomaly detection with model persistence (Z-score fallback preserved).
- **Options scanner** — filters call options by open interest, volume, and bid/ask spread.
- **Budgeting** — expense tracking with rule-based + optional Ollama categorization.
- **Alerts** — price/percent-change/volume alerts with terminal & Telegram channels.
- **Reports** — CSV / Markdown / HTML export for portfolio, spending, and net worth.
- **AI queries** — natural-language questions against your local data via Ollama.
- **Interfaces** — a Bloomberg-style Textual TUI and a FastAPI web dashboard.
- **Data retention** — automated thinning/cleanup policies.

## Quick Start

### Prerequisites

- Python 3.10+
- (Optional) Alpha Vantage API key for the primary provider
- (Optional) Ollama for AI features
- (Optional) `pysqlcipher3` for an encrypted database

### Installation

```bash
cd jade
pip install -e .
```

### Configuration

Copy the example environment file and adjust:

```bash
cp config/example.env .env
# edit .env and config/jade.toml as needed
```

`jade.toml` lives at `~/.jade/config.toml` by default (override with `JADE_CONFIG`).

### First run

```bash
jade add AAPL 10 --cost 150      # add a position
jade watch NVDA                  # add to the watchlist
jade briefing                    # daily portfolio snapshot
jade tui                         # launch the Textual dashboard
jade web                         # launch the FastAPI web dashboard (http://127.0.0.1:8000)
```

## Usage Examples

```bash
jade add TSLA 5 --cost 200 --date 2024-01-01
jade list
jade weekly
jade options
jade chart
jade alert AAPL above 250 --channel terminal
jade import holdings positions.csv
```

When invoked by **Big Boss** (`jade.py`), Jade accepts a freeform string such as
`"morning briefing"` or `"stock options"` and responds in the appropriate mode.

## Data Sources

| Source | Library | Notes |
|--------|---------|-------|
| yfinance | `yfinance` | Default fallback, no key required |
| Alpha Vantage | `alpha-vantage` | Set `ALPHA_VANTAGE_API_KEY` and `primary_provider = alpha_vantage` |

## Architecture

```
jade/
├── jade/                   # the package (importable as `jade`)
│   ├── cli.py              # shared reporting logic
│   ├── config.py           # TOML + env configuration
│   ├── main.py             # CLI entry point
│   ├── database/           # SQLite / SQLCipher connection, schema, retention
│   ├── data/               # providers, cache, CSV importers
│   ├── portfolio/          # tracker, analysis, goals, options scanner
│   ├── budget/             # expense tracking, categorizer, reports
│   ├── alerts/             # rules engine, scheduler, channels
│   ├── reports/            # generator + CSV/Markdown/HTML formatters
│   ├── ai/                 # Ollama client, NL queries, insights
│   ├── ml/                 # Isolation Forest anomaly detector
│   ├── network/            # network audit logging
│   ├── tui/                # Textual dashboard
│   └── web/                # FastAPI app
├── config/                 # jade.toml, example.env
├── tests/                  # pytest suite
├── jade_cli.py             # legacy-compatible launcher
├── pyproject.toml
└── README.md
```

> **Note:** `jade_cli.py` is the legacy-compatible launcher. The main entry
> point is `jade.main` (installed as the `jade` console script).

## Testing

```bash
python -m pytest tests -v
```

## License

MIT (see repository license).
