# FinFlow — Financial Transaction Engineering & Fraud Analytics

A local, reproducible financial-data portfolio project combining a batch ETL pipeline and a supervised fraud-classification experiment. The data and labels are entirely synthetic; no real card numbers, customer names, payment credentials or production financial data are used.

## Architecture

```mermaid
flowchart TD
    A[Raw transaction CSVs] --> B[ETL: validation and normalization]
    B --> C[Deduplication]
    C --> D[(Star-schema warehouse)]
    B --> E[Quarantine and audit]
    C --> E
    D --> F[SQL business analytics]
    F --> G[Transaction dashboard]
    D --> H[Point-in-time feature engineering]
    I[Synthetic outcome labels] --> J[Chronological labeled dataset]
    H --> J
    J --> K[Train logistic regression and random forest]
    K --> L[Validation: choose model and threshold]
    L --> M[Untouched chronological test set]
    M --> N[Fraud evaluation dashboard]
```

## Technology

Python, Pandas, SQL, SQLAlchemy, SQLite, NumPy, scikit-learn, Matplotlib, Joblib, Pytest and GitHub Actions configuration. Optional PostgreSQL and Airflow configurations are included for the original ETL pipeline but are not integration-tested.

## Quick start

This repository contains **two independent demos**: original data engineering and extended fraud analytics. Both can run locally without a database server.

### Windows PowerShell (Python 3.11 or 3.12 recommended)

