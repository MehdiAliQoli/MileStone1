SALES_SQL = """
INSERT OR IGNORE INTO fact_pharmacy_sales (
    sales_transaction_id, sales_date_key, medicine_key, pharmacy_key, warehouse_lot_key,
    sales_junk_key, production_batch_id, quantity_sold_packs, gross_sales_amount_usd,
    discount_amount_usd, net_sales_amount_usd, cost_of_goods_sold_usd, gross_margin_usd,
    sales_tax_usd, returned_quantity_packs, days_to_expiry_at_sale, delivery_otif_flag,
    return_flag, src_row_id)
SELECT s.salestransactionid,
       m_dkey(s.sale_date),
       COALESCE(m.medicine_key, -1),
       COALESCE(p.pharmacy_key, -1),
       COALESCE(w.warehouse_lot_key, -1),
       COALESCE(j.sales_junk_key, -1),
       s.productionbatchid,
       m_int(s.quantitysoldpacks), m_num(s.grosssalesamountusd), m_num(s.discountamountusd),
       m_num(s.netsalesamountusd), m_num(s.costofgoodssoldusd), m_num(s.grossmarginusd),
       m_num(s.salestaxusd), m_int(s.returnedquantitypacks), m_int(s.daystoexpiryatsale),
       m_flag(s.deliveryotifflag), m_flag(s.returnflag), s._row_id
FROM (SELECT *, m_date(salesdate) AS sale_date
      FROM new_sales WHERE salestransactionid IS NOT NULL) s
LEFT JOIN dim_medicine m
       ON m.medicine_id = s.medicineid
      AND COALESCE(s.sale_date, CURRENT_DATE) BETWEEN m.valid_from AND m.valid_to
LEFT JOIN dim_pharmacy p       ON p.pharmacy_id = s.pharmacyid
LEFT JOIN dim_warehouse_lot w  ON w.warehouse_lot_id = s.warehouselotid
LEFT JOIN dim_sales_junk j
       ON j.sales_channel = COALESCE(s.saleschannel, 'Unknown')
      AND j.payment_method = COALESCE(s.paymentmethod, 'Unknown')
      AND j.payer_type = COALESCE(s.payertype, 'Unknown')
      AND j.customer_segment = COALESCE(s.customersegment, 'Unknown')
      AND j.promotion_code = COALESCE(s.promotioncode, 'Unknown')
"""

DEMAND_SQL = """
INSERT OR IGNORE INTO fact_hospital_demand (
    hospital_demand_record_id, demand_month_key, hospital_key, medicine_key,
    forecast_demand_packs, requested_quantity_packs, approved_quantity_packs,
    received_quantity_packs, emergency_request_quantity_packs, dispensed_quantity_packs,
    consumed_quantity_packs, wastage_quantity_packs, opening_stock_packs, closing_stock_packs,
    unfulfilled_demand_packs, stockout_days, service_level_pct, estimated_disease_cases,
    demand_trend_index, average_lead_time_days, src_row_id)
SELECT d.hospitaldemandrecordid,
       m_dkey(d.month_start),
       COALESCE(h.hospital_key, -1),
       COALESCE(m.medicine_key, -1),
       m_int(d.forecastdemandpacks), m_int(d.requestedquantitypacks), m_int(d.approvedquantitypacks),
       m_int(d.receivedquantitypacks), m_int(d.emergencyrequestquantitypacks),
       m_int(d.dispensedquantitypacks), m_int(d.consumedquantitypacks), m_int(d.wastagequantitypacks),
       m_int(d.openingstockpacks), m_int(d.closingstockpacks), m_int(d.unfulfilleddemandpacks),
       m_int(d.stockoutdays), m_num(d.servicelevelpct), m_int(d.estimateddiseasecases),
       m_num(d.demandtrendindex), m_num(d.averageleadtimedays), d._row_id
FROM (SELECT *, CAST(date_trunc('month', m_date(demandmonth)) AS DATE) AS month_start
      FROM new_demand WHERE hospitaldemandrecordid IS NOT NULL) d
LEFT JOIN dim_hospital h ON h.hospital_id = d.hospitalid
LEFT JOIN dim_medicine m
       ON m.medicine_id = d.medicineid
      AND COALESCE(d.month_start, CURRENT_DATE) BETWEEN m.valid_from AND m.valid_to
"""


