-- Q6 (Phase 2): Near-expiry risk matrix (30/60/90 days) on latest snapshot date
WITH latest_dt AS (
    SELECT max(snapshot_date_key) AS max_date_key FROM fact_inventory_snapshot
)
SELECT w.region,
       w.warehouse_name,
       m.therapeutic_class,
       CASE
           WHEN f.days_to_expiry <= 30 THEN '0-30 Days'
           WHEN f.days_to_expiry <= 60 THEN '31-60 Days'
           ELSE '61-90 Days'
       END AS expiry_bucket,
       COUNT(*)                        AS lot_count,
       SUM(f.available_quantity_packs) AS available_packs,
       ROUND(SUM(f.at_risk_value_usd), 2) AS at_risk_value_usd
FROM fact_inventory_snapshot f
CROSS JOIN latest_dt l
JOIN dim_warehouse w ON w.warehouse_key = f.warehouse_key
JOIN dim_medicine m  ON m.medicine_key = f.medicine_key
WHERE f.snapshot_date_key = l.max_date_key
  AND f.days_to_expiry <= 90
GROUP BY w.region, w.warehouse_name, m.therapeutic_class, expiry_bucket
ORDER BY at_risk_value_usd DESC;
