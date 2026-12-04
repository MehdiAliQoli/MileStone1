WITH latest_dt AS (
    SELECT max(snapshot_date_key) AS max_date_key FROM fact_inventory_snapshot
)
SELECT d.full_date AS snapshot_date,
       w.warehouse_id,
       COALESCE(w.warehouse_name, w.warehouse_id, 'Unknown') AS warehouse_name,
       COALESCE(w.region, 'Unknown') AS region,
       m.medicine_id,
       COALESCE(m.generic_name, m.brand_name, m.medicine_id) AS medicine_name,
       COALESCE(m.therapeutic_class, 'Unknown') AS therapeutic_class,
       COALESCE(m.cold_chain_flag, 0) AS cold_chain_flag,
       COALESCE(j.storage_condition, 'Unknown') AS storage_condition,
       CASE
           WHEN f.days_to_expiry <= 30 THEN '0-30 Days'
           WHEN f.days_to_expiry <= 60 THEN '31-60 Days'
           ELSE '61-90 Days'
       END AS expiry_bucket,
       COUNT(*)                        AS lot_count,
       SUM(f.available_quantity_packs) AS available_packs,
       SUM(f.closing_quantity_packs)   AS closing_packs,
       ROUND(SUM(f.at_risk_value_usd), 2) AS at_risk_value_usd,
       MIN(f.days_to_expiry)           AS min_days_to_expiry
FROM fact_inventory_snapshot f
CROSS JOIN latest_dt l
JOIN dim_snapshot_date d  ON d.date_key = f.snapshot_date_key
JOIN dim_warehouse w      ON w.warehouse_key = f.warehouse_key
JOIN dim_medicine m       ON m.medicine_key = f.medicine_key
JOIN dim_inventory_junk j ON j.inventory_junk_key = f.inventory_junk_key
WHERE f.snapshot_date_key = l.max_date_key
  AND f.days_to_expiry <= 90
GROUP BY d.full_date, w.warehouse_id, warehouse_name, region,
         m.medicine_id, medicine_name, therapeutic_class,
         m.cold_chain_flag, storage_condition, expiry_bucket
ORDER BY at_risk_value_usd DESC, min_days_to_expiry ASC;
