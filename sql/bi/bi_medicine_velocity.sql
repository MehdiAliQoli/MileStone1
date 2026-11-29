WITH monthly_sales AS (
    SELECT
        d.year_month,
        CAST(strptime(d.year_month || '-01', '%Y-%m-%d') AS DATE) AS sales_month,
        m.medicine_id,
        COALESCE(m.generic_name, m.brand_name, m.medicine_id) AS medicine_name,
        COALESCE(m.therapeutic_class, 'Unknown') AS therapeutic_class,
        SUM(f.quantity_sold_packs) AS units_sold
    FROM fact_pharmacy_sales f
    JOIN dim_sales_date d ON d.date_key = f.sales_date_key
    JOIN dim_medicine m ON m.medicine_key = f.medicine_key
    GROUP BY d.year_month, sales_month, m.medicine_id, medicine_name, therapeutic_class
),
latest_month AS (
    SELECT max(sales_month) AS month_end FROM monthly_sales
),
recent_sales AS (
    SELECT
        s.medicine_id,
        s.medicine_name,
        s.therapeutic_class,
        SUM(s.units_sold) AS units_sold_3m,
        SUM(s.units_sold) / 3.0 AS avg_monthly_packs,
        CAST(date_trunc('month', l.month_end - INTERVAL 2 MONTH) AS DATE) AS window_start,
        l.month_end AS window_end
    FROM monthly_sales s
    CROSS JOIN latest_month l
    WHERE s.sales_month BETWEEN
        CAST(date_trunc('month', l.month_end - INTERVAL 2 MONTH) AS DATE)
        AND l.month_end
    GROUP BY s.medicine_id, s.medicine_name, s.therapeutic_class, window_start, window_end
),
scored AS (
    SELECT
        *,
        median(avg_monthly_packs) OVER () AS median_monthly_packs
    FROM recent_sales
)
SELECT
    medicine_id,
    medicine_name,
    therapeutic_class,
    window_start,
    window_end,
    units_sold_3m,
    avg_monthly_packs,
    CASE
        WHEN avg_monthly_packs >= median_monthly_packs THEN 'Fast'
        ELSE 'Slow'
    END AS mover_category
FROM scored
ORDER BY avg_monthly_packs DESC, medicine_name;
