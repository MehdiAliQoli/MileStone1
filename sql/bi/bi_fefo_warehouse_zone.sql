SELECT d.year_month,
       CAST(strptime(d.year_month || '-01', '%Y-%m-%d') AS DATE) AS snapshot_month,
       w.warehouse_id,
       COALESCE(w.warehouse_name, w.warehouse_id, 'Unknown') AS warehouse_name,
       COALESCE(w.region, 'Unknown') AS region,
       COALESCE(j.storage_zone_id, 'Unknown') AS storage_zone_id,
       COALESCE(j.storage_condition, 'Unknown') AS storage_condition,
       COUNT(*) AS total_snapshots,
       SUM(f.fefo_compliance_flag) AS fefo_compliant_lots,
       SUM(CASE WHEN f.fefo_compliance_flag = 0 THEN 1 ELSE 0 END) AS fefo_non_compliant_lots,
       SUM(f.expired_quantity_packs) AS expired_packs,
       SUM(f.damaged_quantity_packs) AS damaged_packs,
       ROUND(AVG(f.dock_to_stock_hours), 2) AS avg_dock_to_stock_hours,
       ROUND(AVG(f.order_picking_accuracy_pct), 2) AS avg_picking_accuracy_pct
FROM fact_inventory_snapshot f
JOIN dim_snapshot_date d  ON d.date_key = f.snapshot_date_key
JOIN dim_warehouse w      ON w.warehouse_key = f.warehouse_key
JOIN dim_inventory_junk j ON j.inventory_junk_key = f.inventory_junk_key
GROUP BY d.year_month, snapshot_month, w.warehouse_id, warehouse_name,
         region, storage_zone_id, storage_condition
ORDER BY d.year_month, w.warehouse_id, storage_zone_id;