Open the repository root containing `requirements.txt` and `requirements-ml.txt`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-ml.txt
```

If Python is registered as `py`, use `py -m venv .venv`. If PowerShell blocks activation, you can run commands explicitly using `.\.venv\Scripts\python.exe` without changing execution policy.

On macOS/Linux use `python3 -m venv .venv` and `source .venv/bin/activate`.

### Fraud analytics extension (single command)

```powershell
python -m finflow.fraud_demo --rows 30000
start output\fraud\fraud_dashboard.html
```

The fraud demo creates its own SQLite warehouse under `data/fraud/rows_30000_seed_42/`. It does **not** modify the original `data/finflow.db`. A different seed or row count gets a separate source/database folder. Reusing an identical run safely skips committed ETL files; the model and reports are recomputed. To generate a different output directory, pass `--output output/fraud_experiment`. On macOS/Linux open `output/fraud/fraud_dashboard.html` in a browser.

A pre-generated example with its CSV/JSON links is included at [demo_results/fraud_dashboard.html](demo_results/fraud_dashboard.html) (download/open locally; GitHub does not execute HTML previews).

### Original data engineering demo (unchanged)

```powershell
python -m finflow.generate --rows 10000
python -m finflow.pipeline
python -m finflow.report
start output\dashboard.html
```

Running `python -m finflow.pipeline` again skips previously committed batches. Do not change this generator's seed on an existing demo database: deterministic transaction IDs may conflict. Use a fresh local database for a new original dataset.

### Tests

```powershell
python -m pytest -q
```

With ML dependencies installed, the eight tests cover ETL reconciliation, replays, schema failure, monetary consistency, reports, deterministic fraud generation, timestamp-safe features, time splits, model selection, end-to-end scoring, and stored model predictions.

## Data engineering implementation

- Extract CSVs using Pandas; validate IDs, timestamps, amounts, currency and status.
- Normalize timestamps to UTC and store monetary amounts as integer paise.
- Hash files and normalized records to detect replays and conflicting duplicates.
- Load facts, dimensions, audit records and quarantine atomically.
- Reconcile raw records = inserted + duplicate + rejected records.
- Query daily trends, customer spending, merchant-category spending and batch audit results with SQL joins, CTEs, window functions and aggregations.

The star schema has `fact_transaction` linked to `dim_customer`, `dim_merchant` and `dim_date`. `pipeline_audit` and `rejected_transaction` record data quality outcomes. Facts represent authorizations, not settlements/revenue.

## Fraud analytics implementation

### 1. Synthetic data and labels

The dedicated generator creates transaction patterns and simulated binary outcomes. Outcomes are imbalanced and behavior intentionally overlaps across classes; the data is not representative of real fraud. Outcomes are stored in a separate CSV keyed by transaction ID. Ten duplicate rows and two malformed rows demonstrate ETL protections, leaving exactly 30,000 valid facts in the default experiment.

### 2. Feature engineering

The SQL feature-source query joins warehouse facts to merchant dimensions. Python builds current-transaction and historical customer features:

| Feature | Meaning |
|---|---|
| Amount | Transaction amount in INR |
| Hour sine/cosine | Cyclical UTC time-of-day representation |
| Weekend | Calendar indicator |
| Transactions in last hour / 24h | Prior-event counts |
| Prior customer transactions | Historical number of authorizations |
| Prior mean amount | Average spending from prior events |
| Amount vs. prior mean | Relative spending |
| New merchant indicator | Whether merchant has been seen before |
| Merchant category | One-hot encoded category |

Only strictly earlier events contribute to history. Equal-timestamp events cannot see one another. IDs, transaction status and simulated fraud labels are excluded from model inputs. Labels must join one-to-one to validated facts or the demo fails.

### 3. Model training and evaluation

- Sort by UTC event time; allocate the earliest 60% of event timestamps to training, next 20% to validation and latest 20% to testing.
- Fit a preprocessing pipeline (numeric standardization and categorical one-hot encoding) on training data only.
- Compare class-weighted Logistic Regression and Random Forest on validation average precision.
- Select the threshold that maximizes validation F1. Lock the model and threshold before evaluating the held-out interval.
- Report precision, recall, F1, ROC AUC, average precision, and confusion-matrix counts. Compare average precision with the constant-score baseline (label prevalence).
- Persist the selected model and threshold locally; export risk scores and analytics. Only load a trusted Joblib artifact from your own run.

The risk scores are not calibrated fraud probabilities. No production decision, fraud prevention amount or model deployment is claimed.

## Reproducible local results

### Original pipeline (10,000 unique transactions)

| Metric | Result |
|---|---:|
| Raw records | 10,011 |
| Inserted | 10,000 |
| Duplicates | 7 |
| Rejected | 4 |

### Fraud experiment (30,000 unique transactions, seed 42)

| Metric | Result |
|---|---:|
| Raw records | 30,012 |
| Valid transactions | 30,000 |
| Duplicates / rejected | 10 / 2 |
| Simulated fraud labels | 1,245 (4.15%) |
| Train / validation / test | 18,000 / 6,000 / 6,000 |
| Selected model | Logistic Regression |
| Held-out average precision | 0.298 |
| Constant-score reference average precision | 0.037 |
| Held-out ROC AUC | 0.832 |
| Held-out precision / recall | 22.2% / 45.0% |
| Held-out F1 | 0.297 |
| True positive / false positive | 99 / 347 |
| False negative / true negative | 121 / 5,433 |
| Automated tests | 8 passed |

These are measured results for a **synthetic simulation** run using Python 3.12, NumPy 2.3.5, Pandas 2.2.3 and scikit-learn 1.8.0. Results may vary slightly across dependency versions. The modest precision/recall highlights the challenge of imbalanced classification.

## Project layout

```text
finflow/
├── finflow/
│   ├── generate.py          # original transaction generator
│   ├── pipeline.py          # original ETL pipeline
│   ├── report.py            # original SQL reporting
│   ├── fraud_data.py        # synthetic labeled experiment
│   ├── fraud_features.py    # time-safe features
│   ├── fraud_model.py       # preprocessing, model selection, evaluation
│   ├── fraud_report.py      # model evaluation dashboard
│   └── fraud_demo.py        # end-to-end runnable entry point
├── sql/                     # warehouse schema and analytics queries
├── tests/                   # original and fraud regression tests
├── dags/                    # optional Airflow example
├── demo_results/            # generated synthetic sample report + evidence
├── .github/workflows/       # CI configuration
├── compose.yaml             # optional PostgreSQL
├── requirements.txt
├── requirements-ml.txt
├── requirements-postgres.txt
└── README.md
```

Generated raw data, databases, model artifacts and output folders are excluded by .gitignore. The committed demo_results files contain exclusively synthetic results.

### Generated fraud outputs

- `fraud_dashboard.html`: self-contained report with three charts and links to local result files.
- `metrics.json`: dataset windows, validation model comparison, baseline and test metrics.
- `test_predictions.csv`: scores and simulated labels on test data only.
- `daily_fraud_metrics.csv`: daily held-out label counts and alerts.
- `precision_recall.csv`: threshold-independent curve points.
- `model_dataset.csv`: point-in-time feature dataset and labels.
- `fraud_model.joblib`: trained preprocessing/classifier bundle and chosen threshold.

## Design decisions and limitations

This is a single-writer local learning project; the ETL uses in-memory processing. Historical features assume events are available in chronological order, and offline test history assumes earlier transaction fields are observed at scoring time. Results are not validated against real transactions. Synthetic outcomes are driven by the generator, so the demonstration cannot establish real-world fraud performance, fairness, probability calibration or ROI. Production work would require secure governed data, delayed-label handling, time-aware backfills, feature storage, calibration, cost-based threshold selection, drift monitoring, reliable deployment and human review.

Optional PostgreSQL configuration (`compose.yaml`) and Airflow DAG (`dags/finflow_daily.py`) apply to the original ETL path. Both remain untested integrations; cloud warehouses and distributed computing are future extensions. There is no affiliation with American Express.
