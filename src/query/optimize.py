import argparse
import shutil
import statistics

from src.config import WAREHOUSE_DIR
from src.query.run_query import run_and_log
from src.transform.duck import connect, run_sql_file

INDEXES = [
    ("idx_sales_date",      "fact_pharmacy_sales",        "sales_date_key"),
    ("idx_sales_medicine",  "fact_pharmacy_sales",        "medicine_key"),
    ("idx_sales_junk",      "fact_pharmacy_sales",        "sales_junk_key"),
    ("idx_demand_month",    "fact_hospital_demand",       "demand_month_key"),
    ("idx_demand_medicine", "fact_hospital_demand",       "medicine_key"),
    ("idx_inv_snap_date",   "fact_inventory_snapshot",    "snapshot_date_key"),
    ("idx_inv_warehouse",   "fact_inventory_snapshot",    "warehouse_key"),
    ("idx_inv_medicine",    "fact_inventory_snapshot",    "medicine_key"),
    ("idx_deliv_dispatch",  "fact_manufacturer_delivery", "dispatch_date_key"),
    ("idx_deliv_warehouse", "fact_manufacturer_delivery", "warehouse_key"),
    ("idx_iot_event_date",  "fact_iot_telemetry",         "event_date_key"),
    ("idx_iot_device",      "fact_iot_telemetry",         "device_key"),
    ("idx_iot_warehouse",   "fact_iot_telemetry",         "warehouse_key"),
    ("idx_iot_shipment",    "fact_iot_telemetry",         "shipment_id"),
]

PARQUET_DIR = WAREHOUSE_DIR / "parquet" / "fact_sales"
INV_PARQUET_DIR = WAREHOUSE_DIR / "parquet" / "fact_inventory_snapshot"
IOT_PARQUET_DIR = WAREHOUSE_DIR / "parquet" / "fact_iot_telemetry"


def create_indexes(con):
    for name, table, col in INDEXES:
        con.execute(f"CREATE INDEX IF NOT EXISTS {name} ON {table}({col})")
    print(f"created {len(INDEXES)} indexes")


def drop_indexes(con):
    for name, _, _ in INDEXES:
        con.execute(f"DROP INDEX IF EXISTS {name}")
    print("dropped indexes")


def refresh_summaries(con):
    """Rebuild summary tables. Airflow runs this after every transform."""
    run_sql_file(con, "sql/summary/create_summaries.sql")
    for t in (
        "agg_sales_monthly",
        "agg_demand_monthly",
        "agg_inventory_daily_warehouse",
        "agg_near_expiry_latest",
        "agg_replenishment_otif_monthly",
        "agg_thermal_excursion_daily",
        "agg_carrier_otif_telemetry",
        "agg_batch_traceability_risk",
    ):
        print(f"{t}: {con.execute(f'SELECT count(*) FROM {t}').fetchall()[0][0]} rows")


def export_iot_partitioned_parquet(con):
    """Partition fact_iot_telemetry by year/month for fast cold-chain time-range scans."""
    IOT_PARQUET_DIR.parent.mkdir(parents=True, exist_ok=True)
    if IOT_PARQUET_DIR.exists():
        shutil.rmtree(IOT_PARQUET_DIR, ignore_errors=True)

    path = IOT_PARQUET_DIR.as_posix()
    con.execute(f"""
        COPY (
            SELECT f.*, d.cal_year, d.cal_month
            FROM fact_iot_telemetry f
            JOIN dim_event_date d ON d.date_key = f.event_date_key
        )
        TO '{path}' (FORMAT PARQUET, PARTITION_BY (cal_year, cal_month), OVERWRITE_OR_IGNORE true)
    """)
    n_files = sum(1 for _ in IOT_PARQUET_DIR.rglob("*.parquet"))
    print(f"exported partitioned IoT Parquet: {n_files} files in {path}")
    return path