MANUFACTURING_SQL = """
INSERT OR IGNORE INTO fact_manufacturing (
    manufacturing_order_id, order_date_key, release_date_key, expiry_date_key,
    medicine_key, plant_key, production_batch_key,
    planned_quantity_packs, actual_quantity_packs, rejected_quantity_packs, released_quantity_packs,
    yield_pct, manufacturing_lead_time_days, setup_hours, run_hours, downtime_hours, delay_days,
    labor_cost_usd, material_cost_usd, overhead_cost_usd, total_manufacturing_cost_usd,
    cost_per_released_pack_usd, deviation_flag, src_row_id)
SELECT f.manufacturingorderid,
       m_dkey(f.order_dt),
       m_dkey(f.release_dt),
       m_dkey(f.expiry_dt),
       COALESCE(m.medicine_key, -1),
       COALESCE(p.plant_key, -1),
       COALESCE(b.production_batch_key, -1),
       m_int(f.plannedquantitypacks), m_int(f.actualquantitypacks),
       m_int(f.rejectedquantitypacks), m_int(f.releasedquantitypacks),
       m_num(f.yieldpct), m_int(f.manufacturingleadtimedays),
       m_num(f.setuphours), m_num(f.runhours), m_num(f.downtimehours), m_int(f.delaydays),
       m_num(f.laborcostusd), m_num(f.materialcostusd), m_num(f.overheadcostusd),
       m_num(f.totalmanufacturingcostusd), m_num(f.costperreleasedpackusd),
       m_flag(f.deviationflag), f._row_id
FROM (SELECT *, m_date(orderdate) AS order_dt, m_date(batchreleasedate) AS release_dt,
             m_date(expirydate) AS expiry_dt
      FROM new_manufacturing WHERE manufacturingorderid IS NOT NULL) f
LEFT JOIN dim_medicine m
       ON m.medicine_id = f.medicineid
      AND COALESCE(f.order_dt, CURRENT_DATE) BETWEEN m.valid_from AND m.valid_to
LEFT JOIN dim_plant p            ON p.plant_id = f.plantid
LEFT JOIN dim_production_batch b ON b.production_batch_id = f.productionbatchid
"""

DELIVERY_SQL = """
INSERT OR IGNORE INTO fact_manufacturer_delivery (
    delivery_line_id, shipment_id, shipment_line_number,
    dispatch_date_key, promised_date_key, actual_delivery_date_key,
    medicine_key, plant_key, warehouse_key, carrier_key, production_batch_key,
    manufacturing_order_id, shipped_quantity_packs, received_quantity_packs,
    damaged_quantity_packs, short_quantity_packs, distance_miles, transit_hours,
    freight_cost_usd, freight_cost_per_pack_usd, cold_chain_required_flag,
    on_time_delivery_flag, in_full_delivery_flag, otif_flag, temperature_excursion_flag,
    src_row_id)
SELECT d.shipmentid || '-' || COALESCE(d.shipmentlinenumber, '1'),
       d.shipmentid,
       CAST(COALESCE(m_int(d.shipmentlinenumber), 1) AS INTEGER),
       m_dkey(d.dispatch_dt),
       m_dkey(d.promised_dt),
       m_dkey(d.actual_dt),
       COALESCE(m.medicine_key, -1),
       COALESCE(p.plant_key, -1),
       COALESCE(w.warehouse_key, -1),
       COALESCE(c.carrier_key, -1),
       COALESCE(b.production_batch_key, -1),
       d.manufacturingorderid,
       m_int(d.shippedquantitypacks), m_int(d.receivedquantitypacks),
       m_int(d.damagedquantitypacks), m_int(d.shortquantitypacks),
       m_num(d.distancemiles), m_num(d.transithours),
       m_num(d.freightcostusd), m_num(d.freightcostperpackusd),
       m_flag(d.coldchainrequiredflag), m_flag(d.ontimedeliveryflag),
       m_flag(d.infulldeliveryflag), m_flag(d.otifflag),
       m_flag(d.temperatureexcursionflag), d._row_id
FROM (SELECT *, m_date(dispatchdate) AS dispatch_dt, m_date(promiseddeliverydate) AS promised_dt,
             m_date(actualdeliverydate) AS actual_dt
      FROM new_delivery WHERE shipmentid IS NOT NULL) d
LEFT JOIN dim_medicine m
       ON m.medicine_id = d.medicineid
      AND COALESCE(d.dispatch_dt, CURRENT_DATE) BETWEEN m.valid_from AND m.valid_to
LEFT JOIN dim_plant p            ON p.plant_id = d.originplantid
LEFT JOIN dim_warehouse w        ON w.warehouse_id = d.destinationwarehouseid
LEFT JOIN dim_carrier c          ON c.carrier_id = d.carrierid
LEFT JOIN dim_production_batch b ON b.production_batch_id = d.productionbatchid
"""

