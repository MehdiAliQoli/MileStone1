-- Q7 Optimized: reads pre-aggregated agg_inventory_daily_warehouse
SELECT year_month,
       warehouse_id,
       warehouse_name,
       region,
       SUM(snapshot_lots)       AS total_snapshots,
       SUM(fefo_compliant_lots) AS compliant_snapshots,
       ROUND(100.0 * SUM(fefo_compliant_lots) / NULLIF(SUM(snapshot_lots), 0), 2) AS fefo_compliance_pct
FROM agg_inventory_daily_warehouse
GROUP BY year_month, warehouse_id, warehouse_name, region
ORDER BY year_month, warehouse_id;
