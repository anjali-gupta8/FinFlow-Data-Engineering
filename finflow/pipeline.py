"""Batch ETL: extract CSV, validate with Pandas, load a relational star schema."""
import argparse
import hashlib
import io
import json
import logging
import os
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, event, text
from finflow.generate import COLUMNS

ROOT = Path(__file__).resolve().parents[1]
LOG = logging.getLogger(__name__)

def engine_for(url=None):
    url = url or os.environ.get('FINFLOW_DB_URL', 'sqlite:///data/finflow.db')
    if url.startswith('sqlite:///') and not url.endswith(':memory:'):
        Path(url.removeprefix('sqlite:///')).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url)
    if engine.dialect.name == 'sqlite':
        @event.listens_for(engine, 'connect')
        def enable_fk(connection, _):
            connection.execute('PRAGMA foreign_keys=ON')
    return engine

def init_db(engine):
    with engine.begin() as con:
        for stmt in (ROOT / 'sql/schema.sql').read_text().split(';'):
            if stmt.strip():
                con.execute(text(stmt))

def normalize(raw):
    """Return canonical row or raise ValueError; monetary values stored as paise."""
    r = {k: str(raw[k]).strip() for k in COLUMNS}
    for key in ('transaction_id','customer_id','merchant_id','merchant_category'):
        if not r[key] or len(r[key]) > 64:
            raise ValueError(f'invalid {key}')
    try:
        timestamp = pd.Timestamp(r['event_time'])
        if pd.isna(timestamp) or timestamp.tzinfo is None:
            raise ValueError('timezone required')
        timestamp = timestamp.tz_convert('UTC')
    except (ValueError, TypeError, OverflowError):
        raise ValueError('invalid event_time') from None
    try:
        amount = Decimal(r['amount'])
        if not amount.is_finite() or amount <= 0 or amount > Decimal('100000000'):
            raise ValueError('amount out of range')
        minor = amount * 100
        if minor != minor.to_integral_value():
            raise ValueError('fractional paise')
    except (InvalidOperation, ValueError):
        raise ValueError('invalid amount') from None
    if r['currency'].upper() != 'INR':
        raise ValueError('unsupported currency')
    if r['status'].upper() not in {'APPROVED','DECLINED'}:
        raise ValueError('invalid status')
    row = dict(transaction_id=r['transaction_id'], customer_id=r['customer_id'],
               merchant_id=r['merchant_id'], merchant_category=r['merchant_category'],
               event_time=timestamp.isoformat(), date_key=timestamp.date().isoformat(),
               amount_minor=int(minor), currency='INR', status=r['status'].upper())
    row['payload_hash'] = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
    return row

def process_file(engine, path):
    """Single-writer batch; all warehouse and audit writes commit atomically."""
    blob = Path(path).read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    frame = pd.read_csv(io.BytesIO(blob), dtype=str, keep_default_na=False)
    if set(frame.columns) != set(COLUMNS):
        raise ValueError(f'{path}: unexpected schema; expected {COLUMNS}')
    with engine.begin() as con:
        if con.execute(text('SELECT 1 FROM pipeline_audit WHERE batch_hash=:h'), {'h':digest}).first():
            LOG.info('Skipped previously committed batch %s', path)
            return {'skipped': True, 'source_file':Path(path).name}
        existing = dict(con.execute(text('SELECT transaction_id,payload_hash FROM fact_transaction')).all())
        merchants = dict(con.execute(text('SELECT merchant_id,merchant_category FROM dim_merchant')).all())
        accepted, rejected = [], []
        duplicates = 0
        for number, raw in enumerate(frame.to_dict('records'), start=2):
            try:
                row = normalize(raw)
                tid, mid = row['transaction_id'], row['merchant_id']
                if tid in existing:
                    if existing[tid] == row['payload_hash']:
                        duplicates += 1
                        continue
                    raise ValueError('conflicting transaction_id')
                if mid in merchants and merchants[mid] != row['merchant_category']:
                    raise ValueError('conflicting merchant category')
                existing[tid] = row['payload_hash']
                merchants[mid] = row['merchant_category']
                accepted.append(row)
            except ValueError as exc:
                rejected.append({'batch_hash':digest,'row_number':number,'reason':str(exc),
                                 'raw_payload':json.dumps(raw, sort_keys=True)})
        if accepted:
            con.execute(text('INSERT INTO dim_customer (customer_id) VALUES (:customer_id) ON CONFLICT (customer_id) DO NOTHING'), accepted)
            con.execute(text('INSERT INTO dim_merchant (merchant_id,merchant_category) VALUES (:merchant_id,:merchant_category) ON CONFLICT (merchant_id) DO NOTHING'), accepted)
            dates = {r['date_key'] for r in accepted}
            con.execute(text('INSERT INTO dim_date (date_key,year,month,day) VALUES (:date_key,:year,:month,:day) ON CONFLICT (date_key) DO NOTHING'),
                        [dict(date_key=d,year=int(d[:4]),month=int(d[5:7]),day=int(d[8:10])) for d in sorted(dates)])
            con.execute(text('''INSERT INTO fact_transaction (transaction_id,customer_id,merchant_id,date_key,event_time,amount_minor,currency,status,payload_hash)
                                VALUES (:transaction_id,:customer_id,:merchant_id,:date_key,:event_time,:amount_minor,:currency,:status,:payload_hash)'''), accepted)
        audit = dict(batch_hash=digest,source_file=Path(path).name,loaded_at=datetime.now(timezone.utc).isoformat(),
                     raw_rows=len(frame),inserted_rows=len(accepted),duplicate_rows=duplicates,rejected_rows=len(rejected))
        con.execute(text('''INSERT INTO pipeline_audit (batch_hash,source_file,loaded_at,raw_rows,inserted_rows,duplicate_rows,rejected_rows)
                            VALUES (:batch_hash,:source_file,:loaded_at,:raw_rows,:inserted_rows,:duplicate_rows,:rejected_rows)'''), audit)
        if rejected:
            con.execute(text('INSERT INTO rejected_transaction (batch_hash,row_number,reason,raw_payload) VALUES (:batch_hash,:row_number,:reason,:raw_payload)'), rejected)
    LOG.info('Loaded %s: %s', path, audit)
    return audit

def run(directory=Path('data/raw'), url=None):
    engine = engine_for(url)
    try:
        init_db(engine)
        files = sorted(Path(directory).glob('*.csv'))
        if not files:
            raise FileNotFoundError(f'No CSV files in {directory}')
        return [process_file(engine, path) for path in files]
    finally:
        engine.dispose()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=Path('data/raw'))
    parser.add_argument('--db-url', default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    for result in run(args.directory, args.db_url):
        print(json.dumps(result))
