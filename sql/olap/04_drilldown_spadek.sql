-- Pytanie 5: Jak dzień tygodnia, sezon i pogoda wpływają na dzienny utarg lokali?
-- Operacja: Drill-down (rok, kwartał, miesiąc, dzień) z GROUPING SETS.
-- Cel: znaleźć lokal i miesiąc z największym spadkiem rok do roku i zejść do dni, żeby poznać przyczynę.
WITH monthly AS (
    SELECT f.location_key, d.year, d.month, sum(f.net_amount) AS revenue
    FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key)
    GROUP BY 1, 2, 3
),
worst AS (
    SELECT b.location_key, b.month
    FROM monthly a JOIN monthly b ON b.location_key = a.location_key AND b.month = a.month AND a.year = 2024 AND b.year = 2025
    ORDER BY b.revenue / a.revenue LIMIT 1
),
days AS (
    SELECT l.store_name, d.year, d.quarter, d.month, d.full_date, coalesce(s.revenue, 0) AS revenue,
           (d.month = w.month) AS in_worst_month, (d.quarter = (w.month + 2) / 3) AS in_worst_quarter
    FROM worst w
    JOIN dw.dim_location l USING (location_key)
    JOIN dw.dim_date d ON d.date_key > 0
    LEFT JOIN (SELECT date_key, location_key, sum(net_amount) AS revenue FROM dw.fact_sales GROUP BY 1, 2) s
           ON s.date_key = d.date_key AND s.location_key = w.location_key
)
SELECT store_name,
       CASE GROUPING(year, quarter, month, full_date) WHEN 7 THEN '1 rok' WHEN 3 THEN '2 kwartał' WHEN 1 THEN '3 miesiąc' ELSE '4 dzień' END AS drill_level,
       year, quarter, month, full_date,
       round(sum(revenue), 0) AS revenue,
       count(*) FILTER (WHERE revenue = 0) AS days_without_sales
FROM days
GROUP BY GROUPING SETS ((store_name, year), (store_name, year, quarter), (store_name, year, quarter, month), (store_name, year, quarter, month, full_date))
HAVING GROUPING(quarter) = 1
    OR (GROUPING(month) = 1 AND bool_and(in_worst_quarter))
    OR (GROUPING(full_date) = 1 AND GROUPING(month) = 0 AND bool_and(in_worst_quarter))
    OR (GROUPING(full_date) = 0 AND year = 2025 AND bool_and(in_worst_month))
ORDER BY drill_level, year, quarter, month, full_date;
