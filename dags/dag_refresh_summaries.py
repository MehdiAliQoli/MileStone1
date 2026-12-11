from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator


def refresh():
    from src.query.optimize import (
        export_inventory_partitioned_parquet,
        export_iot_partitioned_parquet,
        refresh_summaries,
    )
    from src.transform.duck import connect
    con = connect()
    try:
        refresh_summaries(con)
        if con.execute("SELECT count(*) FROM fact_inventory_snapshot").fetchall()[0][0] > 0:
            export_inventory_partitioned_parquet(con)
        if con.execute("SELECT count(*) FROM fact_iot_telemetry").fetchall()[0][0] > 0:
            export_iot_partitioned_parquet(con)
    finally:
        con.close()


def publish_business_mart():
    from src.bi.publish import publish
    publish()


def stats_snapshot():
    from src.storage_stats import snapshot
    snapshot()


with DAG("dag_refresh_summaries", start_date=datetime(2026, 1, 1),
         schedule=None, catchup=False, tags=["pharma"]) as dag:
    t_refresh = PythonOperator(task_id="refresh_summary_tables", python_callable=refresh)
    t_publish = PythonOperator(task_id="publish_bi_tables", python_callable=publish_business_mart)
    t_stats = PythonOperator(task_id="storage_stats_snapshot", python_callable=stats_snapshot)
    t_refresh >> t_publish >> t_stats