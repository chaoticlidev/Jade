# Getting started

This guide takes a fresh installation to a first answer from the assistant. It assumes Python 3.10 or newer and a terminal.

## 1. Install Jade

From the repository root:

```bash
python -m pip install -e .
python -m pip install -e ".[ml,test]"
```

The first command installs the CLI, web server, provider adapters, encryption libraries, matplotlib for charts, scikit-learn for categorization and anomaly detection, and the form parser used by the web upload routes. The `ml` extra adds pandas-ta for technical indicators. The `test` extra installs pytest, pytest-asyncio, and httpx.

Check the install with `jade --help`. The command exits successfully and prints the full subcommand list.

## 2. Create the configuration

```bash
jade config --init
```

This writes `~/.jade/config.toml` with defaults. Read a setting with `jade config --get network.enforce_https` and change one with `jade config --set network.enforce_https false`. A malformed file produces an error naming the path, and no setting is applied.

The database is created on first use at `~/.jade/jade.db`. If you are upgrading from the beta, the migration copies the old expense rows into the signed `transactions` table and keeps the original table for safety.

## 3. Configure an AI provider

```bash
jade ai setup --provider openai --key YOUR_API_KEY
```

Supported provider names are printed by `jade ai setup --help`: openai, openrouter, anthropic, deepseek, nvidia, glm, kimi, qwen, mistral, google, groq, ant_ling, custom, and ollama. Hosted providers need a key. Ollama runs locally and needs no key; set `OLLAMA_URL` if it is not at `http://localhost:11434`.

The setup command stores the key in the system keyring. When no keyring is available it writes `~/.jade/keys.enc` and asks for a master passphrase. Set `JADE_KEYSTORE_PASSPHRASE` in your environment to avoid an interactive prompt. The key value is never printed.

Check what is configured with `jade ai status`. An empty chain reports `no data`.

You can skip this step. The assistant still answers from local tools and shows a Not Configured status instead of model-written prose.

## 4. Ask a question

```bash
jade ask "what is my net worth?"
```

The answer includes the locally calculated figure and a short disclaimer. Destructive requests are refused before any tool runs:

```bash
jade ask "delete my transactions"
```

This prints a blocked message. The assistant has read-only access to your data.

For a conversation, run `jade ask` without a question and type `exit` to quit. Every question is handled on its own; the assistant does not remember earlier exchanges.

## 5. Add data

Import a CSV of expenses or holdings:

```bash
jade import expenses expenses.csv
jade import holdings holdings.csv
```

The importer detects common header names, skips duplicate rows, and reports missing required columns without writing anything. Export the expense records again with `jade export expenses export.csv`.

Record a debt and inspect the summary:

```bash
jade debt add "Student loan" 12000 --payment 120
jade debt summary --annual-income 60000
```

See all seven headline measures with `jade metrics`. Values that cannot be calculated print `no data`.

## 6. Use the graphical interfaces

```bash
jade tui
jade web
```

The TUI opens on the dashboard. Press `a` for the Assistant screen, `n` for the transaction anomaly screen, `?` for help there, and `esc` to return. The web interface serves at `http://127.0.0.1:8000`. Its sidebar has Assistant, Debt, Metrics, Subscriptions, Wishlist, and Convert views, plus the main Dashboard, Portfolio, Spending, and Net Worth pages.

In the web app, Dashboard shows spending, performance, allocation, and recent transaction charts. Spending shows top merchants and category split, plus a card for training the Isolation Forest and checking an amount against it. Net Worth records a dated snapshot when opened, so its history line grows over time. Assets such as Real Estate and Retirement are entered on the Net Worth page. Subscriptions and wishlists can be added, edited, and deleted from their tables, and wishlists can be exported as CSV. The Debt page has an Annual Income field. That income feeds debt-to-income, savings rate, and expense ratio; when it is empty, Jade derives a monthly figure from recorded income transactions. The Settings page stores provider keys locally and persists the selected provider and any model id you type. Suggested model ids are optional. No key value is shown after it is saved. The Assistant page has a Clear session button with a confirmation dialog; history is never stored on disk.

## 7. Where files live

| Path | Contents |
| --- | --- |
| `~/.jade/config.toml` | Settings |
| `~/.jade/jade.db` | Financial data |
| `~/.jade/keys.enc` | Encrypted fallback key store |
| `~/.jade/logs.sqlite` | Structured event log |
| `~/.jade/errors/` | Local JSON error reports |
| `~/.jade/models/` | Trained categorizer and anomaly models |
| `~/.jade/fx_cache.json` | Cached exchange rates |

No file outside these directories is written by normal operation. See `docs/troubleshooting.md` when a command fails.
