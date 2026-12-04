-- Q5 (Phase 2): Regional warehouse stockout vs. overstock monitoring
SELECT d.year_month,
       w.warehouse_id,
       w.warehouse_name,
       w.region,
       COUNT(*)                              AS total_lot_snapshots,
       SUM(f.stockout_flag)                  AS stockout_lots,
       SUM(f.stockout_risk_flag)             AS stockout_risk_lots,
       SUM(f.overstock_flag)                 AS overstock_lots,
       SUM(f.closing_quantity_packs)         AS closing_packs,
       SUM(f.allocated_bin_capacity_packs)   AS allocated_capacity_packs,
       ROUND(100.0 * SUM(f.stockout_flag) / NULLIF(COUNT(*), 0), 2)  AS stockout_rate_pct,
       ROUND(100.0 * SUM(f.overstock_flag) / NULLIF(COUNT(*), 0), 2) AS overstock_rate_pct
FROM fact_inventory_snapshot f
JOIN dim_snapshot_date d ON d.date_key = f.snapshot_date_key
JOIN dim_warehouse w     ON w.warehouse_key = f.warehouse_key
GROUP BY d.year_month, w.warehouse_id, w.warehouse_name, w.region
ORDER BY d.year_month, w.warehouse_id;
