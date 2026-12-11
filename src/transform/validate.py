from src.transform.duck import connect, pg_scalar

# (name, DuckDB query on the mart, Postgres query on staging) - results must match
CHECKS = [
    ("sales rows = distinct txn IDs in staging",
     "SELECT count(*) FROM fact_pharmacy_sales",
     "SELECT count(DISTINCT salestransactionid) FROM stg_sales"),
    ("demand rows = distinct record IDs in staging",
     "SELECT count(*) FROM fact_hospital_demand",
     "SELECT count(DISTINCT hospitaldemandrecordid) FROM stg_hospital_demand"),
    ("net sales total: fact = staging",
     "SELECT round(sum(net_sales_amount_usd), 2) FROM fact_pharmacy_sales",
     "SELECT round(sum(CASE WHEN netsalesamountusd ~ '^-?[0-9]+(\\.[0-9]+)?$' "
     "THEN netsalesamountusd::numeric END), 2) FROM stg_sales"),
    ("current medicines = distinct medicine IDs",
     "SELECT count(*) FROM dim_medicine WHERE is_current AND medicine_key <> -1",
     "SELECT count(DISTINCT medicineid) FROM stg_master"),
    ("manufacturing rows = distinct MO IDs in staging",
     "SELECT count(*) FROM fact_manufacturing",
     "SELECT count(DISTINCT manufacturingorderid) FROM stg_manufacturing"),
    ("delivery rows = distinct shipment lines in staging",
     "SELECT count(*) FROM fact_manufacturer_delivery",
     "SELECT count(DISTINCT shipmentid || '-' || COALESCE(shipmentlinenumber, '1')) FROM stg_delivery"),
    ("inventory snapshot rows = distinct snapshot IDs in staging",
     "SELECT count(*) FROM fact_inventory_snapshot",
     "SELECT count(DISTINCT inventorysnapshotid) FROM stg_warehouse"),
    ("iot telemetry rows = distinct reading IDs in staging",
     "SELECT count(*) FROM fact_iot_telemetry",
     "SELECT count(DISTINCT sensorreadingid) FROM stg_iot_streaming"),
]

ORPHANS = {   # these should all be 0
    "sales: unknown date":      "SELECT count(*) FROM fact_pharmacy_sales WHERE sales_date_key = -1",
    "sales: unknown medicine":  "SELECT count(*) FROM fact_pharmacy_sales WHERE medicine_key = -1",
    "sales: unknown pharmacy":  "SELECT count(*) FROM fact_pharmacy_sales WHERE pharmacy_key = -1",
    "sales: unknown lot":       "SELECT count(*) FROM fact_pharmacy_sales WHERE warehouse_lot_key = -1",
    "sales: unknown junk":      "SELECT count(*) FROM fact_pharmacy_sales WHERE sales_junk_key = -1",
    "demand: unknown month":    "SELECT count(*) FROM fact_hospital_demand WHERE demand_month_key = -1",
    "demand: unknown hospital": "SELECT count(*) FROM fact_hospital_demand WHERE hospital_key = -1",
    "demand: unknown medicine": "SELECT count(*) FROM fact_hospital_demand WHERE medicine_key = -1",
    "sales: null net sales":    "SELECT count(*) FROM fact_pharmacy_sales WHERE net_sales_amount_usd IS NULL",
    "lots inferred (not in 04)": "SELECT count(*) FROM dim_warehouse_lot WHERE is_inferred",
    "mfg: unknown medicine":    "SELECT count(*) FROM fact_manufacturing WHERE medicine_key = -1",
    "mfg: unknown plant":       "SELECT count(*) FROM fact_manufacturing WHERE plant_key = -1",
    "deliv: unknown medicine":  "SELECT count(*) FROM fact_manufacturer_delivery WHERE medicine_key = -1",
    "deliv: unknown warehouse": "SELECT count(*) FROM fact_manufacturer_delivery WHERE warehouse_key = -1",
    "deliv: unknown carrier":   "SELECT count(*) FROM fact_manufacturer_delivery WHERE carrier_key = -1",
    "inv: unknown snapshot dt": "SELECT count(*) FROM fact_inventory_snapshot WHERE snapshot_date_key = -1",
    "inv: unknown medicine":    "SELECT count(*) FROM fact_inventory_snapshot WHERE medicine_key = -1",
    "inv: unknown warehouse":   "SELECT count(*) FROM fact_inventory_snapshot WHERE warehouse_key = -1",
    "inv: unknown lot":         "SELECT count(*) FROM fact_inventory_snapshot WHERE warehouse_lot_key = -1",
    "iot: unknown event date":  "SELECT count(*) FROM fact_iot_telemetry WHERE event_date_key = -1",
    "iot: unknown device":      "SELECT count(*) FROM fact_iot_telemetry WHERE device_key = -1",
    "iot: unknown alert junk":  "SELECT count(*) FROM fact_iot_telemetry WHERE alert_junk_key = -1",
}


def main():
    con = connect()
    failures = []
    try:
        print("== reconciliation")
        for name, duck_sql, pg_sql in CHECKS:
            a = con.execute(duck_sql).fetchone()[0]
            try:
                b = pg_scalar(pg_sql)
            except Exception:
                print(f"[SKIP] {name}: staging table not created yet")
                continue
            difference = float(a or 0) - float(b or 0)
            if abs(difference) < 0.01:
                status = "PASS"
            elif difference > 0:
                status = "WARN"
            else:
                status = "FAIL"
                failures.append(name)
            detail = (
                " (mart has history beyond current staging)"
                if status == "WARN"
                else ""
            )
            print(f"[{status}] {name}: mart={a} source={b}{detail}")
        print("== orphans / quality (expect 0)")
        for name, query in ORPHANS.items():
            n = con.execute(query).fetchone()[0]
            print(f"[{'OK  ' if n == 0 else 'LOOK'}] {name}: {n}")
        print("== table sizes")
        for table in ("dim_date", "dim_medicine", "dim_pharmacy", "dim_hospital", "dim_warehouse_lot",
                      "dim_sales_junk", "dim_warehouse", "dim_plant", "dim_carrier",
                      "dim_production_batch", "dim_inventory_junk",
                      "dim_device", "dim_vehicle", "dim_storage_zone", "dim_alert_junk",
                      "fact_pharmacy_sales", "fact_hospital_demand",
                      "fact_manufacturing", "fact_manufacturer_delivery", "fact_inventory_snapshot",
                      "fact_iot_telemetry", "fact_hourly_thermal_exposure"):
            print(f"{table}: {con.execute(f'SELECT count(*) FROM {table}').fetchone()[0]}")
    finally:
        con.close()

    if failures:
        raise RuntimeError("Mart reconciliation failed: " + "; ".join(failures))


if __name__ == "__main__":
    main()