"""Airflow task implementations for the enterprise refresh."""

import csv
import io
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone

from src.config import BASE_DIR, LANDING_DIR, PROCESSED_DIR, SEED_DIR
from src.ingestion.db import get_conn, init_schema


SQL_DIR = BASE_DIR / "sql" / "bi"
TASK_SLA_SECONDS = 600


def prepare():
    from src.ingestion.loader import load_seed
    from src.ingestion.stream_loader import stream_seed

    init_schema()
    with closing(get_conn()) as conn, conn, conn.cursor() as cur:
        cur.execute((SQL_DIR / "create_enterprise_tables.sql").read_text())
    load_seed()
    stream_seed()
    check_loads([path.name for path in sorted(SEED_DIR.glob("0*_*.csv"))])


def simulate():
    import pandas as pd

    from src.generator.common import load_state
    from src.generator import (
        generate_delivery, generate_demand, generate_iot, generate_manufacturing,
        generate_master, generate_sales, generate_warehouse,
    )

    state = load_state()
    previous_dates = [
        state[key][:10] for key in (
            "mfg_last_date", "delivery_last_date", "warehouse_last_date",
            "sales_last_date", "demand_last_month", "iot_last_ts",
        ) if key in state
    ]
    latest = max(previous_dates, default="2025-12-31")
    start = str((pd.Timestamp(latest).to_period("M") + 1).start_time.date())

    def generate_supply():
        # Generate shipments first so their new IDs are available to the IoT simulator.
        production = generate_manufacturing.generate(rows=20, window_days=7, window_start=start)
        deliveries = generate_delivery.generate(rows=40, window_days=7, window_start=start)
        return [
            production, deliveries,
            generate_warehouse.generate(rows=700, window_days=7, window_start=start),
            generate_iot.generate(rows=1200, window_days=7, window_start=start,
                                  shipment_file=deliveries),
        ]

    def generate_demand_and_sales():
        return [
            generate_master.generate(),
            generate_sales.generate(rows=1500, window_days=7, window_start=start),
            generate_demand.generate(window_start=start),
        ]

    with ThreadPoolExecutor(max_workers=2) as workers:
        supply = workers.submit(generate_supply)
        demand = workers.submit(generate_demand_and_sales)
        return {"month": start, "files": [path.name for path in supply.result() + demand.result()]}


def check_loads(names):
    if not names:
        raise ValueError("No files were selected for ingestion")
    with closing(get_conn()) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (source_file) source_file, status, rows_loaded, error_message
            FROM load_log WHERE source_file = ANY(%s)
            ORDER BY source_file, load_id DESC
            """,
            (names,),
        )
        by_file = {name: (status, rows, error) for name, status, rows, error in cur.fetchall()}
    failures = []
    for name in names:
        status, rows, error = by_file.get(name, ("missing", 0, None))
        if status != "success" or not rows:
            failures.append(f"{name}: {error or f'{status}, {rows or 0} rows loaded'}")
    if failures:
        raise RuntimeError("Source loads incomplete: " + "; ".join(failures))


def ingest_generated(ti):
    from src.ingestion.loader import load_file
    from src.ingestion.stream_loader import stream_ingest_file

    names = ti.xcom_pull(task_ids="simulate_sources")["files"]
    for name in names:
        path = LANDING_DIR / name
        if (PROCESSED_DIR / name).exists() and not path.exists():
            continue
        if name.startswith("07_"):
            stream_ingest_file(path, chunk_size=300, move=False)
        else:
            load_file(path, move=False)
        check_loads([name])
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        path.replace(PROCESSED_DIR / name)
    check_loads(names)


def transform_marts(ti):
    from src.transform.duck import connect, run_sql_file
    from src.transform.run_transform import run

    year = int(ti.xcom_pull(task_ids="simulate_sources")["month"][:4])
    with closing(connect()) as warehouse:
        run_sql_file(warehouse, "sql/mart/create_dims.sql")
        warehouse.execute(
            "INSERT OR IGNORE INTO dim_date SELECT * FROM calendar_dates(?, ?)",
            [f"{year}-01-01", f"{year + 5}-12-31"],
        )
    run()


def marts_ready():
    from src.transform.duck import connect

    with closing(connect(read_only=True)) as warehouse:
        return warehouse.execute(
            """
            SELECT EXISTS (SELECT 1 FROM fact_pharmacy_sales)
               AND EXISTS (SELECT 1 FROM fact_hospital_demand)
               AND EXISTS (SELECT 1 FROM fact_manufacturing)
               AND EXISTS (SELECT 1 FROM fact_manufacturer_delivery)
               AND EXISTS (SELECT 1 FROM fact_inventory_snapshot)
               AND EXISTS (SELECT 1 FROM fact_iot_telemetry)
               AND EXISTS (SELECT 1 FROM fact_hourly_thermal_exposure)
            """
        ).fetchone()[0]


def refresh_mart_summaries():
    from src.query.optimize import refresh_summaries
    from src.transform.duck import connect

    with closing(connect()) as warehouse:
        refresh_summaries(warehouse)


def publish_inventory(run_id):
    from src.query.run_query import run_and_log
    from src.transform.duck import connect

    with closing(connect(read_only=True)) as warehouse:
        _, rows = run_and_log(
            warehouse, "enterprise_inventory", "constellation",
            (SQL_DIR / "bi_enterprise_inventory.sql").read_text(),
        )
    if not rows:
        raise RuntimeError("The constellation query produced no inventory rows")

    buffer = io.StringIO()
    csv.writer(buffer).writerows(rows)
    buffer.seek(0)
    with closing(get_conn()) as conn, conn, conn.cursor() as cur:
        cur.execute("DELETE FROM bi_enterprise_inventory")
        cur.copy_expert(
            """
            COPY bi_enterprise_inventory (
                month, medicine_id, medicine_name, released_packs, inbound_packs, sold_packs,
                requested_packs, unfulfilled_packs, available_packs, stockout_risk_lots,
                overstock_lots, near_expiry_packs, near_expiry_value_usd, tracked_readings,
                breach_readings, therapeutic_class, storage_requirement
            ) FROM STDIN WITH (FORMAT csv)
            """,
            buffer,
        )
        cur.execute(
            """
            INSERT INTO enterprise_refresh_log (run_id, inventory_rows) VALUES (%s, %s)
            ON CONFLICT (run_id) DO UPDATE SET
                published_at = EXCLUDED.published_at, inventory_rows = EXCLUDED.inventory_rows
            """,
            (run_id, len(rows)),
        )


def record_attempt(context):
    ti = context["task_instance"]
    finished = ti.end_date or datetime.now(timezone.utc)
    error = context.get("exception")
    with closing(get_conn()) as conn, conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO enterprise_task_attempt
                (run_id, task_id, attempt, started_at, finished_at, status, sla_seconds, error_message)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (run_id, task_id, attempt) DO UPDATE SET
                finished_at = EXCLUDED.finished_at, status = EXCLUDED.status,
                error_message = EXCLUDED.error_message
            """,
            (
                ti.run_id, ti.task_id, ti.prev_attempted_tries,
                ti.start_date or finished, finished, ti.state, TASK_SLA_SECONDS,
                str(error)[:1000] if error else None,
            ),
        )
