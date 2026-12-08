# CLI commands

Every command is available through `jade`. Run `jade --help` for the current parser output, or `jade COMMAND --help` for a subcommand.

## Global option

| Option | Effect |
| --- | --- |
| `--audit-network` | Logs outbound HTTP requests with credentials redacted to `~/.jade/network_audit.log`. |

## Portfolio and reports

| Command | Purpose |
| --- | --- |
| `jade briefing` | Print a daily portfolio and watchlist summary. |
| `jade weekly` | Print a weekly performance summary. |
| `jade options` | Print option chains for watchlist symbols. |
| `jade chart` | Render a 30-day portfolio chart to `~/.jade/exports`. |
| `jade add SYMBOL QTY [--cost PRICE] [--date DATE] [--portfolio NAME]` | Add or update a position. |
| `jade remove SYMBOL [--portfolio NAME]` | Remove a position. |
| `jade list` | List positions. |
| `jade watch SYMBOL` | Add a symbol to the default watchlist. |
| `jade unwatch SYMBOL` | Remove a symbol from the default watchlist. |
| `jade alert [SYMBOL] [above\|below\|pct_change\|volume_spike] [THRESHOLD] [--channel NAME]` | Create a price alert. |
| `jade alert --list` | List alerts. |
| `jade alert --remove ID` | Remove an alert. |

## Money data

| Command | Purpose |
| --- | --- |
| `jade import holdings CSV [--portfolio NAME]` | Import positions. Existing symbols are updated. |
| `jade import expenses CSV` | Import expenses, skipping duplicates. |
| `jade import wishlist CSV --list NAME` | Import wishlist items. |
| `jade export expenses CSV` | Export expenses in a re-importable format. |
| `jade debt add NAME BALANCE [--creditor TEXT] [--rate PCT] [--payment AMOUNT] [--due DATE]` | Add a debt. |
| `jade debt list` | List active debts. |
| `jade debt summary [--annual-income AMOUNT]` | Show total debt, monthly payments, and debt-to-income. |
| `jade metrics` | Print the seven financial metrics. |
| `jade convert AMOUNT BASE QUOTE` | Convert between currencies using cached public rates. |
| `jade wishlist create NAME` | Prepare a named wishlist. |
| `jade wishlist add NAME ITEM [--price AMOUNT] [--url URL]` | Add an item. |
| `jade wishlist view [NAME]` | View one list or all lists. |
| `jade wishlist buy NAME ITEM` | Mark an item as bought. |
| `jade wishlist import NAME CSV` | Import items into a list. |

## Assistant and configuration

| Command | Purpose |
| --- | --- |
| `jade ai setup [--provider NAME] [--key KEY]` | Store a provider key. Prompts when arguments are omitted. |
| `jade ai status` | Show which providers are configured. |
| `jade ask [QUESTION] [--interactive]` | Ask one question or start the interactive loop. |
| `jade config [--init] [--force] [--path PATH] [--get KEY] [--set KEY VALUE]` | Read, create, or change TOML settings. |
| `jade config --get ai.monthly_budget_usd` | Example of reading a nested setting. |

## Interfaces and machine learning

| Command | Purpose |
| --- | --- |
| `jade tui` | Launch the Textual terminal dashboard. |
| `jade web` | Launch the FastAPI web dashboard on `127.0.0.1:8000`. |
| `jade ml status` | Show categorizer state and seed rule count, transaction anomaly state, and trained volume symbols. |
| `jade ml retrain categorizer` | Train the categorizer on labeled expenses. 20 or more labels recommended; an explicit retrain fits smaller sets when at least 2 rows span at least 2 categories. |
| `jade ml retrain transaction-anomaly` | Train the transaction Isolation Forest on the past year of expenses. Needs at least 10 clean expense rows. |
| `jade ml retrain volume-anomaly --symbol SYMBOL` | Train a volume anomaly model from stored price history. |
| `jade train-anomaly --symbol SYMBOL [--period 1y]` | Train a volume anomaly model from provider history. |

## Output conventions

Commands print plain text. Values that cannot be calculated appear as `no data` in metrics and as `N/A` in formatted price and volume fields. Errors go to standard error with a non-zero exit code. Import failures with missing required columns leave the database unchanged.

Destructive assistant requests are refused before any tool call. Error reports are written locally under `~/.jade/errors/` and are never transmitted.
