-- Pytanie 3: Które produkty i lokale dają największy przychód i marżę?
-- Operacja: Roll-up z ROLLUP i GROUPING.
-- Cel: utarg i marża lokali z podsumowaniem miasta, województwa i całej sieci w jednym zapytaniu.
SELECT CASE WHEN GROUPING(l.region) = 1 THEN 'cała sieć' ELSE l.region END AS region,
       CASE WHEN GROUPING(l.city) = 1 THEN 'razem' ELSE l.city END AS city,
       CASE WHEN GROUPING(l.store_name) = 1 THEN 'razem' ELSE l.store_name END AS store_name,
       GROUPING(l.region, l.city, l.store_name) AS grouping_level,
       round(sum(f.net_amount), 0) AS revenue,
       round(sum(f.margin_amount), 0) AS margin,
       round(100 * sum(f.margin_amount) / sum(f.net_amount), 1) AS margin_pct,
       round(sum(f.net_amount) / count(DISTINCT f.receipt_id), 2) AS avg_receipt
FROM dw.fact_sales f
JOIN dw.dim_location l USING (location_key)
GROUP BY ROLLUP (l.region, l.city, l.store_name)
HAVING GROUPING(l.region, l.city, l.store_name) <> 1 -- w każdym województwie jest jedno miasto, dlatego suma miasta wystarczy raz
    OR (SELECT count(DISTINCT city) FROM dw.dim_location x WHERE x.region = l.region) > 1
ORDER BY GROUPING(l.region), l.region, GROUPING(l.city), l.city, GROUPING(l.store_name), l.store_name;
