# Isolation Forest

> Status: Stable | Since: v1.0 | Last updated: 12-08-2026
> Owner files: `jade/ml/transaction_anomaly.py:1`, `jade/ml/anomaly.py:1`, `jade/web/routes/anomalies.py:1`
> Related: [ARCHITECTURE.md#machine-learning](./ARCHITECTURE.md#machine-learning) · [CLI commands](./cli_commands.md#interfaces-and-machine-learning) · [Expense Classification](./expense-classification.md)

## 1. Overview

Jade runs Isolation Forest in two detectors that share an estimator and nothing else. `TransactionAnomalyDetector` scores a prospective expense (amount, category, date) against a year of stored expenses. `VolumeAnomalyDetector` scores a single trading volume against recent volumes for one symbol. Each detector trains its own model, saves its own pickle, and reports its own score scale.

- **Users:** Anyone reviewing an unusually large charge in the web Spending view or the TUI (press `n`), and anyone checking whether a symbol volume is out of line from the CLI.
- **Value:** Flagging happens locally, offline, against your own history. No transaction leaves the machine for scoring.
- **Scope:** Transaction detection reads the `transactions` table and the model file `~/.jade/models/transaction_anomaly.pkl`. Volume detection reads stored `price_history` rows or provider history for one symbol and saves `~/.jade/models/volume_anomaly_{SYMBOL}.pkl`. Neither detector writes flags back to the database. Both return a verdict plus a numeric score for the caller to display or log.
- **Status notes:** Stable. Untrained detectors return a safe default instead of raising, so interfaces can render a "train first" state.

| Detector | Features | Default contamination | Minimum samples | Extra rule |
| --- | --- | --- | --- | --- |
| `TransactionAnomalyDetector` (`jade/ml/transaction_anomaly.py:26`) | Amount, day of week, month, one-hot category | 0.1 | 10 expenses in the lookback window | Amounts over 3 times the training maximum flag automatically |
| `VolumeAnomalyDetector` (`jade/ml/anomaly.py:21`) | Volume only, one column | 0.05 | 10 clean volumes | None |

## 2. Implementation

### 2.1 Flow

Transaction training, in `TransactionAnomalyDetector.train()` at `jade/ml/transaction_anomaly.py:140`:

1. Compute the cutoff date from the injected clock minus `lookback_days` (default 365) (`jade/ml/transaction_anomaly.py:155`).
2. Select expense rows at or after the cutoff (`jade/ml/transaction_anomaly.py:157`), keep finite positive amounts (`jade/ml/transaction_anomaly.py:159`), and refuse to fit below 10 clean rows (`jade/ml/transaction_anomaly.py:166`).
3. Build one feature dict per row (`jade/ml/transaction_anomaly.py:173`), order the columns, and fit on a pandas DataFrame so scikit-learn records real feature names (`jade/ml/transaction_anomaly.py:129`).
4. Record the amount ceiling at 3 times the largest training amount (`jade/ml/transaction_anomaly.py:193`), then save (`jade/ml/transaction_anomaly.py:192`).

Transaction scoring, in `detect_anomaly()` at `jade/ml/transaction_anomaly.py:206`, rebuilds the test vector in the exact order of the fitted model's `feature_names_in_` (`jade/ml/transaction_anomaly.py:213`). The verdict is anomaly when `predict` returns -1 or the amount exceeds the ceiling (`jade/ml/transaction_anomaly.py:222`).

Volume training fits a single-column matrix of cleaned volumes (`jade/ml/anomaly.py:94`) with the same estimator settings. `train_volume_anomaly()` loads those volumes from `price_history` inside a lookback window instead of a provider (`jade/ml/anomaly.py:152`).

```text
transactions (365 days) -> clean -> features -> IsolationForest -> pickle + ceiling
amount/category/date    -> features in fitted order -> predict + ceiling -> verdict, score

price_history volumes   -> clean -> single column -> IsolationForest -> pickle per symbol
one volume              -> predict -> verdict, score
```

### 2.2 Key Components and Functions

| Component / Function | Location | Role |
| --- | --- | --- |
| `TransactionAnomalyDetector.train()` | `jade/ml/transaction_anomaly.py:140` | Fits on one year of expenses; returns samples, categories, ceiling, lookback |
| `TransactionAnomalyDetector.detect_anomaly()` | `jade/ml/transaction_anomaly.py:206` | Scores one amount/category/date; untrained returns `anomaly: False, score: 0.0, trained: False` |
| `category_slug()` | `jade/ml/transaction_anomaly.py:16` | Turns a category label into a safe `cat_<name>` column; empty results become `uncategorized` |
| `VolumeAnomalyDetector.train()` | `jade/ml/anomaly.py:74` | Fits on a list of volumes; needs 10 clean values |
| `VolumeAnomalyDetector.predict()` | `jade/ml/anomaly.py:104` | Scores one volume; lower score means more anomalous |
| `train_volume_anomaly()` | `jade/ml/anomaly.py:135` | Trains from stored `price_history` for a symbol over a lookback window |
| `VolumeAnomalyDetector.from_history()` | `jade/ml/anomaly.py:126` | Trains, saves, and returns a detector from a raw volume list |
| Web routes | `jade/web/routes/anomalies.py:22` | `GET /api/anomalies/status`, `POST /api/anomalies/train`, `POST /api/anomalies/check` |
| TUI screen | `jade/tui/screens/anomaly.py:23` | Trains on open when no model exists, then checks `amount, category` input |

Both estimators use `n_estimators=100` and `random_state=42` (`jade/ml/transaction_anomaly.py:179`, `jade/ml/anomaly.py:88`). The fixed seed makes training repeatable on the same data. Contamination is the one deliberate difference: 0.1 for expenses, 0.05 for volumes. Read contamination as the expected share of anomalies in training data. It sets the `predict` threshold, so a higher value flags more rows.

Transaction features are exactly four kinds: `amount` (absolute value), `day_of_week` (Monday is 0), `month`, and one `cat_<slug>` column per training category (`jade/ml/transaction_anomaly.py:120`). Descriptions are not features. A charge from a new merchant with a known category scores like any other charge in that category at that size.

Inference aligns columns by name, not by dict order. Training frames carry real column names, and scoring re-reads `feature_names_in_` from the fitted estimator (`jade/ml/transaction_anomaly.py:213`, `tests/test_transaction_anomaly.py:64`). A category that never appeared in training produces all-zero one-hot columns and still scores without error (`tests/test_transaction_anomaly.py:83`).

### 2.3 Data and State

- **Reads (transactions):** `date`, absolute `amount`, and `COALESCE(category, 'Uncategorized')` from expense rows inside the lookback window (`jade/ml/transaction_anomaly.py:157`).
- **Reads (volume):** `volume` from `price_history` for one uppercased symbol inside the lookback window, skipping values that fail float conversion or are not positive (`jade/ml/anomaly.py:152`).
- **Writes:** `transaction_anomaly.pkl` holds the estimator, category list, feature names, and amount ceiling (`jade/ml/transaction_anomaly.py:82`). Volume pickles hold the bare estimator, one file per symbol (`jade/ml/anomaly.py:65`). Both live under `~/.jade/models/` and both refuse paths outside that directory on load (`jade/ml/transaction_anomaly.py:53`, `jade/ml/anomaly.py:50`).
- **Corrupt files:** A pickle that fails to load is ignored and the detector starts untrained (`jade/ml/transaction_anomaly.py:71`, `jade/ml/anomaly.py:57`). Retraining overwrites the file.

### 2.4 Errors and Retries

| Error | Detection | Behavior | Retry / Recovery |
| --- | --- | --- | --- |
| Fewer than 10 clean transaction rows | Count check at `jade/ml/transaction_anomaly.py:166` | `train()` returns `Not enough transactions (need >= 10).`; the web route answers HTTP 400 (`jade/web/routes/anomalies.py:36`) | Record more expenses or widen `lookback_days`, then train again |
| Fewer than 10 clean volumes | Count check at `jade/ml/anomaly.py:92` | `train()` returns `Not enough data points (need >= 10)`; the CLI prints `Training failed:` and exits 1 (`jade/main.py:653`) | Fetch more history (`jade train-anomaly`) or widen the lookback |
| Scoring before training | Guard at `jade/ml/transaction_anomaly.py:209` and `jade/ml/anomaly.py:110` | Returns `anomaly: False, score: 0.0, trained: False`. The web check route instead answers HTTP 400 `Train the detector first` (`jade/web/routes/anomalies.py:44`) | Train first (Section 3) |
| scikit-learn unavailable | Import guard at `jade/ml/transaction_anomaly.py:147` | `ImportError` from `train()`. The web train route converts it to HTTP 400 (`jade/web/routes/anomalies.py:34`) | Reinstall the package. scikit-learn is a core dependency (`pyproject.toml:25`) |
| Model path outside `~/.jade/models/` | Path checks in Section 2.3 | `PermissionError` on load | Keep pickles under `~/.jade/models/`; do not point a detector at a downloaded pickle |
| `jade ml retrain volume-anomaly` without `--symbol` | CLI check at `jade/main.py:94` | Prints `Volume training requires --symbol` to standard error, exit 2 | Pass `--symbol SYMBOL` |

## 3. Usage

### 3.1 Prerequisites

- Transaction detection: at least 10 expense rows with positive finite amounts inside the lookback window.
- Volume detection: at least 10 clean volume rows per symbol, either stored in `price_history` or fetched from the provider.
- scikit-learn from a normal install (`pyproject.toml:25`).

### 3.2 Basic Procedure

Web dashboard, Spending view: open the Isolation Forest card, press the train button, then enter an amount and optional category and check. The page calls `GET /api/anomalies/status`, `POST /api/anomalies/train`, and `POST /api/anomalies/check` (`jade/web/static/index.html:750`).

TUI: run `jade tui`, press `n`. The screen trains on open when no saved model exists, then accepts input like `500, Groceries` (`jade/tui/screens/anomaly.py:55`, `jade/tui/screens/anomaly.py:82`). Press `?` for help, `esc` to return.

Volume from the CLI, using stored history:

```bash
jade ml retrain volume-anomaly --symbol AAPL
```

**Verify:** the command prints `Trained volume anomaly model for AAPL on N rows.` (`jade/main.py:103`). For transactions in the web UI, the status line changes from `Isolation Forest: Not trained` to `Isolation Forest: Trained on N transactions` (`jade/web/static/index.html:751`, `jade/web/static/index.html:761`).

`jade ml status` covers all three local models: it prints the categorizer block, then `Transaction anomaly trained`, its category count and amount ceiling, and the list of trained volume symbols (`jade/main.py:117`). Transaction training is also available without either interface:

```bash
jade ml retrain transaction-anomaly
```

That prints `Trained transaction anomaly model on N expenses across C categories.` on success (`jade/main.py:80`).

### 3.3 Advanced Procedures

- **Train volume from provider history:** `jade train-anomaly --symbol AAPL --period 1y` fetches history through the provider, trains, and saves (`jade/main.py:637`). This path needs network access. The `jade ml retrain volume-anomaly` path reads the local database and works offline.
- **Custom contamination or lookback (Python):** Pass `contamination` and `lookback_days` to `train()` (`jade/ml/transaction_anomaly.py:140`). Raise contamination when you want more charges flagged for review; lower it to flag only the strangest. There is no config file setting for either value.
- **Check a dated transaction (Python or API):** `detect_anomaly(amount, category, "2026-02-10")` uses that date for the weekday and month features (`jade/ml/transaction_anomaly.py:206`). The web check form sends no date (`jade/web/static/index.html:770`), so the web UI scores against today. An unparseable or missing date also falls back to today (`jade/ml/transaction_anomaly.py:103`).

## 4. Configuration

No TOML setting or environment variable controls either detector. Parameters are constructor or `train()` arguments, plus two hardcoded estimator settings.

| Key / Flag | Required | Default | Valid Values | Effect on This Feature |
| --- | --- | --- | --- | --- |
| `contamination` (transactions) | No | 0.1 | Float passed to `IsolationForest` (`jade/ml/transaction_anomaly.py:34`) | Expected anomaly share; sets the flagging threshold |
| `contamination` (volume) | No | 0.05 | Float passed to `IsolationForest` (`jade/ml/anomaly.py:74`) | Same, per symbol |
| `lookback_days` | No | 365 | Positive integer (`jade/ml/transaction_anomaly.py:143`, `jade/ml/anomaly.py:138`) | Training window. Longer windows include more history and smooth out rare events |
| `n_estimators` | No | 100 | Fixed in code (`jade/ml/transaction_anomaly.py:182`) | Trees per forest. More trees: steadier scores, slower training |
| `random_state` | No | 42 | Fixed in code | Repeatable fits on identical data |
| Amount ceiling multiplier | No | 3 times training maximum | Fixed in code (`jade/ml/transaction_anomaly.py:193`) | Transactions only. Any amount over the ceiling flags regardless of forest output |
| `--period` (`jade train-anomaly`) | No | `1y` | Provider period strings (`jade/main.py:560`) | Provider history span for that CLI path only |

```python
from jade.ml import TransactionAnomalyDetector

detector = TransactionAnomalyDetector(contamination=0.05)
print(detector.train(conn, lookback_days=365))
print(detector.detect_anomaly(500.0, "Groceries", "2026-02-10"))
```

## 5. Limitations

- **Ten clean samples minimum:** Both detectors refuse to fit below 10 rows (`jade/ml/transaction_anomaly.py:166`, `jade/ml/anomaly.py:92`). Transaction rows whose absolute amount is zero or non-finite are dropped before counting (`jade/ml/transaction_anomaly.py:164`). Workaround: import more history or widen the lookback.
- **Features are deliberately coarse:** Transactions use amount, weekday, month, and category only (`jade/ml/transaction_anomaly.py:120`). Merchant, description, account, and running balance play no part, so a familiar-size charge from a brand-new merchant passes unflagged. Workaround: none in settings. Review flagged categories by eye.
- **The amount ceiling can dominate:** Once training ends, any amount above 3 times the largest training amount flags even when the forest votes normal (`jade/ml/transaction_anomaly.py:218`). One legitimate large purchase inside the window raises the ceiling for everything after it. Workaround: retrain after representative large purchases are recorded, and treat ceiling flags as "larger than anything in training", not as proof of error.
- **Unknown categories score with empty one-hots:** A category absent from training yields zeros across every `cat_*` column (`jade/ml/transaction_anomaly.py:125`). Scoring works, but the category signal is absent. Workaround: retrain so the new category joins the feature set (`tests/test_transaction_anomaly.py:83` covers the no-crash behaviour).
- **Volume models are per symbol and single-feature:** Each symbol trains alone on volume alone (`jade/ml/anomaly.py:38`, `jade/ml/anomaly.py:94`). Nothing carries across symbols, and date or price patterns do not enter the score. Workaround: train each symbol you check, and use a long lookback for stable baselines.
- **Models go stale silently:** Nothing retrains a transaction model on a schedule. The TUI trains only when no model exists at screen open (`jade/tui/screens/anomaly.py:59`); the web train button, `jade ml retrain transaction-anomaly`, and Python `train()` are manual acts. Spending that changes shape keeps scoring against the old forest. Workaround: retrain from the web card or the CLI after bulk imports or a spending shift, and confirm with `jade ml status`.
- **Scores are not comparable across detectors:** Both scores come from `score_samples` rounded to 4 decimals, but the feature spaces differ entirely. Transaction scores and volume scores sit on different distributions. Compare a score only with scores from the same detector and model file.
- **Pickle files are trusted local state:** Loading a pickle can execute code, so both detectors confine paths to `~/.jade/models/` (`jade/ml/anomaly.py:45`). Keep it that way: models stay on disk, generated locally, and never downloaded.

## 6. Examples

### Example 1: Minimal (Transaction Detector)

Train on 40 stored expenses (amounts 20 to 69 across Groceries, Dining, and Transport), then score two charges (`tests/test_transaction_anomaly.py:43` uses the same fixture):

```python
detector.train(conn)
print(detector.detect_anomaly(50.0, "Groceries", "2026-02-10"))
print(detector.detect_anomaly(500.0, "Groceries", "2026-02-10"))
```

```text
{'anomaly': False, 'score': -0.5122, 'trained': True}
{'anomaly': True, 'score': -0.5764, 'trained': True}
```

Captured from a local run (scikit-learn 1.9.1, project virtual environment). Training on that fixture reports an amount ceiling of 177.0, which is 3 times the largest training amount of 59. The 500 charge exceeds the 177.0 ceiling, so it flags regardless of the forest vote. Your numbers differ with your history; the shape of the output does not.

### Example 2: Realistic (Volume Detector)

Train from a raw volume list and score two volumes:

```python
from jade.ml import VolumeAnomalyDetector

detector = VolumeAnomalyDetector.from_history("AAPL", [1000 + i * 10 for i in range(30)])
for volume in (1100, 100000):
    result = detector.predict(volume)
    print(result["anomaly"], result["score"], result["trained"])
```

```text
False -0.4857 True
True -0.6218 True
```

Captured from a local run (scikit-learn 1.9.1, project virtual environment). Lower scores mean more anomalous, so -0.6218 sits further out than -0.4857. The CLI equivalent against stored history is `jade ml retrain volume-anomaly --symbol AAPL`, which prints the sample count on success (`jade/main.py:103`).

## 7. Troubleshooting (Feature-Specific)

| Symptom | Cause | Fix |
| --- | --- | --- |
| Web check answers `Train the detector first` | No saved transaction model (`jade/web/routes/anomalies.py:44`) | Press the train button in the Spending card, or train from Python |
| `Not enough transactions (need >= 10).` | Fewer than 10 clean expense rows in the lookback window (`jade/ml/transaction_anomaly.py:166`) | Import more expenses or lengthen `lookback_days` in a Python training call |
| `Not enough data points (need >= 10)` | Fewer than 10 positive, non-NaN volumes (`jade/ml/anomaly.py:92`) | Run `jade train-anomaly --symbol SYMBOL` to fetch provider history, or widen the stored lookback |
| Status shows not trained although a pickle exists | The pickle failed to load and was ignored (`jade/ml/transaction_anomaly.py:71`), or `HOME`/`USERPROFILE` differs between shells | Retrain to rewrite the file. Confirm both shells resolve `~` to the same directory |
| TUI screen says `Not available: install scikit-learn (pip install -e .)` | The screen's guard caught an `ImportError` (`jade/tui/screens/anomaly.py:68`) | Run `pip install -e .` in the interpreter that launches `jade tui`. scikit-learn is a core dependency (`pyproject.toml:25`), so a normal reinstall restores it. All ML modules use this same remedy wording |
| Everything flags after a retrain | Contamination set high, or the training window shrank | Lower `contamination` (transactions default 0.1, volume default 0.05), retrain over 365 days, and compare against known-normal charges |
| `PermissionError` mentioning `~/.jade/models/` | A detector was pointed at a pickle outside that directory (`jade/ml/transaction_anomaly.py:53`) | Move the model file under `~/.jade/models/` or train fresh. `allow_external=True` exists for tests only |

## 8. Version History (Feature-Scoped)

- v1.0: Transaction and volume Isolation Forest detectors ship with the web Spending card, the TUI screen (`n` key), `jade train-anomaly`, and `jade ml retrain volume-anomaly`. See [ARCHITECTURE.md#machine-learning](./ARCHITECTURE.md#machine-learning) for the summary.
- v1.0, 12-08-2026: `jade ml retrain transaction-anomaly` added, `jade ml status` now reports the categorizer, transaction detector, and trained volume symbols, and scikit-learn error messages are consistent across all ML modules and the TUI screen.
