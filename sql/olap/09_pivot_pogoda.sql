-- Pytanie 5: Jak dzień tygodnia, sezon i pogoda wpływają na dzienny utarg lokali?
-- Operacja: Pivot przez FILTER.
-- Cel: średni dzienny utarg jednego lokalu w grupach temperatury i opadów, w kolumnach typy lokali.
WITH daily AS (
    SELECT f.date_key, l.store_type, f.location_key, w.temperature_group, w.temperature_sort, w.precipitation_group, w.precipitation_sort,
           sum(f.net_amount) AS revenue,
           sum(f.net_amount) FILTER (WHERE p.temperature = 'zimny') AS cold_revenue
    FROM dw.fact_sales f
    JOIN dw.dim_location l USING (location_key)
    JOIN dw.dim_weather w USING (weather_key)
    JOIN dw.dim_product p USING (product_key)
    GROUP BY 1, 2, 3, 4, 5, 6, 7
)
SELECT temperature_group, precipitation_group, count(*) AS store_days,
       round(avg(revenue) FILTER (WHERE store_type = 'centrum'), 0) AS centrum,
       round(avg(revenue) FILTER (WHERE store_type = 'kampus'), 0)  AS kampus,
       round(avg(revenue) FILTER (WHERE store_type = 'galeria'), 0) AS galeria,
       round(avg(revenue) FILTER (WHERE store_type = 'dworzec'), 0) AS dworzec,
       round(100 * sum(cold_revenue) / sum(revenue), 1) AS cold_drinks_pct
FROM daily
GROUP BY temperature_group, temperature_sort, precipitation_group, precipitation_sort
ORDER BY temperature_sort, precipitation_sort;
