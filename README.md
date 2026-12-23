# FinFlow | Credit Card Transaction Data Engineering Pipeline

An independent portfolio project using synthetic credit-card authorization records. It is inspired by the skills required in financial-services data engineering roles, not affiliated with American Express. No real card numbers, customer names, or payment credentials are used.

## Architecture

```mermaid
flowchart TD
  A[Raw CSV batches] --> B[Python and Pandas extraction]
  B --> C[Validation and normalization]
  C --> D[Deduplication and reconciliation]
  D --> E[(Rejected records and audit)]
  D --> F[(Relational star schema)]
  F --> G[SQL analytics]
  G --> H[CSV and HTML dashboard]
```

The local implementation uses SQLite via SQLAlchemy so it works without a server. The same SQL is intended to run with PostgreSQL; Docker Compose and an optional driver are included. An optional Airflow DAG schedules ingestion and report export daily at 02:00 UTC. PostgreSQL and Airflow integration were not executed in the supplied test environment.

## Quick start (Python 3.11 recommended)

From the extracted `finflow` folder:

```bash
python3 -m venv .venv
source .venv/bin/activate  # macOS/Linux; Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m finflow.generate --rows 10000
python -m finflow.pipeline
python -m finflow.report
python -m pytest -q
```

Open `output/dashboard.html` in a browser (macOS: `open output/dashboard.html`). Run `python -m finflow.pipeline` again to demonstrate that committed files are skipped. Raw CSV files, the local DB and generated output are ignored by Git. To reset the local demo, delete `data/finflow.db` before rerunning. The generator overwrites its two example CSV files; it is not intended to emulate a live source. Change `--seed` only with a fresh database because transaction IDs are deterministic.

## Warehouse model

- `fact_transaction`: one accepted authorization per transaction ID, with amount in integer paise, UTC event time, status and foreign keys.
- `dim_customer`: synthetic customer ID.
- `dim_merchant`: synthetic merchant ID and fixed merchant category.
- `dim_date`: UTC calendar date.
- `pipeline_audit`: one entry per successfully committed file SHA-256; stores record counts.
- `rejected_transaction`: quarantined raw rows with validation reasons and source record ordinal (header counted as 1).

Facts include both approved and declined authorizations. Approved value is not settlement revenue or actual cash movement. Currency support is deliberately limited to INR. No refunds, FX conversion or real settlement logic is included.

## Pipeline behavior

1. Generate two deterministic input files, including intentionally bad records and duplicates.
2. Read all fields as strings in Pandas to preserve IDs and exact decimal input.
3. Validate IDs, timestamps with time zones, currency, status and positive amounts; normalize timestamps to UTC and amounts to integer paise.
4. Detect identical transactions by transaction ID and canonical payload hash. Reject changed payloads with the same ID rather than silently overwrite them. Reject merchant-category conflicts.
5. Load dimension rows, fact rows, audit and quarantine in a single database transaction. A failed file does not create a completed batch audit.
6. Run SQL reports, including joins, CTEs, DENSE_RANK, and grouped aggregations. Export four CSV files and an HTML dashboard.

Reconciliation invariant: `raw_rows = inserted_rows + duplicate_rows + rejected_rows`.

### Verified demo

| Metric | Result |
|---|---:|
| Raw records | 10,011 |
| Unique valid facts inserted | 10,000 |
| Duplicate records | 7 |
| Rejected records | 4 |
| Reconciliation difference | 0 |
| Committed batches skipped on rerun | 2 |
| Automated tests | 4 passed |

These results are from a local SQLite run. They are not a production throughput benchmark. The generated dataset and HTML output can be recreated using the quick start.

## Optional PostgreSQL

Requires Docker with Compose and a free local port 5432. Start the database, install the PostgreSQL driver, and choose the database URL:

```bash
docker compose up -d --wait
pip install -r requirements-postgres.txt
export FINFLOW_DB_URL='postgresql+psycopg://finflow:finflow_local_only@localhost:5432/finflow'
python -m finflow.pipeline
python -m finflow.report
```

