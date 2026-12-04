-- Q5 Optimized: uses pre-aggregated agg_inventory_daily_warehouse summary table
SELECT year_month,
       warehouse_id,
       warehouse_name,
       region,
       SUM(snapshot_lots)            AS total_lot_snapshots,
       SUM(stockout_lots)            AS stockout_lots,
       SUM(stockout_risk_lots)       AS stockout_risk_lots,
       SUM(overstock_lots)           AS overstock_lots,
       SUM(total_closing_packs)      AS closing_packs,
       SUM(total_bin_capacity_packs) AS allocated_capacity_packs,
       ROUND(100.0 * SUM(stockout_lots) / NULLIF(SUM(snapshot_lots), 0), 2)  AS stockout_rate_pct,
       ROUND(100.0 * SUM(overstock_lots) / NULLIF(SUM(snapshot_lots), 0), 2) AS overstock_rate_pct
FROM agg_inventory_daily_warehouse
GROUP BY year_month, warehouse_id, warehouse_name, region
ORDER BY year_month, warehouse_id;
