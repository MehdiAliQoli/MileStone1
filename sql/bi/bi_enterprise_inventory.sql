-- One row per calendar month and durable medicine ID across all SCD versions.
-- Aggregate each fact before joining so a lot, transaction or reading cannot fan out.
WITH sales AS (
    SELECT date_trunc('month', d.full_date)::DATE AS month, m.medicine_id,
           sum(f.quantity_sold_packs)::BIGINT AS sold_packs
    FROM fact_pharmacy_sales f
    JOIN dim_date d ON d.date_key = f.sales_date_key
    JOIN dim_medicine m USING (medicine_key)
    WHERE d.full_date IS NOT NULL AND f.medicine_key <> -1
    GROUP BY 1, 2
), demand AS (
    SELECT date_trunc('month', d.full_date)::DATE AS month, m.medicine_id,
           sum(f.requested_quantity_packs)::BIGINT AS requested_packs,
           sum(f.unfulfilled_demand_packs)::BIGINT AS unfulfilled_packs
    FROM fact_hospital_demand f
    JOIN dim_date d ON d.date_key = f.demand_month_key
    JOIN dim_medicine m USING (medicine_key)
    WHERE d.full_date IS NOT NULL AND f.medicine_key <> -1
    GROUP BY 1, 2
), production AS (
    SELECT date_trunc('month', d.full_date)::DATE AS month, m.medicine_id,
           sum(f.released_quantity_packs)::BIGINT AS released_packs
    FROM fact_manufacturing f
    JOIN dim_date d ON d.date_key = f.release_date_key
    JOIN dim_medicine m USING (medicine_key)
    WHERE d.full_date IS NOT NULL AND f.medicine_key <> -1
    GROUP BY 1, 2
), inbound AS (
    SELECT date_trunc('month', d.full_date)::DATE AS month, m.medicine_id,
           sum(f.received_quantity_packs)::BIGINT AS inbound_packs
    FROM fact_manufacturer_delivery f
    JOIN dim_date d ON d.date_key = f.actual_delivery_date_key
    JOIN dim_medicine m USING (medicine_key)
    WHERE d.full_date IS NOT NULL AND f.medicine_key <> -1
    GROUP BY 1, 2
), latest_lots AS (
    SELECT date_trunc('month', d.full_date)::DATE AS month, m.medicine_id,
           f.available_quantity_packs, f.days_to_expiry,
           f.stockout_flag, f.stockout_risk_flag, f.overstock_flag, f.at_risk_value_usd
    FROM fact_inventory_snapshot f
    JOIN dim_date d ON d.date_key = f.snapshot_date_key
    JOIN dim_medicine m USING (medicine_key)
    WHERE d.full_date IS NOT NULL AND f.medicine_key <> -1 AND f.warehouse_lot_key <> -1
    QUALIFY row_number() OVER (
        PARTITION BY date_trunc('month', d.full_date), m.medicine_id,
                     f.warehouse_key, f.warehouse_lot_key
        ORDER BY f.snapshot_date_key DESC, f.src_row_id DESC, f.inventory_snapshot_id DESC
    ) = 1
), stock AS (
    SELECT month, medicine_id, sum(available_quantity_packs)::BIGINT AS available_packs,
           count(*) FILTER (WHERE stockout_flag = 1 OR stockout_risk_flag = 1) AS stockout_risk_lots,
           count(*) FILTER (WHERE overstock_flag = 1) AS overstock_lots,
           coalesce(sum(available_quantity_packs) FILTER (WHERE days_to_expiry BETWEEN 0 AND 30), 0)::BIGINT
               AS near_expiry_packs,
           coalesce(sum(at_risk_value_usd) FILTER (WHERE days_to_expiry BETWEEN 0 AND 30), 0)
               AS near_expiry_value_usd
    FROM latest_lots
    GROUP BY 1, 2
), shipment_medicine AS (
    SELECT f.shipment_id, min(m.medicine_id) AS medicine_id
    FROM fact_manufacturer_delivery f
    JOIN dim_medicine m USING (medicine_key)
    GROUP BY f.shipment_id
    HAVING count(DISTINCT m.medicine_id) = 1 AND min(f.medicine_key) <> -1
), cold_chain AS (
    SELECT date_trunc('month', d.full_date)::DATE AS month, s.medicine_id,
           count(*) AS tracked_readings,
           count(*) FILTER (WHERE f.threshold_breach_flag = 1 OR f.temperature_breach_flag = 1
                                  OR f.humidity_breach_flag = 1) AS breach_readings
    FROM fact_iot_telemetry f
    JOIN shipment_medicine s USING (shipment_id)
    JOIN dim_date d ON d.date_key = f.event_date_key
    WHERE d.full_date IS NOT NULL
    GROUP BY 1, 2
), keys AS (
    SELECT month, medicine_id FROM sales
    UNION SELECT month, medicine_id FROM demand
    UNION SELECT month, medicine_id FROM production
    UNION SELECT month, medicine_id FROM inbound
    UNION SELECT month, medicine_id FROM stock
    UNION SELECT month, medicine_id FROM cold_chain
)
SELECT k.month, k.medicine_id, coalesce(m.generic_name, k.medicine_id) AS medicine_name,
       coalesce(p.released_packs, 0) AS released_packs,
       coalesce(i.inbound_packs, 0) AS inbound_packs,
       coalesce(s.sold_packs, 0) AS sold_packs,
       coalesce(d.requested_packs, 0) AS requested_packs,
       coalesce(d.unfulfilled_packs, 0) AS unfulfilled_packs,
       t.available_packs, t.stockout_risk_lots, t.overstock_lots,
       t.near_expiry_packs, t.near_expiry_value_usd,
       coalesce(c.tracked_readings, 0) AS tracked_readings,
       coalesce(c.breach_readings, 0) AS breach_readings,
       coalesce(nullif(m.therapeutic_class, ''), 'Unclassified') AS therapeutic_class,
       CASE m.cold_chain_flag
           WHEN 1 THEN 'Cold chain'
           WHEN 0 THEN 'Ambient'
           ELSE 'Unknown'
       END AS storage_requirement
FROM keys k
LEFT JOIN production p USING (month, medicine_id)
LEFT JOIN inbound i USING (month, medicine_id)
LEFT JOIN sales s USING (month, medicine_id)
LEFT JOIN demand d USING (month, medicine_id)
LEFT JOIN stock t USING (month, medicine_id)
LEFT JOIN cold_chain c USING (month, medicine_id)
LEFT JOIN dim_medicine m ON m.medicine_id = k.medicine_id AND m.is_current;
