# Troubleshooting

This page covers the failures users see most often. Commands write diagnostics to standard error and return a non-zero exit code when they cannot complete.

## The assistant says Not Configured

`jade ask` shows this status when no model provider has a key. Local tools still answer, so the response can include figures without model-written prose. Store a credential with `jade ai setup --provider NAME --key KEY` and confirm with `jade ai status`. Ollama needs no remote key and is reachable at `http://localhost:11434` by default.

Saved providers and model ids appear again after a restart. In the web app, open Settings to confirm the provider and model; the model field accepts any id, including local models that are not suggested.

Some models answer with tool-call markup instead of prose. Jade asks for plain text and detects that markup, then answers from the validated local tool result instead. The response is a short formatted fact, never raw XML.

## Network Unavailable or Temp Unavailable

Network Unavailable means the request failed at the connection level. Check DNS, proxy settings, and whether the provider host is on the allowlist in `~/.jade/config.toml`. Temp Unavailable means the provider answered with a rate limit or a server error. The provider chain places that provider in cooldown for 30 to 120 seconds and tries the next configured provider.

A rejected credential is a separate state. Authentication errors stop the chain immediately; Jade does not silently fall back to another provider when a key is wrong.

## Keyring locked or unavailable

When the system keyring cannot be opened, `KeyManager` writes an encrypted fallback to `~/.jade/keys.enc`. That file needs a master passphrase from `JADE_KEYSTORE_PASSPHRASE` or the `keystore_passphrase` keyring entry. Export the variable before running `jade ai setup` to avoid an interactive prompt. Unlocking your operating system keyring restores the normal path.

A locked key store does not stop Jade from starting. Stored keys are treated as unavailable until the passphrase is supplied, and the assistant shows the Not Configured state. Saving a new key while the store is locked reports the passphrase requirement instead of writing the key.

## Import reports missing columns

The importer requires a date and an amount column for expenses, and a symbol and quantity column for holdings. Header names are matched case-insensitively after removing punctuation and spaces, so `Transaction Date`, `transaction_date`, and `date` all work. When a required column is absent, Jade names it and writes nothing. Fix the header and run the command again.

Duplicate expense rows are skipped. Export with `jade export expenses` to produce a file that imports cleanly.

## CSV files are large

The importer reads rows in batches of 1000 and inserts each batch inside a savepoint. A malformed row rolls the whole import back. Memory use stays bounded by the batch size rather than the file size.

## Categorizer is not trained

Fresh installations use 77 seed rules. The model trains when at least 20 expense rows carry a real category and retrains after 50 new labels. Run `jade ml status` to see the label count, then `jade ml retrain categorizer`. The explicit retrain command can fit smaller sets (at least 2 rows spanning at least 2 categories), with 20 or more rows recommended. Training uses scikit-learn, part of a normal install; if it is missing from the active interpreter, run `pip install -e .` there.

## Anomaly model is missing

`jade ml retrain volume-anomaly --symbol AAPL` needs at least 10 price-history rows for the symbol within the past year. The transaction anomaly detector uses one year of expense transactions and reports anomalies from amount, date, and category features; train it from the CLI with `jade ml retrain transaction-anomaly`. `jade ml status` shows the state of the categorizer, the transaction detector, and every trained volume symbol.

## Metrics show no data

A metric prints `no data` when its inputs are missing. Savings rate and expense ratio need income for the current month. Emergency fund months need monthly expenses. Investment returns need a cost basis. Debt-to-income needs a current monthly payment and annual income.

## The web dashboard does not load

`jade web` binds to `127.0.0.1:8000`. Open `http://127.0.0.1:8000` in the same machine. If the port is in use, start the server from Python with a different port. The Assistant, Debt, Metrics, Wishlist, and Convert views are in the sidebar. Web exchanges stay in browser memory and disappear on reload.

## Error reports

Unexpected exceptions are saved as JSON under `~/.jade/errors/error_YYYYMMDD_HHMMSS.json`. Each file contains the exception type, a redacted message, a redacted traceback, context, and the application version. The reporter makes no network calls. Attach the relevant file when reporting a problem, after checking it for account identifiers you do not want to share.

## Migration from the beta

Opening a beta database with Jade 1.0 copies `expenses` rows into `transactions` as negative amounts with `type='expense'`. Row ids and category text are preserved, and the legacy table stays in place. Run `jade metrics` afterwards to confirm the data reads correctly.
