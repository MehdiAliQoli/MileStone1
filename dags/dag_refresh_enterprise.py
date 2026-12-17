from datetime import datetime, timedelta, timezone

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.sensors.python import PythonSensor

from src.bi.enterprise import (
    TASK_SLA_SECONDS, ingest_generated, marts_ready, prepare, publish_inventory,
    record_attempt, refresh_mart_summaries, simulate, transform_marts,
)
from src.bi.publish import publish
from src.storage_stats import snapshot
from src.transform.validate import main as validate


with DAG(
    "dag_refresh_enterprise",
    description="Phase 4 bonus: Simulate the supply chain and refresh the inventory fact constellation",
    start_date=datetime(2026, 12, 1, tzinfo=timezone.utc),
    schedule="*/15 * * * *",
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=True,
    tags=["pharma", "phase-4", "bonus"],
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
        "retry_exponential_backoff": True,
        "on_success_callback": record_attempt,
        "on_failure_callback": record_attempt,
        "on_retry_callback": record_attempt,
        "sla": timedelta(seconds=TASK_SLA_SECONDS),
    },
) as dag:
    t_prepare = PythonOperator(task_id="prepare_staging", python_callable=prepare)
    t_generate = PythonOperator(task_id="simulate_sources", python_callable=simulate, retries=0)
    t_ingest = PythonOperator(task_id="ingest_batch_and_stream", python_callable=ingest_generated)
    t_transform = PythonOperator(task_id="transform_marts", python_callable=transform_marts)
    t_ready = PythonSensor(task_id="wait_for_all_marts", python_callable=marts_ready,
                           mode="reschedule", poke_interval=15, timeout=120)
    t_validate = PythonOperator(task_id="validate_marts", python_callable=validate)
    t_refresh = PythonOperator(task_id="refresh_summary_tables", python_callable=refresh_mart_summaries)
    t_publish = PythonOperator(task_id="publish_phase_dashboards", python_callable=publish)
    t_inventory = PythonOperator(task_id="publish_inventory_constellation", python_callable=publish_inventory)
    t_stats = PythonOperator(task_id="storage_stats_snapshot", python_callable=snapshot)

    t_prepare >> t_generate >> t_ingest >> t_transform >> t_ready >> t_validate
    t_validate >> t_refresh >> t_publish >> t_inventory >> t_stats
