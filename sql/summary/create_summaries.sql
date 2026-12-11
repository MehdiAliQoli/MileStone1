-- Rebuilt after every transform run. DuckDB has no materialized views,
-- so these tables play that role (grain: month x medicine x channel / month x medicine).
CREATE OR REPLACE TABLE agg_sales_monthly AS
SELECT d.year_month,
       m.medicine_id,
       m.generic_name,
       m.therapeutic_class,
       j.sales_channel,
       SUM(f.quantity_sold_packs)    AS units_sold,
       SUM(f.returned_quantity_packs) AS returned_units,
       SUM(f.gross_sales_amount_usd) AS gross_sales_usd,
       SUM(f.discount_amount_usd)    AS discount_usd,
       SUM(f.net_sales_amount_usd)   AS net_sales_usd,
       SUM(f.cost_of_goods_sold_usd) AS cogs_usd,
       SUM(f.gross_margin_usd)       AS gross_margin_usd,
       SUM(f.sales_tax_usd)          AS tax_usd,
       COUNT(*)                      AS transactions
FROM fact_pharmacy_sales f
JOIN dim_sales_date d ON d.date_key = f.sales_date_key
JOIN dim_medicine m   ON m.medicine_key = f.medicine_key
JOIN dim_sales_junk j ON j.sales_junk_key = f.sales_junk_key
GROUP BY ALL;

CREATE OR REPLACE TABLE agg_demand_monthly AS
SELECT d.year_month,
       m.medicine_id,
       m.therapeutic_class,
       SUM(f.forecast_demand_packs)    AS forecast_packs,
       SUM(f.requested_quantity_packs) AS requested_packs,
       SUM(f.consumed_quantity_packs)  AS consumed_packs,
       SUM(f.unfulfilled_demand_packs) AS unfulfilled_packs,
       SUM(f.wastage_quantity_packs)   AS wastage_packs,
       SUM(f.stockout_days)            AS stockout_days,
       COUNT(*)                        AS records
FROM fact_hospital_demand f
JOIN dim_demand_month d ON d.date_key = f.demand_month_key
JOIN dim_medicine m     ON m.medicine_key = f.medicine_key
GROUP BY ALL;

-- ===== Phase 2 pre-aggregated summary tables =====
CREATE OR REPLACE TABLE agg_inventory_daily_warehouse AS
SELECT d.full_date                              AS snapshot_date,
       d.year_month,
       w.warehouse_id,
       w.warehouse_name,
       w.region,
       m.therapeutic_class,
       COUNT(*)                                 AS snapshot_lots,
       SUM(f.closing_quantity_packs)            AS total_closing_packs,
       SUM(f.available_quantity_packs)          AS total_available_packs,
       SUM(f.allocated_bin_capacity_packs)      AS total_bin_capacity_packs,
       SUM(f.stockout_flag)                     AS stockout_lots,
       SUM(f.stockout_risk_flag)                AS stockout_risk_lots,
       SUM(f.overstock_flag)                    AS overstock_lots,
       SUM(f.near_expiry_flag)                  AS near_expiry_lots,
       SUM(f.at_risk_value_usd)                 AS at_risk_value_usd,
       SUM(f.fefo_compliance_flag)              AS fefo_compliant_lots
FROM fact_inventory_snapshot f
JOIN dim_snapshot_date d ON d.date_key = f.snapshot_date_key
JOIN dim_warehouse w     ON w.warehouse_key = f.warehouse_key
JOIN dim_medicine m      ON m.medicine_key = f.medicine_key
GROUP BY ALL;

