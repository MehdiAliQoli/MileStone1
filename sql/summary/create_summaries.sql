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