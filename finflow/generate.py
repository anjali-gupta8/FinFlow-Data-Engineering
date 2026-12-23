"""Create reproducible synthetic transaction CSVs; no real card data."""
import argparse
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pandas as pd

COLUMNS = ['transaction_id','customer_id','merchant_id','merchant_category','event_time','amount','currency','status']

def generate(directory: Path, rows: int = 10000, seed: int = 42):
    if rows < 10:
        raise ValueError('rows must be at least 10')
    directory.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    categories = ['Grocery','Travel','Dining','Retail','Fuel','Entertainment']
    records = []
    for i in range(rows):
        merchant = rng.randrange(1, 101)
        records.append([f'T{i:08}', f'C{rng.randrange(1,501):04}', f'M{merchant:03}',
                        categories[merchant % len(categories)],
                        (start + timedelta(seconds=rng.randrange(30*86400))).isoformat(),
                        f'{rng.randint(100, 2000000)/100:.2f}', 'INR',
                        rng.choices(['APPROVED','DECLINED'], weights=[92,8])[0]])
    frame = pd.DataFrame(records, columns=COLUMNS)
    # Split into two deliveries; deliberately inject replayed and malformed rows.
    cut = rows // 2
    first = frame.iloc[:cut].copy()
    second = frame.iloc[cut:].copy()
    bad = second.iloc[:3].copy()
    bad['transaction_id'] = ['BAD_AMOUNT','BAD_TIME','BAD_CURRENCY']
    bad.loc[bad.index[0], 'amount'] = '-12.50'
    bad.loc[bad.index[1], 'event_time'] = 'not-a-date'
    bad.loc[bad.index[2], 'currency'] = 'USD'
    conflict = first.iloc[[0]].copy()
    conflict['amount'] = '99999999.99'
    first.to_csv(directory / 'batch_001.csv', index=False)
    pd.concat([second, first.iloc[:5], second.iloc[:2], bad, conflict], ignore_index=True).to_csv(directory / 'batch_002.csv', index=False)
    return rows + 11

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=Path('data/raw'))
    parser.add_argument('--rows', type=int, default=10000)
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    print(f'Generated {generate(args.directory, args.rows, args.seed):,} raw rows in {args.directory}')