The password is for this local demo only. Never use it in a deployed environment. Use a secrets manager or environment-injected credentials in production. This path is provided but not integration-tested here; verify it before claiming PostgreSQL on a resume.

## Optional Airflow orchestration

`dags/finflow_daily.py` is an example targeting Airflow 2.10. In a compatible Airflow environment, install project dependencies, mount the repository on workers and scheduler (shared paths), set `FINFLOW_HOME` to its absolute path, set `FINFLOW_DB_URL` to a shared PostgreSQL database, and copy/symlink the DAG into the configured DAG directory. Generate raw input first. Trigger the DAG and inspect both tasks and logs. It uses two retries and `max_active_runs=1`. The DAG is not integration-tested here. SQLite is suitable for a local single-process demo only; use PostgreSQL for a multi-worker deployment.

## Future GCP extension (not implemented)

- Store incoming synthetic CSV files in a Google Cloud Storage bucket.
- Load staging tables in BigQuery and use SQL MERGE for idempotent warehouse updates.
- Partition facts by UTC transaction date and cluster by customer/merchant ID.
- Use a managed Airflow environment or Cloud Scheduler and a suitable execution service to trigger ingestion.
- Set budgets, least-privilege service accounts and retention policies before deployment.

Do not list GCP, BigQuery, PySpark or a live Airflow deployment as completed work until you actually implement and verify them.

## Repository layout

```text
finflow/
  finflow/                 Python package
    generate.py            synthetic data generator
    pipeline.py            extraction, transformation, load
    report.py              SQL export and dashboard
  sql/                     star schema and four analytics queries
  dags/                    optional Airflow DAG
  tests/                   automated tests
  .github/workflows/       GitHub Actions configuration
  compose.yaml             optional local PostgreSQL
  requirements.txt
  requirements-postgres.txt
  README.md
```

## Engineering trade-offs

This is a single-writer educational batch pipeline. It reads a full CSV and the existing transaction-ID/hash lookup into memory, which is reasonable for the example but not for unlimited data volumes. For larger systems, use chunked/staged loads, database joins for deduplication, partitions, transactional merge, and appropriate concurrency control. Batch hash equality identifies exact file replays; row hashes protect against repackaged duplicates. The project assumes append-only immutable transactions and fixed merchant categories. A production system would define corrections, late updates and slowly changing dimensions explicitly. Raw rejected payloads are synthetic here; production quarantine would need encryption, redaction, retention and restricted access. A malformed entire file fails the batch rather than being quarantined row by row. Dashboard values represent synthetic authorization data only.

## Interview preparation

- ETL vs ELT: this project transforms before writing the warehouse. BigQuery staging and SQL MERGE could implement ELT instead.
- Why star schema? Facts store events; dimensions provide descriptive keys for joins and analytics.
- Why integer paise? Avoid floating-point rounding when storing money.
- Why two layers of deduplication? A file hash skips exact replay; the ID and row hash catch repeated transactions across different files.
- What if the pipeline fails? An atomic transaction rolls back the fact, dimension, audit and reject writes; retry the same file.
- How do you verify correctness? Reconcile incoming counts, test invalid input and check reports against fact counts.
- How would you scale? Stage incoming chunks, use database-side merge, partition by date, introduce monitoring and avoid loading all existing IDs into Python memory.

## Suggested resume bullets (after running and understanding the code yourself)

**FinFlow — Credit Card Transaction Data Engineering Pipeline | Python, Pandas, SQL, SQLAlchemy, Pytest**

- Developed a batch ETL pipeline to process 10,011 synthetic credit-card transaction records, implementing schema validation, incremental loading and duplicate detection.
- Designed a relational star schema and wrote SQL joins, CTEs and window functions to analyze spending, merchant categories and transaction decline rates.
- Implemented batch-level reconciliation, rejected-record quarantine, idempotent reruns and automated tests for data quality and pipeline reliability.

Only add optional tools to the technology list after testing them yourself. This is a personal project, not professional work performed for American Express.
