
# FinFlow — Financial Transaction Data Engineering Pipeline

FinFlow is an end-to-end batch data engineering pipeline designed to process, validate, transform and analyze synthetic credit card transaction data. It demonstrates ETL workflows, data warehousing, data quality management and SQL-based financial analytics.

## Features

- Batch ingestion of financial transaction datasets
- Data cleaning and transformation using Python and Pandas
- Schema validation and invalid transaction detection
- Duplicate detection and prevention
- Incremental data loading and idempotent processing
- Relational data warehouse using a star schema
- Batch-level data reconciliation and audit logging
- SQL-based financial analytics
- Automated testing using Pytest
- HTML analytics dashboard

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Pipeline development |
| Pandas | Data processing and transformation |
| SQL | Data querying and analytics |
| SQLite | Local relational data warehouse |
| SQLAlchemy | Database connectivity |
| Pytest | Automated testing |
| HTML & CSS | Analytics dashboard |
| GitHub Actions | Continuous integration configuration |

Optional PostgreSQL and Apache Airflow configurations are also included.

## System Architecture

```mermaid
flowchart TD
    A[Raw Transaction CSV Files] --> B[Data Extraction]
    B --> C[Data Validation and Transformation]
    C --> D[Duplicate Detection]
    D --> E[Data Warehouse]
    C --> F[Rejected Records]
    D --> G[Pipeline Audit]
    E --> H[SQL Analytics]
    H --> I[Analytics Dashboard]
```

## Data Warehouse Design

The warehouse follows a star schema with a central transaction fact table connected to customer, merchant and date dimensions.

```mermaid
erDiagram
    DIM_CUSTOMER ||--o{ FACT_TRANSACTION : contains
    DIM_MERCHANT ||--o{ FACT_TRANSACTION : processes
    DIM_DATE ||--o{ FACT_TRANSACTION : occurs_on

    DIM_CUSTOMER {
        string customer_id PK
    }

    DIM_MERCHANT {
        string merchant_id PK
        string merchant_category
    }

    DIM_DATE {
        string date_key PK
        int year
        int month
        int day
    }

    FACT_TRANSACTION {
        string transaction_id PK
        string customer_id FK
        string merchant_id FK
        string date_key FK
        int amount_minor
        string currency
        string status
        string event_time
    }
```

Additional tables maintain pipeline audit records and rejected transactions.

## ETL Workflow

### 1. Extraction

Transaction records are ingested from multiple synthetic CSV batches using Pandas.

### 2. Transformation

The pipeline performs:

- Transaction schema validation
- Timestamp normalization to UTC
- Amount and currency validation
- Transaction status validation
- Duplicate detection using transaction IDs and payload hashes
- Conversion of monetary amounts into integer paise

### 3. Loading

Valid records are loaded into the relational data warehouse. Invalid records are stored separately with their rejection reasons.

Database transactions ensure that warehouse and audit updates are committed atomically.

### 4. Analytics

SQL queries generate business insights, including:

- Daily transaction volume
- Approved and declined transactions
- Transaction decline rates
- Merchant-category spending
- Top customers by approved transaction value
- Batch reconciliation metrics

## Project Structure

```text
finflow/
├── finflow/
│   ├── __init__.py
│   ├── generate.py
│   ├── pipeline.py
│   └── report.py
├── sql/
│   ├── schema.sql
│   ├── daily_metrics.sql
│   ├── category_metrics.sql
│   ├── top_customers.sql
│   └── reconciliation.sql
├── dags/
│   └── finflow_daily.py
├── tests/
│   └── test_pipeline.py
├── .github/
│   └── workflows/
│       └── ci.yml
├── compose.yaml
├── requirements.txt
├── requirements-postgres.txt
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11 or later
- Git
- pip

### 1. Clone the repository

```bash
git clone https://github.com/anjali-gupta8/FinFlow-Data-Engineering.git
cd FinFlow-Data-Engineering
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Generate synthetic transaction data

```bash
python -m finflow.generate --rows 10000
```

### 5. Execute the ETL pipeline

```bash
python -m finflow.pipeline
```

### 6. Generate analytics reports

```bash
python -m finflow.report
```

Open `output/dashboard.html` in a web browser to view the analytics dashboard.

### 7. Run automated tests

```bash
python -m pytest -q
```

## Pipeline Execution Results

The pipeline was evaluated using a reproducible synthetic transaction dataset.

| Metric | Result |
|---|---:|
| Raw transaction records | 10,011 |
| Valid transactions loaded | 10,000 |
| Duplicate records detected | 7 |
| Invalid records rejected | 4 |
| Reconciliation difference | 0 |
| Automated tests passed | 4/4 |

Previously committed batches are skipped on subsequent executions, preventing duplicate data ingestion.

## Data Quality and Reliability

The pipeline implements multiple mechanisms to maintain data integrity:

- Schema and field-level validation
- Primary and foreign key constraints
- File-level and record-level deduplication
- Rejected-record quarantine
- Atomic database transactions
- Batch audit logging
- Automated reconciliation checks

The reconciliation rule ensures:

```text
Raw Records = Inserted Records + Duplicate Records + Rejected Records
```

## Design Decisions and Limitations

- Monetary amounts are stored as integer paise to avoid floating-point precision errors.
- The star schema separates transaction events from descriptive dimensions.
- File and payload hashes support reliable, repeatable batch processing.
- SQLite provides a lightweight local execution environment.
- The current pipeline uses in-memory processing and a single-writer architecture.
- PostgreSQL and Apache Airflow configurations are included as optional integrations and have not yet been integration-tested.

## Future Enhancements

- Apache Airflow integration and workflow monitoring
- PostgreSQL integration testing
- Google Cloud Storage and BigQuery integration
- Large-scale processing using Apache Spark
- Real-time data ingestion using Apache Kafka
- Interactive business intelligence dashboards
- Enhanced data quality monitoring and alerting

## Dataset

All transaction records are synthetically generated for demonstration and educational purposes. No real customer information, credit card numbers or confidential financial data is used.