CREATE OR REPLACE TABLE agg_near_expiry_latest AS
WITH latest_dt AS (
    SELECT max(snapshot_date_key) AS max_date_key FROM fact_inventory_snapshot
)
SELECT d.full_date AS snapshot_date,
       w.warehouse_id,
       w.warehouse_name,
       w.region,
       m.medicine_id,
       COALESCE(m.generic_name, m.brand_name, m.medicine_id) AS medicine_name,
       m.therapeutic_class,
       CASE
           WHEN f.days_to_expiry <= 30 THEN '0-30 Days'
           WHEN f.days_to_expiry <= 60 THEN '31-60 Days'
           WHEN f.days_to_expiry <= 90 THEN '61-90 Days'
           ELSE '90+ Days'
       END AS expiry_bucket,
       COUNT(*)                        AS lot_count,
       SUM(f.available_quantity_packs) AS available_packs,
       SUM(f.closing_quantity_packs)   AS closing_packs,
       SUM(f.at_risk_value_usd)        AS at_risk_value_usd,
       MIN(f.days_to_expiry)           AS min_days_to_expiry
FROM fact_inventory_snapshot f
CROSS JOIN latest_dt l
JOIN dim_snapshot_date d ON d.date_key = f.snapshot_date_key
JOIN dim_warehouse w     ON w.warehouse_key = f.warehouse_key
JOIN dim_medicine m      ON m.medicine_key = f.medicine_key
WHERE f.snapshot_date_key = l.max_date_key
  AND f.days_to_expiry <= 90
GROUP BY ALL;

CREATE OR REPLACE TABLE agg_replenishment_otif_monthly AS
SELECT d.year_month,
       w.warehouse_id,
       w.warehouse_name,
       w.region,
       c.carrier_name,
       COUNT(*)                              AS shipment_lines,
       SUM(f.shipped_quantity_packs)         AS shipped_packs,
       SUM(f.received_quantity_packs)        AS received_packs,
       SUM(f.damaged_quantity_packs)         AS damaged_packs,
       SUM(f.freight_cost_usd)               AS freight_cost_usd,
       SUM(f.on_time_delivery_flag)          AS on_time_lines,
       SUM(f.in_full_delivery_flag)          AS in_full_lines,
       SUM(f.otif_flag)                      AS otif_lines,
       AVG(f.transit_hours)                  AS avg_transit_hours
FROM fact_manufacturer_delivery f
JOIN dim_dispatch_date d ON d.date_key = f.dispatch_date_key
JOIN dim_warehouse w     ON w.warehouse_key = f.warehouse_key
JOIN dim_carrier c       ON c.carrier_key = f.carrier_key
GROUP BY ALL;

-- ===== Phase 3 pre-aggregated summary tables =====
CREATE OR REPLACE TABLE agg_thermal_excursion_daily AS
SELECT d.full_date                            AS event_date,
       d.year_month,
       f.event_hour,
       f.asset_type,
       dev.device_id,
       w.warehouse_id,
       COALESCE(w.warehouse_name, 'In-Transit') AS warehouse_name,
       COALESCE(w.region, 'In-Transit')         AS region,
       COALESCE(z.storage_zone_id, dev.device_id) AS zone_or_vehicle,
       COALESCE(z.storage_condition, CASE WHEN v.cold_chain_required_flag = 1 THEN '2-8 C' ELSE 'Controlled' END) AS storage_condition,
       SUM(f.reading_count)                   AS reading_count,
       MIN(f.min_temp_c)                      AS min_temp_c,
       MAX(f.max_temp_c)                      AS max_temp_c,
       ROUND(SUM(f.avg_temp_c * f.reading_count) / NULLIF(SUM(f.reading_count), 0), 2) AS avg_temp_c,
       ROUND(SUM(f.avg_humidity_pct * f.reading_count) / NULLIF(SUM(f.reading_count), 0), 2) AS avg_humidity_pct,
       MAX(f.max_shock_g)                     AS max_shock_g,
       SUM(f.temp_breach_count)               AS temp_breach_count,
       SUM(f.humidity_breach_count)           AS humidity_breach_count,
       SUM(f.total_breach_count)              AS total_breach_count,
       SUM(f.door_open_events)                AS door_open_events,
       ROUND(SUM(f.excursion_degree_hours), 2) AS excursion_degree_hours
