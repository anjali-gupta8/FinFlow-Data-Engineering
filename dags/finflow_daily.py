"""Optional Airflow DAG (Airflow 2.10). Set FINFLOW_HOME and FINFLOW_DB_URL.
Mount the repository and install requirements in the Airflow environment.
"""
from datetime import datetime, timezone, timedelta
import os
import sys
from pathlib import Path
from airflow import DAG
from airflow.operators.python import PythonOperator

HOME = Path(os.environ.get('FINFLOW_HOME', '/opt/airflow/finflow'))
sys.path.insert(0, str(HOME))
from finflow.pipeline import run
from finflow.report import export

with DAG('finflow_daily', start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
         schedule='0 2 * * *', catchup=False, max_active_runs=1,
         default_args={'retries': 2, 'retry_delay': timedelta(minutes=5)},
         tags=['finance','etl']) as dag:
    load = PythonOperator(task_id='validate_and_load', python_callable=run,
                          op_kwargs={'directory': HOME / 'data/raw', 'url': os.environ.get('FINFLOW_DB_URL', f'sqlite:///{HOME}/data/finflow.db')}, do_xcom_push=False)
    report = PythonOperator(task_id='export_metrics', python_callable=export,
                            op_kwargs={'directory': HOME / 'output', 'url': os.environ.get('FINFLOW_DB_URL', f'sqlite:///{HOME}/data/finflow.db')}, do_xcom_push=False)
    load >> report
