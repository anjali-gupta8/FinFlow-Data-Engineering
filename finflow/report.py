"""Export SQL analytics as CSV and a standalone HTML dashboard."""
import argparse
from pathlib import Path
import pandas as pd
from sqlalchemy import text
from finflow.pipeline import ROOT, engine_for

REPORTS = ['daily_metrics','category_metrics','top_customers','reconciliation']

def export(directory=Path('output'), url=None):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    engine = engine_for(url)
    sections = []
    try:
        with engine.connect() as con:
            totals = pd.read_sql(text('SELECT COUNT(*) AS transactions, SUM(CASE WHEN status=\'APPROVED\' THEN amount_minor ELSE 0 END)/100.0 AS approved_value_inr FROM fact_transaction'), con).iloc[0]
            sections.append(f'<div class="stats"><div><small>Unique transactions</small><strong>{int(totals.transactions):,}</strong></div><div><small>Approved value (INR)</small><strong>₹{float(totals.approved_value_inr or 0):,.2f}</strong></div></div>')
            for name in REPORTS:
                df = pd.read_sql(text((ROOT / 'sql' / f'{name}.sql').read_text()), con)
                df.to_csv(directory / f'{name}.csv', index=False)
                sections.append(f'<h2>{name.replace("_", " ").title()}</h2>')
                if name == 'category_metrics' and not df.empty:
                    maximum = df.approved_value_inr.max() or 1
                    for row in df.itertuples():
                        from html import escape
                        sections.append(f'<div class="barrow"><span>{escape(row.merchant_category)}</span><div class="track"><div class="bar" style="width:{100*row.approved_value_inr/maximum:.1f}%"></div></div><b>₹{row.approved_value_inr:,.0f}</b></div>')
                sections.append(df.to_html(index=False, border=0, classes='report', float_format=lambda x: f'{x:,.2f}'))
    finally:
        engine.dispose()
    style = '''body{font:15px system-ui;color:#163047;background:#f2f6fa;margin:0}main{max-width:1040px;margin:auto;padding:32px}h1{margin-bottom:4px}h2{margin-top:34px}.stats{display:flex;gap:16px;flex-wrap:wrap}.stats>div{background:white;border:1px solid #dbe4eb;border-radius:12px;padding:20px;flex:1}small{display:block;color:#536a7b}strong{font-size:30px;display:block;margin-top:8px}.report{border-collapse:collapse;width:100%;background:white;font-variant-numeric:tabular-nums}td,th{padding:9px;border-bottom:1px solid #dbe4eb;text-align:right}td:first-child,th:first-child{text-align:left}th{background:#e1edf4}.barrow{display:grid;grid-template-columns:110px 1fr 135px;gap:12px;align-items:center;margin:10px 0}.track{background:#dbe4eb;border-radius:4px;overflow:hidden}.bar{height:16px;background:#16768b}b{text-align:right}.scroll{overflow-x:auto}'''
    dashboard = directory / 'dashboard.html'
    dashboard.write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FinFlow Analytics</title><style>'+style+'</style><main><h1>FinFlow Analytics</h1><p>Synthetic credit card authorizations · INR · UTC</p><div class="scroll">'+''.join(sections)+'</div></main></html>', encoding='utf-8')
    return dashboard

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=Path('output'))
    parser.add_argument('--db-url', default=None)
    args = parser.parse_args()
    print(export(args.directory, args.db_url))