FROM fact_hourly_thermal_exposure f
JOIN dim_event_date d        ON d.date_key = f.event_date_key
JOIN dim_device dev          ON dev.device_key = f.device_key
LEFT JOIN dim_warehouse w    ON w.warehouse_key = f.warehouse_key
LEFT JOIN dim_storage_zone z ON z.storage_zone_key = f.storage_zone_key
LEFT JOIN dim_vehicle v      ON v.vehicle_key = f.vehicle_key
GROUP BY ALL;

CREATE OR REPLACE TABLE agg_carrier_otif_telemetry AS
WITH ship_iot AS (
    SELECT shipment_id,
           COUNT(*)                         AS iot_readings,
           SUM(temperature_breach_flag)     AS temp_breaches,
           SUM(threshold_breach_flag)       AS total_breaches,
           AVG(temperature_c)               AS avg_temp_c,
           MAX(shock_g)                     AS max_shock_g
    FROM fact_iot_telemetry
    WHERE shipment_id IS NOT NULL AND shipment_id <> ''
    GROUP BY shipment_id
)
SELECT d.year_month,
       CAST(strptime(d.year_month || '-01', '%Y-%m-%d') AS DATE) AS dispatch_month,
       c.carrier_id,
       c.carrier_name,
       c.transport_mode,
       w.warehouse_id,
       w.warehouse_name,
       w.region,
       COALESCE(f.cold_chain_required_flag, 0) AS cold_chain_required,
       COUNT(*)                              AS shipment_lines,
       SUM(f.on_time_delivery_flag)          AS on_time_lines,
       SUM(f.in_full_delivery_flag)          AS in_full_lines,
       SUM(f.otif_flag)                      AS otif_lines,
       SUM(CASE WHEN COALESCE(s.total_breaches, 0) > 0 OR COALESCE(f.temperature_excursion_flag, 0) = 1 THEN 1 ELSE 0 END) AS excursion_shipments,
       SUM(f.shipped_quantity_packs)         AS shipped_packs,
       SUM(f.received_quantity_packs)        AS received_packs,
       SUM(f.damaged_quantity_packs)         AS damaged_packs,
       SUM(f.short_quantity_packs)           AS short_packs,
       ROUND(SUM(f.freight_cost_usd), 2)     AS freight_cost_usd,
       ROUND(AVG(f.transit_hours), 2)        AS avg_transit_hours,
       ROUND(AVG(f.distance_miles), 1)       AS avg_distance_miles,
       ROUND(AVG(s.avg_temp_c), 2)           AS avg_temp_c,
       ROUND(MAX(s.max_shock_g), 3)          AS max_shock_g
FROM fact_manufacturer_delivery f
JOIN dim_dispatch_date d ON d.date_key = f.dispatch_date_key
JOIN dim_carrier c       ON c.carrier_key = f.carrier_key
JOIN dim_warehouse w     ON w.warehouse_key = f.warehouse_key
LEFT JOIN ship_iot s     ON s.shipment_id = f.shipment_id
GROUP BY ALL;

