-- Q7 (Phase 2): FEFO compliance score per warehouse and month
SELECT d.year_month,
       w.warehouse_id,
       w.warehouse_name,
       w.region,
       COUNT(*) AS total_snapshots,
       SUM(f.fefo_compliance_flag) AS compliant_snapshots,
       ROUND(100.0 * SUM(f.fefo_compliance_flag) / NULLIF(COUNT(*), 0), 2) AS fefo_compliance_pct
FROM fact_inventory_snapshot f
JOIN dim_snapshot_date d ON d.date_key = f.snapshot_date_key
JOIN dim_warehouse w     ON w.warehouse_key = f.warehouse_key
GROUP BY d.year_month, w.warehouse_id, w.warehouse_name, w.region
ORDER BY d.year_month, w.warehouse_id;
