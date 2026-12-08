# Jade 1.0

> Jade is a local-first personal finance application for people who want their financial data to stay on their machine. It records transactions, investments, debts, subscriptions, and wishlists in a SQLite database, and an optional AI assistant answers questions through read-only tools. Jade runs as a command line program, a terminal interface, or a web dashboard bound to 127.0.0.1.
>
> Current version: 1.0 | License: Apache 2.0 | Status: Active

## Features

- **Local-first storage:** Financial data stays in `~/.jade/jade.db`; no account and no cloud sync are required. See [Getting started](./docs/getting_started.md#7-where-files-live).
- **Three interfaces:** The CLI, the Textual terminal dashboard (`jade tui`), and the web dashboard (`jade web`) each work on their own.
- **Read-only AI assistant:** 12 registered tools answer questions from local data, and 14 provider adapters support hosted models and local Ollama. Destructive requests are refused before any tool runs.
- **Transactions and CSV:** Signed income and expenses import from CSV, validate before writing, and export back to CSV without losing data.
- **Portfolio and charts:** Positions, watchlists, price history, and a 30-day chart. Web charts are inline SVG generated from local data, so they render offline.
- **Debt, metrics, and net worth:** Debt summaries, seven headline financial measures, and a net worth view with user-maintained asset buckets and dated snapshots.
- **Currency conversion:** Exchange rates from Frankfurter with exchangerate.fun as fallback, cached for one hour.
- **Machine learning:** 77 seed categorisation rules, a trained Naive Bayes categoriser, and Isolation Forest anomaly detection.
- **Subscriptions and wishlists:** Add, edit, delete, and export records directly in the web dashboard.

The assistant has no write access to the database. It can be used without an API key; in that case it answers from local tools and reports a Not Configured model status.

## Quick Start

1. **Prerequisites:** Python 3.10 or newer with pip. Keep port 8000 free if you plan to use the web dashboard.
2. **Open a terminal in the repository root.**
3. **Install the package:**
   ```bash
   python -m pip install -e .
   ```
   This installs the CLI, both graphical interfaces, the provider adapters, scikit-learn, matplotlib, and the web form parser. No extra install is needed for categorisation or anomaly detection.
4. **Create the configuration:**
   ```bash
   jade config --init
   ```
   This writes `~/.jade/config.toml` with defaults. The database is created on first use.
5. **Optional, configure a model:**
   ```bash
   jade ai setup --provider openai --key YOUR_API_KEY
   ```
   Ollama needs no key. Skip this step to use the assistant with local tools only.
6. **Ask a question:**
   ```bash
   jade ask "what is my net worth?"
   ```
   The answer contains a locally calculated figure followed by a financial advice disclaimer. If no data exists yet, import a CSV first.
7. **Verify the interfaces:** Run `jade tui` for the terminal dashboard or `jade web` for the web dashboard, then open `http://127.0.0.1:8000`. The web page loads on the Dashboard tab and the sidebar switches between views.

If a command fails, check [Troubleshooting](./docs/troubleshooting.md) before opening an issue.

## Requirements

| Requirement | Minimum | Recommended | Notes |
| --- | --- | --- | --- |
| Python | 3.10 | 3.11 or 3.12 | The package declares `>=3.10`; the optional `ml` extra needs 3.12 or newer |
| Operating system | Any OS with supported Python | Same | Developed and tested on Windows; no OS-specific services are required |
| Port 8000 | Free when using the web dashboard | Same | `jade web` binds to `127.0.0.1:8000` |
| Disk space | Varies with transaction history | Same | The database and cached prices grow with recorded data |

### External services

- Yahoo Finance supplies market quotes through yfinance. Cached prices and cost basis are used when quotes are unavailable.
- Frankfurter supplies exchange rates, with exchangerate.fun as fallback. These services are contacted only by `jade convert`.
- Model providers are optional. Hosted providers need an API key; Ollama runs locally.
- No account, telemetry endpoint, or remote error-reporting service is required.

## Installation

### Editable install

From the repository root:

```bash
python -m pip install -e .
```

### Optional extras

```bash
python -m pip install -e ".[test]"   # pytest, pytest-asyncio, httpx
python -m pip install -e ".[ml]"     # pandas-ta; Python 3.12 or newer
```

The `ml` extra adds technical indicators from pandas-ta. Categorisation and Isolation Forest are already in the core install. Other extras cover chat alerts and the Alpha Vantage adapter; see `pyproject.toml`.

### Verifying the install

```bash
jade --help
```

The command exits successfully and lists 23 subcommands, from `briefing` through `train-anomaly`.

## Configuration

Settings live in `~/.jade/config.toml`, created by `jade config --init`. No setting is required to start. Secrets resolve in this order: environment variables, the system keyring under service `jade`, then `~/.jade/keys.enc`.

The repository's `.env.example` lists every supported variable. A minimal file for one hosted provider looks like this:

```bash
OPENAI_API_KEY=your-key-here
```

| Key | Default | Purpose |
| --- | --- | --- |
| `database.path` | `~/.jade/jade.db` | Location of the financial database |
| `network.enforce_https` | `true` | Blocks plaintext outbound requests except to allowed localhost services |
| `network.allow_localhost_http` | `true` | Permits local Ollama and the web dashboard |
| `ai.provider` | `openrouter` | Provider tried first by the assistant |
| `ai.model` | `openai/gpt-4o-mini` | Model id sent to that provider; any local model id is accepted |
| `ai.monthly_budget_usd` | `10.0` | Spending cap applied before a provider call |
| `user.annual_income` | `0.0` | Base for debt-to-income, savings rate, and expense ratio |
| `currency.cache_ttl_seconds` | `3600` | How long exchange rates are reused |

Read a value with `jade config --get network.enforce_https` and change it with `jade config --set network.enforce_https false`. Restart interfaces after editing the file. Key values are never written to this file and are never returned by the web settings page.

## Usage

### Basic usage

```bash
jade ask "what is my net worth?"
```

Jade calculates the answer from local data, runs the action guardrail first, and appends a financial advice disclaimer. A request such as `jade ask "delete my transactions"` is refused before any tool runs. Run `jade ask` without a question for an interactive exchange; each question is handled independently and no history is stored on disk.

### Common workflows

#### Import and export transactions

```bash
jade import expenses expenses.csv
jade export expenses export.csv
```

The importer detects common header names, skips duplicates, and validates every row before writing. A file with missing required columns leaves the database unchanged.

#### Record debt and inspect measures

```bash
jade debt add "Student loan" 12000 --payment 120
jade metrics
```

`jade metrics` prints seven measures. Anything that cannot be calculated prints `no data`.

#### Manage data in the web dashboard

```bash
jade web
```

Open `http://127.0.0.1:8000`. Dashboard shows spending, portfolio performance, allocation, and recent transactions. Spending includes a card for training Isolation Forest and checking an amount. Net Worth records a dated snapshot whenever it opens, so the history line grows over time. Subscriptions, wishlists, assets, and the selected AI provider and model are managed from their own views. The server binds to loopback only; exposing it to a network needs a separate security review.

### Command summary

| Command | Purpose | Example |
| --- | --- | --- |
| `jade import` / `jade export` | CSV import and export | `jade import holdings holdings.csv` |
| `jade add` / `jade list` / `jade watch` | Portfolio positions and watchlist | `jade add AAPL 10 --cost 150.00` |
| `jade debt` / `jade metrics` | Debt tracking and financial measures | `jade metrics` |
| `jade convert` | Currency conversion | `jade convert 100 USD EUR` |
| `jade ml` / `jade train-anomaly` | Train and inspect local models | `jade ml status` |
| `jade ask` | Assistant question | `jade ask "spending by category"` |
| `jade config` / `jade ai` | Settings and provider credentials | `jade ai status` |
| `jade tui` / `jade web` | Graphical interfaces | `jade web` |

See [CLI commands](./docs/cli_commands.md) for the full reference and [Getting started](./docs/getting_started.md) for a guided first run.

## Privacy and local data

All financial data stays in `~/.jade/jade.db`. Structured logs go to `~/.jade/logs.sqlite`, and unexpected exceptions are written as JSON files under `~/.jade/errors/`. Nothing is transmitted from the error reporter. Outbound HTTP passes through a session that enforces HTTPS and a fixed host allowlist; localhost HTTP is limited to the Ollama endpoint and the web dashboard. Model providers receive only the prompt text you generate through `jade ask`; tool results are computed locally.

## Documentation

| Document | What it covers |
| --- | --- |
| [Getting started](./docs/getting_started.md) | Installation, configuration, and first question |
| [CLI commands](./docs/cli_commands.md) | Reference for every CLI command |
| [Troubleshooting](./docs/troubleshooting.md) | Common failures and how to resolve them |
| [Architecture](./docs/ARCHITECTURE.md) | Components, data flow, and storage layout |
| [Expense Classification](./docs/expense-classification.md) | Seed rules, TF-IDF and Naive Bayes categorisation |
| [Isolation Forest](./docs/isolation-forest.md) | Transaction and volume anomaly detection |

## Project structure

```text
jade/
  jade/            # Application package: CLI, TUI, web, AI, ML, storage
  tests/           # pytest suite
  docs/            # User and architecture guides
  config/          # Example configuration and environment template
  .env.example     # Supported environment variables
  pyproject.toml   # Dependencies, entry point, and tool settings
```

## Contributing

1. Read [Getting started](./docs/getting_started.md) and run the suite with `python -m pytest -q` before changing code.
2. Branch from `main`, keep changes focused, and add tests for new behaviour.
3. Run `ruff check` on the files you touch.
4. Update the affected documentation in the same change.
5. Do not push directly to `main` without explicit approval.

## License

Apache License 2.0. The full text is in `LICENSE` at the repository root.
