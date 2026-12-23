from pathlib import Path
import pandas as pd
import pytest
from sqlalchemy import text
from finflow.generate import generate
from finflow.pipeline import engine_for, init_db, process_file, run, normalize
from finflow.report import export

@pytest.fixture
def sample(tmp_path):
    raw = tmp_path / 'raw'
    generate(raw, 100)
    url = f'sqlite:///{tmp_path}/test.db'
    return raw, url

def test_reconciliation_and_replay(sample):
    raw, url = sample
    batches = run(raw,url)
    assert sum(x['raw_rows'] for x in batches) == 111
    assert sum(x['inserted_rows'] for x in batches) == 100
    assert sum(x['duplicate_rows'] for x in batches) == 7
    assert sum(x['rejected_rows'] for x in batches) == 4
    assert all(x['skipped'] for x in run(raw,url))
    engine = engine_for(url)
    with engine.connect() as c:
        assert c.execute(text('SELECT COUNT(*) FROM fact_transaction')).scalar_one() == 100
        assert c.execute(text('SELECT COUNT(*) FROM pipeline_audit')).scalar_one() == 2
        reasons = set(c.execute(text('SELECT reason FROM rejected_transaction')).scalars())
        assert reasons == {'invalid amount','invalid event_time','unsupported currency','conflicting transaction_id'}
    engine.dispose()

def test_schema_failure_no_load(sample):
    raw,url = sample
    path = raw / 'broken.csv'
    path.write_text('wrong,columns\n1,2\n')
    engine = engine_for(url)
    init_db(engine)
    with pytest.raises(ValueError,match='unexpected schema'):
        process_file(engine,path)
    with engine.connect() as c:
        assert c.execute(text('SELECT COUNT(*) FROM pipeline_audit')).scalar_one() == 0
    engine.dispose()

def test_money_and_utc(sample):
    raw,_ = sample
    row = pd.read_csv(raw / 'batch_001.csv',dtype=str).iloc[0].to_dict()
    row['amount'] = '10.23'
    row['event_time'] = '2026-01-02T01:00:00+05:30'
    normalized = normalize(row)
    assert normalized['amount_minor'] == 1023
    assert normalized['date_key'] == '2026-01-01'
    row['amount'] = '0.001'
    with pytest.raises(ValueError): normalize(row)

def test_reports(sample,tmp_path):
    raw,url = sample
    run(raw,url)
    path = export(tmp_path / 'output',url)
    assert path.exists()
    df = pd.read_csv(path.parent / 'reconciliation.csv')
    assert df['difference'].eq(0).all()
    daily = pd.read_csv(path.parent / 'daily_metrics.csv')
    assert daily.transaction_count.sum() == 100
