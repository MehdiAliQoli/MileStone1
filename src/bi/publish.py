import io
from datetime import datetime, timezone

import pandas as pd
import psycopg2
from psycopg2 import sql

from src.config import BASE_DIR, PG
from src.transform.duck import connect


EXPORTS = {
    "bi_sales_channel_monthly": "bi_sales_channel_monthly.sql",
    "bi_demand_monthly": "bi_demand_monthly.sql",
    "bi_medicine_velocity": "bi_medicine_velocity.sql",
}

INTEGER_COLUMNS = {
    "bi_sales_channel_monthly": ("units_sold", "transactions"),
    "bi_demand_monthly": (
        "forecast_packs",
        "requested_packs",
        "received_packs",
        "unfulfilled_packs",
    ),
    "bi_medicine_velocity": ("units_sold_3m",),
}


def _read_export(con, filename):
    query = (BASE_DIR / "sql" / "bi" / filename).read_text()
    return con.execute(query).df()


def publish():
    started_at = datetime.now(timezone.utc)
    duck = connect(read_only=True)
    try:
        exports = {table: _read_export(duck, query) for table, query in EXPORTS.items()}
    finally:
        duck.close()

    for table, columns in INTEGER_COLUMNS.items():
        for column in columns:
            exports[table][column] = pd.to_numeric(
                exports[table][column], errors="raise"
            ).astype("Int64")

    pg = psycopg2.connect(**PG)
    try:
        with pg, pg.cursor() as cur:
            cur.execute((BASE_DIR / "sql" / "bi" / "create_bi_tables.sql").read_text())
            for table, frame in exports.items():
                cur.execute(
                    sql.SQL("TRUNCATE TABLE {}").format(sql.Identifier(table))
                )
                buffer = io.StringIO()
                frame.astype(object).where(pd.notna(frame), None).to_csv(
                    buffer, index=False, header=False, na_rep=""
                )
                buffer.seek(0)
                statement = sql.SQL(
                    "COPY {} FROM STDIN WITH (FORMAT csv)"
                ).format(sql.Identifier(table))
                cur.copy_expert(statement.as_string(cur), buffer)

            cur.execute(
                """
                INSERT INTO bi_refresh_log
                    (started_at, completed_at, sales_rows, demand_rows, velocity_rows)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    started_at,
                    datetime.now(timezone.utc),
                    len(exports["bi_sales_channel_monthly"]),
                    len(exports["bi_demand_monthly"]),
                    len(exports["bi_medicine_velocity"]),
                ),
            )
    finally:
        pg.close()

    counts = {table: len(frame) for table, frame in exports.items()}
    print(f"Published BI tables: {counts}")
    return counts