INVENTORY_SQL = """
INSERT OR IGNORE INTO fact_inventory_snapshot (
    inventory_snapshot_id, snapshot_date_key, expiry_date_key,
    medicine_key, warehouse_key, warehouse_lot_key, inventory_junk_key, production_batch_key,
    inbound_shipment_id, days_to_expiry,
    opening_quantity_packs, received_quantity_packs, putaway_quantity_packs,
    quarantine_quantity_packs, available_quantity_packs, reserved_quantity_packs,
    picked_quantity_packs, shipped_quantity_packs, transfer_in_quantity_packs,
    transfer_out_quantity_packs, damaged_quantity_packs, expired_quantity_packs,
    adjustment_quantity_packs, closing_quantity_packs, allocated_bin_capacity_packs,
    stockout_flag, near_expiry_flag, fefo_compliance_flag, cycle_count_performed_flag,
    cycle_count_variance_packs, dock_to_stock_hours, order_picking_accuracy_pct,
    stockout_risk_flag, overstock_flag, at_risk_value_usd, src_row_id)
SELECT w.inventorysnapshotid,
       m_dkey(w.snap_dt),
       m_dkey(w.exp_dt),
       COALESCE(m.medicine_key, -1),
       COALESCE(wh.warehouse_key, -1),
       COALESCE(wl.warehouse_lot_key, -1),
       COALESCE(j.inventory_junk_key, -1),
       COALESCE(b.production_batch_key, -1),
       w.inboundshipmentid,
       m_int(w.daystoexpiry),
       m_int(w.openingquantitypacks), m_int(w.receivedquantitypacks), m_int(w.putawayquantitypacks),
       m_int(w.quarantinequantitypacks), m_int(w.availablequantitypacks), m_int(w.reservedquantitypacks),
       m_int(w.pickedquantitypacks), m_int(w.shippedquantitypacks), m_int(w.transferinquantitypacks),
       m_int(w.transferoutquantitypacks), m_int(w.damagedquantitypacks), m_int(w.expiredquantitypacks),
       m_int(w.adjustmentquantitypacks), m_int(w.closingquantitypacks), m_int(w.allocatedbincapacitypacks),
       m_flag(w.stockoutflag), m_flag(w.nearexpiryflag), m_flag(w.fefocomplianceflag),
       m_flag(w.cyclecountperformedflag), m_int(w.cyclecountvariancepacks),
       m_num(w.docktostockhours), m_num(w.orderpickingaccuracypct),
       CASE WHEN COALESCE(m_flag(w.stockoutflag), 0) = 1
              OR (COALESCE(m_int(w.allocatedbincapacitypacks), 0) > 0
                  AND COALESCE(m_int(w.closingquantitypacks), 0) <= 0.15 * m_int(w.allocatedbincapacitypacks))
            THEN 1 ELSE 0 END,
       CASE WHEN COALESCE(m_int(w.allocatedbincapacitypacks), 0) > 0
             AND COALESCE(m_int(w.closingquantitypacks), 0) > m_int(w.allocatedbincapacitypacks)
            THEN 1 ELSE 0 END,
       CASE WHEN COALESCE(m_int(w.daystoexpiry), 9999) <= 90
            THEN COALESCE(m_int(w.availablequantitypacks), m_int(w.closingquantitypacks), 0)
                 * COALESCE(m.wholesale_price_usd, m.unit_manufacturing_cost_usd, 0)
            ELSE 0 END,
       w._row_id
FROM (SELECT *, m_date(snapshotdate) AS snap_dt, m_date(batchexpirydate) AS exp_dt
      FROM new_warehouse WHERE inventorysnapshotid IS NOT NULL) w
LEFT JOIN dim_medicine m
       ON m.medicine_id = w.medicineid
      AND COALESCE(w.snap_dt, CURRENT_DATE) BETWEEN m.valid_from AND m.valid_to
LEFT JOIN dim_warehouse wh        ON wh.warehouse_id = w.warehouseid
LEFT JOIN dim_warehouse_lot wl    ON wl.warehouse_lot_id = w.warehouselotid
LEFT JOIN dim_production_batch b  ON b.production_batch_id = w.productionbatchid
LEFT JOIN dim_inventory_junk j
       ON j.storage_zone_id = COALESCE(w.storagezoneid, 'Unknown')
      AND j.storage_condition = COALESCE(w.storagecondition, 'Unknown')
      AND j.inventory_status = COALESCE(w.inventorystatus, 'Unknown')
      AND j.warehouse_activity_status = COALESCE(w.warehouseactivitystatus, 'Unknown')
"""


