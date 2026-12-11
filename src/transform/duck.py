import io

import duckdb
import pandas as pd
import psycopg2

from src.config import BASE_DIR, DUCKDB_PATH, PG

# staging table -> temp table holding only the NEW rows (since last watermark)
SLICES = {
    "stg_master": "new_master",
    "stg_manufacturing": "new_manufacturing",
    "stg_delivery": "new_delivery",
    "stg_warehouse": "new_warehouse",
    "stg_sales": "new_sales",
    "stg_hospital_demand": "new_demand",
    "stg_iot_streaming": "new_iot",
}


def connect(read_only=False):
    DUCKDB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(DUCKDB_PATH), read_only=read_only)


def pg_scalar(sql):
    """Run a single-value query against Postgres staging."""
    conn = psycopg2.connect(**PG)
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchone()[0]
    finally:
        conn.close()


def run_sql_file(con, relpath):
    con.execute((BASE_DIR / relpath).read_text())


def _fetch_slice(table, last_row_id):
    """Pull staging rows with _row_id > last_row_id into a DataFrame (all text)."""
    conn = psycopg2.connect(**PG)
    buf = io.StringIO()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass(%s)", (table,))
            if cur.fetchone()[0] is None:
                return None
            cur.execute(f"SELECT max(_row_id) FROM {table}")
            source_max_row_id = cur.fetchone()[0]
            if source_max_row_id is not None and source_max_row_id < last_row_id:
                print(
                    f"[reset] {table} source row IDs end at {source_max_row_id}, "
                    f"below watermark {last_row_id}; rereading the current staging table"
                )
                last_row_id = 0
            cur.copy_expert(
                f"COPY (SELECT * FROM {table} WHERE _row_id > {int(last_row_id)} "
                f"ORDER BY _row_id) TO STDOUT WITH (FORMAT csv, HEADER true)", buf)
    finally:
        conn.close()
    buf.seek(0)
    df = pd.read_csv(buf, dtype=str, keep_default_na=False, na_values=[""])
    return df.astype(object).where(df.notna(), None)


def stage_slices(con):
    wm = dict(con.execute("SELECT source_table, last_row_id FROM etl_watermark").fetchall())
    # If Phase 2 fact_inventory_snapshot was just created (0 rows) while stg_warehouse
    # already had a Phase 1 watermark (for dim_warehouse_lot), replay stg_warehouse once.
    if wm.get("stg_warehouse", 0) > 0:
        inv_count = con.execute("SELECT count(*) FROM fact_inventory_snapshot").fetchall()[0][0]
        if inv_count == 0:
            print("[backfill] fact_inventory_snapshot is empty; resetting stg_warehouse watermark to 0")
            wm["stg_warehouse"] = 0
    if wm.get("stg_iot_streaming", 0) > 0:
        iot_count = con.execute("SELECT count(*) FROM fact_iot_telemetry").fetchall()[0][0]
        if iot_count == 0:
            print("[backfill] fact_iot_telemetry is empty; resetting stg_iot_streaming watermark to 0")
            wm["stg_iot_streaming"] = 0

    counts = {}
    for stg, tmp in SLICES.items():
        df = _fetch_slice(stg, wm.get(stg, 0))
        if df is None:
            con.execute(f"CREATE OR REPLACE TEMP TABLE {tmp} AS SELECT NULL::BIGINT AS _row_id WHERE 1=0")
            counts[stg] = 0
            continue
        con.register("df_slice", df)
        cols = [c for c in df.columns if c != "_row_id"]
        select = ", ".join(f'CAST("{c}" AS VARCHAR) AS "{c}"' for c in cols)
        con.execute(f"CREATE OR REPLACE TEMP TABLE {tmp} AS "
                    f"SELECT {select}, CAST(_row_id AS BIGINT) AS _row_id FROM df_slice")
        con.unregister("df_slice")
        counts[stg] = len(df)
    return counts


def advance_watermarks(con):
    for stg, tmp in SLICES.items():
        mx = con.execute(f"SELECT max(_row_id) FROM {tmp}").fetchall()[0][0]
        if mx is not None:
            con.execute("INSERT OR REPLACE INTO etl_watermark VALUES (?, ?)", [stg, int(mx)])