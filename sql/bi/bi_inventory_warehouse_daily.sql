SELECT snapshot_date,
       year_month,
       warehouse_id,
       COALESCE(warehouse_name, warehouse_id, 'Unknown') AS warehouse_name,
       COALESCE(region, 'Unknown') AS region,
       COALESCE(therapeutic_class, 'Unknown') AS therapeutic_class,
       SUM(snapshot_lots)            AS snapshot_lots,
       SUM(total_closing_packs)      AS total_closing_packs,
       SUM(total_available_packs)    AS total_available_packs,
       SUM(total_bin_capacity_packs) AS total_bin_capacity_packs,
       SUM(stockout_lots)            AS stockout_lots,
       SUM(stockout_risk_lots)       AS stockout_risk_lots,
       SUM(overstock_lots)           AS overstock_lots,
       SUM(near_expiry_lots)         AS near_expiry_lots,
       ROUND(SUM(at_risk_value_usd), 2) AS at_risk_value_usd,
       SUM(fefo_compliant_lots)      AS fefo_compliant_lots
FROM agg_inventory_daily_warehouse
GROUP BY snapshot_date, year_month, warehouse_id, warehouse_name, region, therapeutic_class
ORDER BY snapshot_date, warehouse_id, therapeutic_class;
