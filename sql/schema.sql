CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id VARCHAR(64) PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS dim_merchant (
    merchant_id VARCHAR(64) PRIMARY KEY,
    merchant_category VARCHAR(64) NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_date (
    date_key VARCHAR(10) PRIMARY KEY,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    day INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS fact_transaction (
    transaction_id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL REFERENCES dim_customer(customer_id),
    merchant_id VARCHAR(64) NOT NULL REFERENCES dim_merchant(merchant_id),
    date_key VARCHAR(10) NOT NULL REFERENCES dim_date(date_key),
    event_time VARCHAR(40) NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    currency VARCHAR(3) NOT NULL CHECK (currency = 'INR'),
    status VARCHAR(12) NOT NULL CHECK (status IN ('APPROVED','DECLINED')),
    payload_hash VARCHAR(64) NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_fact_date ON fact_transaction(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_customer ON fact_transaction(customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_merchant ON fact_transaction(merchant_id);
CREATE TABLE IF NOT EXISTS pipeline_audit (
    batch_hash VARCHAR(64) PRIMARY KEY,
    source_file TEXT NOT NULL,
    loaded_at VARCHAR(40) NOT NULL,
    raw_rows INTEGER NOT NULL,
    inserted_rows INTEGER NOT NULL,
    duplicate_rows INTEGER NOT NULL,
    rejected_rows INTEGER NOT NULL,
    CHECK (raw_rows = inserted_rows + duplicate_rows + rejected_rows)
);
CREATE TABLE IF NOT EXISTS rejected_transaction (
    batch_hash VARCHAR(64) NOT NULL REFERENCES pipeline_audit(batch_hash),
    row_number INTEGER NOT NULL,
    reason TEXT NOT NULL,
    raw_payload TEXT NOT NULL,
    PRIMARY KEY (batch_hash,row_number)
);