CREATE OR REPLACE TABLE agg_batch_traceability_risk AS
WITH latest_inv AS (
    SELECT production_batch_key,
           warehouse_key,
           medicine_key,
           SUM(available_quantity_packs) AS current_available_packs,
           SUM(closing_quantity_packs)   AS current_closing_packs
    FROM fact_inventory_snapshot
    WHERE snapshot_date_key = (SELECT max(snapshot_date_key) FROM fact_inventory_snapshot)
    GROUP BY production_batch_key, warehouse_key, medicine_key
),
ship_iot AS (
    SELECT shipment_id,
           SUM(temperature_breach_flag) AS transit_breaches,
           MAX(temperature_c)           AS max_transit_temp_c,
           MIN(temperature_c)           AS min_transit_temp_c
    FROM fact_iot_telemetry
    WHERE shipment_id IS NOT NULL AND shipment_id <> ''
    GROUP BY shipment_id
),
wh_iot AS (
    SELECT warehouse_key,
           SUM(temperature_breach_flag) AS storage_breaches,
           MAX(temperature_c)           AS max_storage_temp_c,
           MIN(temperature_c)           AS min_storage_temp_c
    FROM fact_iot_telemetry
    WHERE asset_type = 'WarehouseZone'
    GROUP BY warehouse_key
)
SELECT b.production_batch_id,
       COALESCE(mf.manufacturing_order_id, del.manufacturing_order_id, 'Unknown') AS manufacturing_order_id,
       m.medicine_id,
       COALESCE(m.generic_name, m.brand_name, m.medicine_id) AS medicine_name,
       COALESCE(m.therapeutic_class, 'Unknown') AS therapeutic_class,
       COALESCE(m.cold_chain_flag, 0) AS cold_chain_flag,
       COALESCE(p.plant_name, p.plant_id, 'Unknown') AS plant_name,
       COALESCE(del.shipment_id, 'Direct') AS shipment_id,
       COALESCE(c.carrier_name, 'Unknown') AS carrier_name,
       w.warehouse_id,
       w.warehouse_name,
       w.region,
       ROUND(COALESCE(mf.yield_pct, 100.0), 2) AS yield_pct,
       COALESCE(del.otif_flag, 1) AS otif_flag,
       COALESCE(si.transit_breaches, 0) AS transit_breaches,
       COALESCE(wi.storage_breaches, 0) AS storage_breaches,
       ROUND(GREATEST(COALESCE(si.max_transit_temp_c, -999), COALESCE(wi.max_storage_temp_c, -999)), 2) AS max_recorded_temp_c,
       ROUND(LEAST(COALESCE(si.min_transit_temp_c, 999), COALESCE(wi.min_storage_temp_c, 999)), 2) AS min_recorded_temp_c,
       COALESCE(inv.current_available_packs, 0) AS current_available_packs,
       ROUND(COALESCE(inv.current_available_packs, 0) * COALESCE(m.wholesale_price_usd, m.unit_manufacturing_cost_usd, 0), 2) AS at_risk_value_usd,
       CASE
           WHEN COALESCE(si.transit_breaches, 0) > 0 AND COALESCE(m.cold_chain_flag, 0) = 1 THEN 'Quarantine / Hold'
           WHEN COALESCE(si.transit_breaches, 0) > 0 OR COALESCE(wi.storage_breaches, 0) > 5 THEN 'Inspect Excursion'
           ELSE 'Cleared'
       END AS qa_disposition
FROM latest_inv inv
JOIN dim_production_batch b ON b.production_batch_key = inv.production_batch_key
JOIN dim_medicine m         ON m.medicine_key = inv.medicine_key
JOIN dim_warehouse w        ON w.warehouse_key = inv.warehouse_key
LEFT JOIN fact_manufacturing mf ON mf.production_batch_key = inv.production_batch_key
LEFT JOIN fact_manufacturer_delivery del ON del.production_batch_key = inv.production_batch_key AND del.warehouse_key = inv.warehouse_key
LEFT JOIN dim_plant p       ON p.plant_key = COALESCE(mf.plant_key, del.plant_key)
LEFT JOIN dim_carrier c     ON c.carrier_key = del.carrier_key
LEFT JOIN ship_iot si       ON si.shipment_id = del.shipment_id
LEFT JOIN wh_iot wi         ON wi.warehouse_key = inv.warehouse_key
QUALIFY row_number() OVER (
    PARTITION BY b.production_batch_id, w.warehouse_id, m.medicine_id
    ORDER BY COALESCE(si.transit_breaches, 0) DESC, del.actual_delivery_date_key DESC NULLS LAST
) = 1;