def export_inventory_partitioned_parquet(con):
    """Partition fact_inventory_snapshot by SnapshotDate as required by Phase 2."""
    INV_PARQUET_DIR.parent.mkdir(parents=True, exist_ok=True)
    if INV_PARQUET_DIR.exists():
        shutil.rmtree(INV_PARQUET_DIR, ignore_errors=True)

    path = INV_PARQUET_DIR.as_posix()
    con.execute(f"""
        COPY (
            SELECT f.*, d.full_date AS snapshot_date
            FROM fact_inventory_snapshot f
            JOIN dim_snapshot_date d ON d.date_key = f.snapshot_date_key
        )
        TO '{path}' (FORMAT PARQUET, PARTITION_BY (snapshot_date), OVERWRITE_OR_IGNORE true)
    """)
    n_files = sum(1 for _ in INV_PARQUET_DIR.rglob("*.parquet"))
    print(f"exported partitioned inventory Parquet: {n_files} files in {path}")
    return path


def export_partitioned_parquet(con):
    """Write fact sales to Parquet partitioned by year/month. Returns the POSIX path."""
    # DuckDB creates only the last folder, not its parents, so create
    # warehouse/parquet first (this was the "path not found" error on Windows).
    PARQUET_DIR.parent.mkdir(parents=True, exist_ok=True)

    # Start clean so a rerun never leaves stale partitions from older data.
    if PARQUET_DIR.exists():
        shutil.rmtree(PARQUET_DIR, ignore_errors=True)

    path = PARQUET_DIR.as_posix()
    con.execute(f"""
        COPY (SELECT f.*, d.cal_year, d.cal_month
              FROM fact_pharmacy_sales f
              JOIN dim_date d ON d.date_key = f.sales_date_key)
        TO '{path}' (FORMAT PARQUET, PARTITION_BY (cal_year, cal_month), OVERWRITE_OR_IGNORE true)
    """)
    n_files = sum(1 for _ in PARQUET_DIR.rglob("*.parquet"))
    print(f"exported partitioned Parquet: {n_files} files in {path}")
    return path


def partition_benchmark(con, repeat=5):
    """Partitioned Parquet (year/month) vs the single DuckDB table, for a one-month query."""
    path = export_partitioned_parquet(con)

    y, m = con.execute(
        "SELECT cal_year, cal_month FROM dim_date "
        "WHERE date_key = (SELECT max(sales_date_key) FROM fact_pharmacy_sales)").fetchone()
    print(f"benchmarking month {y}-{m:02d}")

    variants = {
        "single_table": f"""
            SELECT sum(f.net_sales_amount_usd), count(*) FROM fact_pharmacy_sales f
            JOIN dim_date d ON d.date_key = f.sales_date_key
            WHERE d.cal_year = {y} AND d.cal_month = {m}""",
        "partitioned_parquet": f"""
            SELECT sum(net_sales_amount_usd), count(*)
            FROM read_parquet('{path}/**/*.parquet', hive_partitioning = true)
            WHERE cal_year = {y} AND cal_month = {m}""",
    }
    for variant, sql in variants.items():
        con.execute(sql).fetchall()   # warm-up (not logged)
        times = [run_and_log(con, "q5_single_month_revenue", variant, sql)[0]
                 for _ in range(repeat)]
        print(f"q5_single_month_revenue {variant:<20} "
              f"median={statistics.median(times):.1f} ms   min={min(times):.1f} ms")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--indexes", action="store_true")
    ap.add_argument("--drop-indexes", action="store_true")
    ap.add_argument("--summaries", action="store_true")
    ap.add_argument("--partition", action="store_true")
    args = ap.parse_args()

    con = connect()
    try:
        if args.indexes:
            create_indexes(con)
        if args.drop_indexes:
            drop_indexes(con)
        if args.summaries:
            refresh_summaries(con)
        if args.partition:
            partition_benchmark(con)
    finally:
        con.close()