def _has_rows(con, tmp):
    return con.execute(f"SELECT count(*) FROM {tmp}").fetchall()[0][0] > 0


def _load(con, table, sql):
    before = con.execute(f"SELECT count(*) FROM {table}").fetchall()[0][0]
    con.execute(sql)
    return con.execute(f"SELECT count(*) FROM {table}").fetchall()[0][0] - before


def load_fact_sales(con):
    if not _has_rows(con, "new_sales"):
        return 0
    return _load(con, "fact_pharmacy_sales", SALES_SQL)


def load_fact_demand(con):
    if not _has_rows(con, "new_demand"):
        return 0
    return _load(con, "fact_hospital_demand", DEMAND_SQL)


def load_fact_manufacturing(con):
    if not _has_rows(con, "new_manufacturing"):
        return 0
    return _load(con, "fact_manufacturing", MANUFACTURING_SQL)


def load_fact_delivery(con):
    if not _has_rows(con, "new_delivery"):
        return 0
    return _load(con, "fact_manufacturer_delivery", DELIVERY_SQL)


def load_fact_inventory_snapshot(con):
    if not _has_rows(con, "new_warehouse"):
        return 0
    return _load(con, "fact_inventory_snapshot", INVENTORY_SQL)


IOT_SQL = """
INSERT OR IGNORE INTO fact_iot_telemetry (
    sensor_reading_id, event_date_key, event_hour, event_timestamp_utc, ingestion_timestamp_utc,
    device_key, warehouse_key, storage_zone_key, vehicle_key, alert_junk_key,
    shipment_id, sscc18, asset_type, event_sequence_number,
    temperature_c, relative_humidity_pct, storage_min_temp_c, storage_max_temp_c, max_humidity_pct,
    temp_deviation_c, latitude, longitude, shock_g, battery_level_pct, signal_strength_dbm,
    data_latency_seconds, temperature_breach_flag, humidity_breach_flag, threshold_breach_flag,
    door_open_flag, late_arrival_flag, src_row_id)
SELECT i.sensorreadingid,
       m_dkey(CAST(i.evt_ts AS DATE)),
       COALESCE(CAST(hour(i.evt_ts) AS INTEGER), 0),
       i.evt_ts,
       i.ing_ts,
       COALESCE(d.device_key, -1),
       COALESCE(w.warehouse_key, -1),
       COALESCE(z.storage_zone_key, -1),
       COALESCE(v.vehicle_key, -1),
       COALESCE(aj.alert_junk_key, -1),
       i.shipmentid,
       i.sscc18,
       i.assettype,
       m_int(i.eventsequencenumber),
       i.temp_c,
       m_num(i.relativehumiditypct),
       i.t_min,
       i.t_max,
       m_num(i.maxhumiditypct),
       CASE WHEN i.temp_c IS NOT NULL AND i.t_max IS NOT NULL AND i.temp_c > i.t_max THEN i.temp_c - i.t_max
            WHEN i.temp_c IS NOT NULL AND i.t_min IS NOT NULL AND i.temp_c < i.t_min THEN i.t_min - i.temp_c
            ELSE 0 END,
       CAST(TRY_CAST(i.latitude AS DOUBLE) AS DECIMAL(18,6)),
       CAST(TRY_CAST(i.longitude AS DOUBLE) AS DECIMAL(18,6)),
       m_num(i.shockg),
       m_num(i.batterylevelpct),
       m_num(i.signalstrengthdbm),
       m_int(i.datalatencyseconds),
       COALESCE(m_flag(i.temperaturebreachflag), 0),
       COALESCE(m_flag(i.humiditybreachflag), 0),
       COALESCE(m_flag(i.thresholdbreachflag), 0),
       COALESCE(m_flag(i.dooropenflag), 0),
       COALESCE(m_flag(i.latearrivalflag), 0),
       i._row_id
FROM (
    SELECT *,
           CAST(TRY_CAST(eventtimestamputc AS TIMESTAMPTZ) AS TIMESTAMP) AS evt_ts,
           CAST(TRY_CAST(ingestiontimestamputc AS TIMESTAMPTZ) AS TIMESTAMP) AS ing_ts,
           m_num(temperaturec) AS temp_c,
           m_num(storagemintempc) AS t_min,
           m_num(storagemaxtempc) AS t_max
    FROM new_iot WHERE sensorreadingid IS NOT NULL
) i
LEFT JOIN dim_device d        ON d.device_id = i.deviceid
LEFT JOIN dim_warehouse w     ON w.warehouse_id = i.warehouseid
LEFT JOIN dim_storage_zone z  ON z.storage_zone_id = i.storagezoneid
LEFT JOIN dim_vehicle v       ON v.vehicle_id = i.deviceid AND i.assettype = 'Shipment'
LEFT JOIN dim_alert_junk aj
       ON aj.alert_severity = COALESCE(i.alertseverity, 'Unknown')
      AND aj.reading_quality = COALESCE(i.readingquality, 'Unknown')
      AND aj.temperature_breach_flag = COALESCE(m_flag(i.temperaturebreachflag), 0)
      AND aj.humidity_breach_flag = COALESCE(m_flag(i.humiditybreachflag), 0)
      AND aj.threshold_breach_flag = COALESCE(m_flag(i.thresholdbreachflag), 0)
      AND aj.door_open_flag = COALESCE(m_flag(i.dooropenflag), 0)
      AND aj.late_arrival_flag = COALESCE(m_flag(i.latearrivalflag), 0)
"""

