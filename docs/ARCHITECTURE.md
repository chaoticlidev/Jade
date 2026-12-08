# Jade architecture

Jade is a local-first Python application. SQLite is the source of truth, network access is allowlisted, and the AI layer reads data only through a registered tool registry.

## Components

| Package | Responsibility |
| --- | --- |
| `jade.database` | Connections, schema statements, beta migration, retention. |
| `jade.config` | TOML defaults, loading, writing, and typed settings. |
| `jade.security` | Passphrase encryption, key resolution, encrypted fallback store. |
| `jade.network` | `SecureSession`, `SecureAuditedSession`, audit log, host matching. |
| `jade.data` | Market data providers, cache, CSV import and export. |
| `jade.debt`, `jade.metrics`, `jade.wishlist`, `jade.currency` | Core financial features. |
| `jade.ai` | Provider chain, tools, guardrails, assistant, failure classification. |
| `jade.ml` | Seed rules, categorizer, transaction and volume anomaly detectors. |
| `jade.cli`, `jade.main` | Shared context and command-line dispatch. |
| `jade.tui`, `jade.web` | Textual dashboard and FastAPI web dashboard. |
| `jade.error_reporting`, `jade.logging_setup`, `jade.formatting` | Local reports, structured logs, display formatting. |

## Data flow

```text
CLI / TUI / web
      |
      +--> build_context --> SQLite connection --> init_schema/migrate
      |                  \--> market providers --> SecureSession
      |
      +--> Assistant --> action guardrail --> tool registry --> ToolValidator
      |                       |                    |
      |                       |                    +--> SQLite queries
      |                       +--> provider chain (optional prose)
      |
      +--> metrics / debt / wishlist / convert --> local logic
```

Every tool call is validated before execution. Unknown arguments are rejected, values are coerced to the declared types, and defaults are filled. A tool exception becomes `success=False` instead of escaping into the UI.

## Storage

Internal schema version is 2. The beta schema is version 1. Migration copies `expenses` rows into `transactions` with `amount = -abs(original)` and `type='expense'`, preserving ids and leaving the legacy table in place.

| Table | Purpose |
| --- | --- |
| `transactions` | Signed income and expenses, with category, description, and account. |
| `portfolio_positions`, `price_history`, `watchlists` | Holdings, price series, and watchlists. |
| `net_worth_snapshots` | Recorded snapshots for `/api/net-worth`. |
| `debts`, `wishlists` | Debt balances and wishlist items. |
| `alerts` | Price alert rules. |
| `schema_version` | Applied internal schema version. |

`goals` is created on demand by the goal tracker. Logs, error reports, models, cached rates, and the encrypted key store live under `~/.jade/` outside the database.

## Provider chain

Fourteen adapters are registered: openai, anthropic, deepseek, nvidia, glm, kimi, qwen, mistral, openrouter, google, groq, ant_ling, ollama, and custom. Each adapter builds a `SecureSession` restricted to its own host. The chain applies in-memory cooldowns from the schedule 30, 40, 50, 60, and 120 seconds, a 60-second rolling rate limiter, and a cost tracker with a UTC monthly period.

Authentication failures stop the chain. Other failures are classified as not configured, network unavailable, or temporarily unavailable, then the next provider is tried. When every provider fails, `AllProvidersUnavailable` carries the attempt list.

## Tools and guardrails

The registry contains 12 read-only tools covering net worth, transaction history, expenses, income, category totals, portfolio value, positions, watchlists, goals, debts, and wishlists. `AIGuardrails` has three policies: capability rejects unknown and mutating tools, action denies destructive verbs and confirms change verbs, and content caps output at 5000 characters with a standing disclaimer. `allowed_tools()` supplies the JSON schema embedded in the system prompt.

## Machine learning

Seed rules provide 77 keyword mappings for cold-start categorization. `ExpenseCategorizer` trains TF-IDF plus MultinomialNB once 20 labeled expenses exist and retrains after 50 new labels. It uses seed rules whenever confidence is below 0.6.

`TransactionAnomalyDetector` trains an Isolation Forest on one year of expense transactions using amount, day of week, month, and one-hot category features. A DataFrame gives the estimator real feature names, and inference aligns its vector to `feature_names_in_`. `VolumeAnomalyDetector` and `train_volume_anomaly` handle volume anomalies from price history. See [Expense Classification](./expense-classification.md) and [Isolation Forest](./isolation-forest.md) for implementation detail, configuration, and limits. The CLI trains all three models (`jade ml retrain categorizer`, `jade ml retrain transaction-anomaly`, `jade ml retrain volume-anomaly --symbol SYMBOL`), and `jade ml status` reports the state of each, including the trained volume symbols.

## Interfaces

The CLI exposes configuration, finance, import/export, assistant, ML, and dashboard commands. The TUI has dashboard, portfolio, budget, settings, and assistant screens. The web app mounts routers for portfolio, expenses, goals, imports, net worth, finance, and assistant. Its assistant history is browser memory only, capped at five exchanges; the server stores no conversation state.

## Security boundaries

`SecureSession` permits HTTPS only, except HTTP on localhost, and matches hosts by exact name or dot-suffix. Credentials resolve from environment variables, then the system keyring, then an encrypted file derived with PBKDF2-HMAC-SHA256 at 600,000 iterations. No application key is hardcoded. Error reports and structured logs stay on disk, with credential-shaped text redacted before writing.
