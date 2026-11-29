from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator


def generate_sales():
    from src.generator.generate_sales import generate
    generate(rows=50_000)


def generate_demand():
    from src.generator.generate_demand import generate
    generate()


def ingest_landing_files():
    from src.config import LANDING_DIR
    from src.ingestion.db import get_conn
    from src.ingestion.loader import load_file, load_seed

    load_seed()
    files = sorted(LANDING_DIR.glob("0*_*.csv"))
    print(f"{len(files)} file(s) in landing")
    if not files:
        raise RuntimeError("No source files were generated for ingestion")

    for path in files:
        load_file(path, move=True)

    names = [path.name for path in files]
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT DISTINCT ON (source_file) source_file, status, error_message
                FROM load_log
                WHERE source_file = ANY(%s)
                ORDER BY source_file, load_id DESC
                """,
                (names,),
            )
            results = {name: (status, error) for name, status, error in cur.fetchall()}
    finally:
        conn.close()

    missing = sorted(set(names) - set(results))
    failed = [
        f"{name}: {error or 'load failed'}"
        for name, (status, error) in results.items()
        if status != "success"
    ]
    if missing or failed:
        details = failed + [f"{name}: no load_log record" for name in missing]
        raise RuntimeError("Ingestion did not complete successfully: " + "; ".join(details))


def transform_mart():
    from src.transform.run_transform import run
    run()


def validate_mart():
    from src.transform.validate import main
    main()


def refresh_summaries():
    from src.query.optimize import refresh_summaries as refresh
    from src.transform.duck import connect

    con = connect()
    try:
        refresh(con)
    finally:
        con.close()


def publish_bi_tables():
    from src.bi.publish import publish
    publish()


def snapshot_storage():
    from src.storage_stats import snapshot
    snapshot()


with DAG(
    "dag_generate_data",
    description="Generate new data, run the ETL pipeline, and publish the BI dashboards",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["pharma"],
) as dag:
    t_sales = PythonOperator(task_id="generate_sales", python_callable=generate_sales)
    t_demand = PythonOperator(task_id="generate_demand", python_callable=generate_demand)
    t_ingest = PythonOperator(task_id="ingest_landing_files", python_callable=ingest_landing_files)
    t_transform = PythonOperator(task_id="transform_mart", python_callable=transform_mart)
    t_validate = PythonOperator(task_id="validate_mart", python_callable=validate_mart)
    t_refresh = PythonOperator(task_id="refresh_summary_tables", python_callable=refresh_summaries)
    t_publish = PythonOperator(task_id="publish_bi_tables", python_callable=publish_bi_tables)
    t_stats = PythonOperator(task_id="storage_stats_snapshot", python_callable=snapshot_storage)

    t_sales >> t_demand >> t_ingest >> t_transform >> t_validate >> t_refresh >> t_publish >> t_stats
