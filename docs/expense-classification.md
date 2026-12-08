# Expense Classification

> Status: Stable | Since: v1.0 | Last updated: 12-08-2026
> Owner files: `jade/ml/categorizer.py:1`, `jade/ml/seed_rules.py:1`, `jade/main.py:67`
> Related: [ARCHITECTURE.md#machine-learning](./ARCHITECTURE.md#machine-learning) · [CLI commands](./cli_commands.md#interfaces-and-machine-learning)

## 1. Overview

Expense classification assigns a category to a transaction description. Jade does this in two layers. Keyword seed rules run first and need no training data. A TF-IDF plus Multinomial Naive Bayes model takes over once enough labelled expenses exist, and only when its confidence clears a fixed threshold. Anything else falls back to a seed match or to `Uncategorized`.

- **Users:** Anyone importing expenses with merchant names such as `WHOLE FOODS MARKET`, `UBER`, or `NETFLIX`, plus developers calling `jade.ml.ExpenseCategorizer` from Python.
- **Value:** A fresh install gets sensible categories on day one. A database with a few dozen corrected categories gets a model that learns your merchants, without a separate labelling step.
- **Scope:** This document covers `jade/ml/seed_rules.py` and `jade/ml/categorizer.py`, exposed through `jade ml status` and `jade ml retrain categorizer`. Classification returns a result to the caller. It does not rewrite stored transactions, and the CSV importer does not call it (the importer stores the CSV category column, or `Uncategorized` when the column is empty, at `jade/data/importers/csv_importer.py:179`).
- **Status notes:** Stable. The result type reports where each answer came from, so a model guess never masquerades as a rule hit.

## 2. Implementation

### 2.1 Flow

Inference, in `ExpenseCategorizer.categorize()` at `jade/ml/categorizer.py:183`:

1. Run the seed lookup first (`jade/ml/categorizer.py:184`). The seed answer is kept as the fallback for every later step.
2. If no model is loaded, return the seed match, or the default category when no rule matched (`jade/ml/categorizer.py:185`, `jade/ml/categorizer.py:207`).
3. If at least 50 new labels have appeared since training, retrain inline. A failed retrain is swallowed so inference continues with the old model (`jade/ml/categorizer.py:188`).
4. Vectorize the description and take the highest class probability from `predict_proba` (`jade/ml/categorizer.py:195`).
5. Accept the model answer only at confidence 0.6 or higher. Below that, return the seed match or the default (`jade/ml/categorizer.py:203`).

```text
description -> seed rules -> model trained? --no--> seed or Uncategorized
                              |yes
                              v
                    retrain if 50+ new labels -> TF-IDF -> Naive Bayes
                              |
                    confidence >= 0.6? --no--> seed or Uncategorized
                              |yes
                              v
                        model category
```

Training, in `ExpenseCategorizer.train()` at `jade/ml/categorizer.py:134`, reads labelled rows (Section 2.3) and refuses to fit below 20 rows unless `force=True` (`jade/ml/categorizer.py:149`). A forced fit still needs at least 2 rows across at least 2 categories (`jade/ml/categorizer.py:155`). It then fits TF-IDF and MultinomialNB (`jade/ml/categorizer.py:163`) and saves both objects plus the row count (`jade/ml/categorizer.py:171`). The CLI retrain command passes `force=True`, so an explicit `jade ml retrain categorizer` fits below 20 rows when the smaller guard passes.

### 2.2 Key Components and Functions

| Component / Function | Location | Role |
| --- | --- | --- |
| `SEED_RULES` | `jade/ml/seed_rules.py:11` | 77 keyword-to-category mappings, ordered from specific merchants to generic terms |
| `categorize_by_seed()` | `jade/ml/seed_rules.py:98` | First matching rule wins; returns `(category, 1.0)` or `(None, 0.0)` |
| `_matches()` | `jade/ml/seed_rules.py:92` | Keywords of 3 characters or fewer need a word boundary; longer keywords match as substrings |
| `ExpenseCategorizer` | `jade/ml/categorizer.py:35` | Owns training, persistence, retrain checks, and inference |
| `CategorizationResult` | `jade/ml/categorizer.py:13` | Frozen dataclass: `category`, `confidence`, `source` (`model`, `seed`, or `default`) |
| `ExpenseCategorizer.status()` | `jade/ml/categorizer.py:214` | Reports trained state, label counts, threshold, and seed rule count |

Seed rules cover 13 categories: Dining, Education, Entertainment, Fuel, Groceries, Health, Housing, Income, Shopping, Subscriptions, Transport, Travel, and Utilities (`jade/ml/seed_rules.py:11`). Order matters. `WHOLE FOODS` sits before the generic `MARKET`, so a Whole Foods charge lands in Groceries either way, but `NETFLIX` sits before `SUBSCRIPTION`, so `Netflix Subscription` returns Entertainment (`tests/test_seed_rules.py:23`). Matching uppercases the description first (`jade/ml/seed_rules.py:100`), so case never changes the result. The 1.0 confidence on a seed hit is a constant, not a measured probability. Read it as "a rule matched".

The model is `TfidfVectorizer(lowercase=True, ngram_range=(1, 2))` feeding `MultinomialNB(alpha=0.5)` (`jade/ml/categorizer.py:163`). Unigrams plus bigrams capture phrases like `grocery store` as a single feature. There is no held-out test split and no accuracy figure anywhere in the code, so treat the first model you train as unmeasured until you spot-check its answers.

### 2.3 Data and State

- **Reads:** Expense transactions with a non-empty description and a stored category other than `Uncategorized`. The query is at `jade/ml/categorizer.py:111`. Labels come from categories already in the database, so a miscategorised row teaches the model the wrong label. Correct categories first, then retrain.
- **Writes:** One pickle file, `~/.jade/models/expense_categorizer.pkl` (`jade/ml/categorizer.py:47`), holding the model, the vectorizer, and `trained_rows`. `save()` does nothing when no model is fitted (`jade/ml/categorizer.py:94`).
- **Path guard:** Loading refuses any path outside `~/.jade/models/` unless the caller passes `allow_external=True`, which exists for tests (`jade/ml/categorizer.py:70`). A corrupt or unreadable pickle is ignored and the categorizer starts untrained (`jade/ml/categorizer.py:90`).
- **Retrain state:** `trained_rows` records the label count at the last fit. `should_retrain()` returns true once 50 or more new labels exist (`jade/ml/categorizer.py:128`). The counter is a row count, not a timestamp, so deleting labelled rows can stall a retrain that the count alone would suggest.

### 2.4 Errors and Retries

| Error | Detection | Behavior | Retry / Recovery |
| --- | --- | --- | --- |
| Fewer than 20 labelled expenses | Length check at `jade/ml/categorizer.py:149` | `train()` returns an error dict; the CLI prints it to standard error and exits 1 (`jade/main.py:107`). A forced retrain bypasses this floor but needs at least 2 rows across at least 2 categories (`jade/ml/categorizer.py:155`) | Add or correct labels, then retrain |
| scikit-learn unavailable | Import guard at `jade/ml/categorizer.py:24` | `train()` raises `ImportError` naming the remedy (`jade/ml/categorizer.py:29`) | Run `pip install -e .` in the active interpreter. scikit-learn is a core dependency (`pyproject.toml:25`) |
| Model path outside `~/.jade/models/` | Path check at `jade/ml/categorizer.py:70` | `PermissionError` on load | Move the file under `~/.jade/models/` or pass `model_path` there |
| Corrupt pickle | Broad exception handler at `jade/ml/categorizer.py:90` | Model silently dropped; seed rules answer alone | Retrain to write a fresh pickle |
| Scoring failure at inference | Exception handler at `jade/ml/categorizer.py:200` | Falls back to seed or default | Fix the stored model by retraining |
| Failed automatic retrain | Exception handler at `jade/ml/categorizer.py:191` | Inference continues with the existing model | Run `jade ml retrain categorizer` and read the error |

## 3. Usage

### 3.1 Prerequisites

- A database with expense transactions. A standard training fit needs at least 20 rows whose `category` is set and not `Uncategorized`; the CLI retrain command forces a fit below that count when at least 2 rows span at least 2 categories (`jade/ml/categorizer.py:149`, `jade/ml/categorizer.py:155`).
- scikit-learn from a normal install (`pyproject.toml:25`). Seed rules need nothing beyond the standard library.

### 3.2 Basic Procedure

Check state, then train:

```bash
jade ml status
jade ml retrain categorizer
jade ml status
```

`jade ml status` prints the categorizer block (trained flag, available label count, rows used at the last fit, retrain flag, confidence threshold, seed rule count), then transaction anomaly state and the trained volume symbols (`jade/main.py:117`). **Verify:** the second status run shows `Categorizer trained: True`. Training rows used is normally at or above 20, and lower only when the explicit retrain command forced a smaller fit.

### 3.3 Advanced Procedures

- **Retrain after correcting categories:** Fix labels in the database, run `jade ml retrain categorizer`. The 50-new-labels rule also triggers a retrain during the next `categorize()` call on a categorizer built with a connection (`jade/ml/categorizer.py:188`), but the manual command surfaces errors instead of swallowing them.
- **Inspect one description from Python:** Build `ExpenseCategorizer(conn=conn)` and call `categorize(description)`. Read `source` before trusting `category`: `model` means Naive Bayes cleared 0.6, `seed` means a keyword rule decided, `default` means neither layer matched.
- **Custom default label:** Pass `default_category` to the constructor (`jade/ml/categorizer.py:53`). The CLI always uses `Uncategorized`.

## 4. Configuration

No TOML setting or environment variable controls this feature. Every knob is a class constant, so changing one means editing `jade/ml/categorizer.py` and restarting the interface.

| Key / Flag | Required | Default | Valid Values | Effect on This Feature |
| --- | --- | --- | --- | --- |
| `MIN_TRAIN_ROWS` | No | 20 | Positive integer (`jade/ml/categorizer.py:44`) | Label floor for training. Lower values fit faster and learn worse |
| `RETRAIN_AFTER` | No | 50 | Positive integer (`jade/ml/categorizer.py:45`) | New labels needed before automatic retraining |
| `CONFIDENCE_THRESHOLD` | No | 0.6 | 0.0 to 1.0 (`jade/ml/categorizer.py:46`) | Model answers below this defer to seed rules |
| `DEFAULT_CATEGORY` | No | `Uncategorized` | Any string (`jade/ml/categorizer.py:47`) | Returned with source `default` when nothing matches |
| `model_path` constructor argument | No | `~/.jade/models/expense_categorizer.pkl` | Path inside `~/.jade/models/` (`jade/ml/categorizer.py:52`) | Where the pickle loads from and saves to |
| TF-IDF `ngram_range` | No | `(1, 2)` | Tuple of ints (`jade/ml/categorizer.py:163`) | Bigrams help on merchant phrases; they also grow the vocabulary |

```python
from jade.ml import ExpenseCategorizer

categorizer = ExpenseCategorizer(conn=conn, default_category="Uncategorized")
result = categorizer.categorize("UBER TRIP 8451")
print(result.category, result.source)
```

## 5. Limitations

- **20 labelled rows recommended:** A plain `train()` returns an error dict below 20 labelled rows (`jade/ml/categorizer.py:149`). `force=True`, which the CLI retrain command passes, bypasses that floor but still needs at least 2 rows across at least 2 categories (`jade/ml/categorizer.py:155`), and a model fitted on a handful of rows generalises poorly. Workaround: label 20 expenses for a trustworthy fit, force a small fit only to test the pipeline, or stay on seed rules, which need no labels at all.
- **No measured accuracy:** The training path fits on all labelled rows with no validation split (`jade/ml/categorizer.py:164`). Workaround: after training, spot-check `categorize()` on 10 or 20 descriptions you already know the answer for, and fix source labels before retraining.
- **Unseen vocabulary defers to seed rules:** TF-IDF features come only from descriptions present at training time (`jade/ml/categorizer.py:164`). A new merchant name produces a near-uniform probability vector, confidence under 0.6, and a seed or default answer. Workaround: correct a handful of rows for the new merchant, then retrain.
- **Long keywords match as substrings:** Rules longer than 3 characters use plain substring search (`jade/ml/seed_rules.py:93`), so `RENT` also matches inside `PARENT`. Short rules such as `GYM` use word boundaries, which is why `gymnastics class` returns no match (`tests/test_seed_rules.py:28`). Workaround: none in configuration. Edit `SEED_RULES` order or wording in `jade/ml/seed_rules.py:11` if a false hit bites your data.
- **Seed confidence is not a probability:** A seed hit always reports 1.0 (`jade/ml/seed_rules.py:103`). Do not average it with model confidences or rank results by it.
- **Results are not written back:** `categorize()` returns a `CategorizationResult` and touches no rows (`jade/ml/categorizer.py:183`). The CSV importer likewise stores the file category or `Uncategorized` (`jade/data/importers/csv_importer.py:179`). Workaround: apply results in your own code, or set categories at import time.
- **A separate budget categorizer exists:** `jade/budget/categorizer.py:7` defines another `Categorizer` class with its own keyword lists and an optional Ollama fallback. It is not part of this pipeline and does not train. If you are debugging a category surprise, confirm which class produced it.

## 6. Examples

### Example 1: Minimal (Seed Rules Only)

A fresh install has no model, so the seed layer answers alone (`tests/test_expense_categorizer.py:21`):

```python
from jade.ml import ExpenseCategorizer

result = ExpenseCategorizer().categorize("WHOLE FOODS MARKET")
print(result.category, result.confidence, result.source)
```

```text
Groceries 1.0 seed
```

The same call on `random unmatched text` returns `Uncategorized 0.0 default` (`tests/test_expense_categorizer.py:32`). Try a description with a short keyword embedded in a longer word, such as `gymnastics class`, to see the word-boundary rule return no match.

### Example 2: Realistic (Train, Then Classify)

With 20 labelled rows in the database (10 Groceries, 10 Transport), the CLI trains and reports (`jade/main.py:112`):

```bash
jade ml retrain categorizer
```

```text
Trained categorizer on 20 labeled transactions across 2 categories.
```

From Python, the trained model answers in-vocabulary descriptions itself, while an out-of-vocabulary merchant falls back to the seed layer:

```python
print(categorizer.categorize("grocery store milk"))
print(categorizer.categorize("WHOLE FOODS MARKET"))
```

```text
CategorizationResult(category='Groceries', confidence=0.994, source='model')
CategorizationResult(category='Groceries', confidence=1.0, source='seed')
```

Captured from a local run on that 20-row fixture (scikit-learn 1.9.1, project virtual environment). Exact confidences vary with your labels and scikit-learn version. The second line is the behaviour to expect from any merchant the model never saw during training: confidence under 0.6, seed rule decides.

## 7. Troubleshooting (Feature-Specific)

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Retrain failed: Not enough labeled expenses to force training (need >= 2 rows across >= 2 categories).` | The explicit CLI retrain forced a fit, but fewer than 2 labelled rows or only one distinct category pass the query at `jade/ml/categorizer.py:111` | Set real categories on expense rows spanning at least 2 categories, then retrain. Rows with empty descriptions or `Uncategorized` do not count. For a trustworthy model, label 20 or more rows |
| `ML unavailable: Categorizer training requires scikit-learn. Run 'pip install -e .' in the active interpreter; scikit-learn is a core dependency.` | scikit-learn missing from the active interpreter (`jade/ml/categorizer.py:29`) | Run `pip install -e .` with the same interpreter that launches `jade` |
| `status` shows `Categorizer trained: False` after a successful retrain | The pickle is corrupt, or the CLI and your Python process use different model paths | Check `model_path` in `status()` output (full dict, `jade/ml/categorizer.py:214`), retrain, and confirm the environment variable `HOME` or `USERPROFILE` matches between shells |
| Every answer has source `seed` | Model never trained, or confidence stays under 0.6 on your descriptions | Run `jade ml status`. If trained is true, the descriptions likely use words absent from training data; add labelled examples and retrain |
| Wrong category with source `model` | Training labels taught that mapping | Correct the stored categories for similar descriptions, retrain, and re-check with `categorize()` |

## 8. Version History (Feature-Scoped)

- v1.0: Seed rules, TF-IDF plus MultinomialNB categorizer, `jade ml status` and `jade ml retrain categorizer` ship together. See [ARCHITECTURE.md#machine-learning](./ARCHITECTURE.md#machine-learning) for the summary.
- v1.0, 12-08-2026: Forced retrains now bypass the 20-row floor with a 2-row/2-category guard, and scikit-learn error messages name the core-dependency remedy consistently across the ML modules.
