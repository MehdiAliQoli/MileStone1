SELECT
    d.year_month,
    CAST(strptime(d.year_month || '-01', '%Y-%m-%d') AS DATE) AS demand_month,
    h.hospital_id,
    COALESCE(h.hospital_name, h.hospital_id, 'Unknown') AS hospital_name,
    m.medicine_id,
    COALESCE(m.generic_name, m.brand_name, m.medicine_id) AS medicine_name,
    COALESCE(m.therapeutic_class, 'Unknown') AS therapeutic_class,
    SUM(f.forecast_demand_packs) AS forecast_packs,
    SUM(f.requested_quantity_packs) AS requested_packs,
    SUM(f.received_quantity_packs) AS received_packs,
    SUM(f.unfulfilled_demand_packs) AS unfulfilled_packs
FROM fact_hospital_demand f
JOIN dim_demand_month d ON d.date_key = f.demand_month_key
JOIN dim_hospital h ON h.hospital_key = f.hospital_key
JOIN dim_medicine m ON m.medicine_key = f.medicine_key
GROUP BY
    d.year_month,
    demand_month,
    h.hospital_id,
    hospital_name,
    m.medicine_id,
    medicine_name,
    therapeutic_class
ORDER BY d.year_month, therapeutic_class, hospital_name, medicine_name;
