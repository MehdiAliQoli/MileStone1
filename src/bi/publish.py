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
    "bi_inventory_warehouse_daily": "bi_inventory_warehouse_daily.sql",
    "bi_near_expiry_risk": "bi_near_expiry_risk.sql",
    "bi_fefo_warehouse_zone": "bi_fefo_warehouse_zone.sql",
    "bi_iot_thermal_excursion": "bi_iot_thermal_excursion.sql",
    "bi_iot_breach_events": "bi_iot_breach_events.sql",
    "bi_carrier_otif_freight": "bi_carrier_otif_freight.sql",
    "bi_batch_traceability_risk": "bi_batch_traceability_risk.sql",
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
    "bi_inventory_warehouse_daily": (
        "snapshot_lots",
        "total_closing_packs",
        "total_available_packs",
        "total_bin_capacity_packs",
        "stockout_lots",
        "stockout_risk_lots",
        "overstock_lots",
        "near_expiry_lots",
        "fefo_compliant_lots",
    ),
    "bi_near_expiry_risk": (
        "cold_chain_flag",
        "lot_count",
        "available_packs",
        "closing_packs",
        "min_days_to_expiry",
    ),
    "bi_fefo_warehouse_zone": (
        "total_snapshots",
        "fefo_compliant_lots",
        "fefo_non_compliant_lots",
        "expired_packs",
        "damaged_packs",
    ),
    "bi_iot_thermal_excursion": (
        "event_hour",
        "reading_count",
        "temp_breach_count",
        "humidity_breach_count",
        "total_breach_count",
        "door_open_events",
    ),
    "bi_iot_breach_events": ("door_open_flag",),
    "bi_carrier_otif_freight": (
        "cold_chain_required",
        "shipment_lines",
        "on_time_lines",
        "in_full_lines",
        "otif_lines",
        "excursion_shipments",
        "shipped_packs",
        "received_packs",
        "damaged_packs",
        "short_packs",
    ),
    "bi_batch_traceability_risk": (
        "cold_chain_flag",
        "otif_flag",
        "transit_breaches",
        "storage_breaches",
        "current_available_packs",
    ),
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
                    (started_at, completed_at, sales_rows, demand_rows, velocity_rows,
                     inventory_daily_rows, near_expiry_rows, fefo_zone_rows,
                     iot_thermal_rows, iot_breach_rows, carrier_otif_rows, batch_trace_rows)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    started_at,
                    datetime.now(timezone.utc),
                    len(exports["bi_sales_channel_monthly"]),
                    len(exports["bi_demand_monthly"]),
                    len(exports["bi_medicine_velocity"]),
                    len(exports["bi_inventory_warehouse_daily"]),
                    len(exports["bi_near_expiry_risk"]),
                    len(exports["bi_fefo_warehouse_zone"]),
                    len(exports["bi_iot_thermal_excursion"]),
                    len(exports["bi_iot_breach_events"]),
                    len(exports["bi_carrier_otif_freight"]),
                    len(exports["bi_batch_traceability_risk"]),
                ),
            )
    finally:
        pg.close()

    counts = {table: len(frame) for table, frame in exports.items()}
    print(f"Published BI tables: {counts}")
    return counts