HOURLY_EXPOSURE_SQL = """
INSERT OR REPLACE INTO fact_hourly_thermal_exposure (
    exposure_id, event_date_key, event_hour, device_key, warehouse_key,
    storage_zone_key, vehicle_key, asset_type,
    reading_count, min_temp_c, max_temp_c, avg_temp_c, avg_humidity_pct,
    max_shock_g, temp_breach_count, humidity_breach_count, total_breach_count,
    door_open_events, excursion_degree_hours, thermal_compliance_pct)
WITH touched AS (
    SELECT DISTINCT
           COALESCE(d.device_key, -1) AS device_key,
           m_dkey(CAST(TRY_CAST(i.eventtimestamputc AS TIMESTAMPTZ) AS DATE)) AS event_date_key,
           COALESCE(CAST(hour(CAST(TRY_CAST(i.eventtimestamputc AS TIMESTAMPTZ) AS TIMESTAMP)) AS INTEGER), 0) AS event_hour
    FROM new_iot i
    LEFT JOIN dim_device d ON d.device_id = i.deviceid
    WHERE i.sensorreadingid IS NOT NULL
)
SELECT CAST(f.device_key AS VARCHAR) || '-' || CAST(f.event_date_key AS VARCHAR) || '-' || CAST(f.event_hour AS VARCHAR),
       f.event_date_key,
       f.event_hour,
       f.device_key,
       MAX(f.warehouse_key),
       MAX(f.storage_zone_key),
       MAX(f.vehicle_key),
       MAX(f.asset_type),
       COUNT(*),
       MIN(f.temperature_c),
       MAX(f.temperature_c),
       ROUND(AVG(f.temperature_c), 4),
       ROUND(AVG(f.relative_humidity_pct), 4),
       MAX(f.shock_g),
       SUM(f.temperature_breach_flag),
       SUM(f.humidity_breach_flag),
       SUM(f.threshold_breach_flag),
       SUM(f.door_open_flag),
       ROUND(AVG(f.temp_deviation_c), 4),
       ROUND(100.0 * SUM(CASE WHEN f.threshold_breach_flag = 0 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2)
FROM fact_iot_telemetry f
JOIN touched t
  ON t.device_key = f.device_key
 AND t.event_date_key = f.event_date_key
 AND t.event_hour = f.event_hour
GROUP BY f.device_key, f.event_date_key, f.event_hour
"""


def load_fact_iot_telemetry(con):
    if not _has_rows(con, "new_iot"):
        return 0
    return _load(con, "fact_iot_telemetry", IOT_SQL)


def load_fact_hourly_thermal_exposure(con):
    if not _has_rows(con, "new_iot"):
        return 0
    return _load(con, "fact_hourly_thermal_exposure", HOURLY_EXPOSURE_SQL)


FACT_STEPS = [
    ("fact_pharmacy_sales", load_fact_sales),
    ("fact_hospital_demand", load_fact_demand),
    ("fact_manufacturing", load_fact_manufacturing),
    ("fact_manufacturer_delivery", load_fact_delivery),
    ("fact_inventory_snapshot", load_fact_inventory_snapshot),
    ("fact_iot_telemetry", load_fact_iot_telemetry),
    ("fact_hourly_thermal_exposure", load_fact_hourly_thermal_exposure),
]