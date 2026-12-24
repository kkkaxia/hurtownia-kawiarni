-- Pytanie 7: Czy prognoza utargu pozwala lepiej planować dostawy i ograniczać straty surowców?
-- Operacja: Drill-across (fact_stock_daily i dm_order_simulation) z ROLLUP po grupach surowców.
-- Cel: straty i braki przy obecnym sposobie zamawiania i przy zamówieniu według prognozy, okres 1.10-31.12.2025.
WITH simulated AS (
    SELECT i.ingredient_group, m.policy, sum(m.delivery_value) AS delivery_value, sum(m.waste_value) AS waste_value,
           sum(m.shortage_value) AS shortage_value, avg(m.stockout_flag) AS stockout_share
    FROM dw.dm_order_simulation m JOIN dw.dim_ingredient i USING (ingredient_key)
    GROUP BY ROLLUP (m.policy, i.ingredient_group) HAVING GROUPING(m.policy) = 0
),
recorded AS (
    SELECT i.ingredient_group, sum(f.waste_value) AS waste_value
    FROM dw.fact_stock_daily f JOIN dw.dim_ingredient i USING (ingredient_key) JOIN dw.dim_date d USING (date_key)
    WHERE i.is_perishable AND d.full_date >= DATE '2025-10-01'
    GROUP BY ROLLUP (i.ingredient_group)
)
SELECT coalesce(a.ingredient_group, 'razem') AS ingredient_group,
       round(r.waste_value, 0) AS recorded_waste,
       round(a.waste_value, 0) AS waste_current, round(b.waste_value, 0) AS waste_forecast,
       round(100 * (b.waste_value / nullif(a.waste_value, 0) - 1), 1) AS waste_change_pct,
       round(a.shortage_value, 0) AS shortage_current, round(b.shortage_value, 0) AS shortage_forecast,
       round(100 * (b.shortage_value / nullif(a.shortage_value, 0) - 1), 1) AS shortage_change_pct,
       round(100 * a.stockout_share, 1) AS stockout_pct_current, round(100 * b.stockout_share, 1) AS stockout_pct_forecast
FROM simulated a
JOIN simulated b ON b.ingredient_group IS NOT DISTINCT FROM a.ingredient_group AND b.policy = 'według prognozy'
JOIN recorded r ON r.ingredient_group IS NOT DISTINCT FROM a.ingredient_group
WHERE a.policy = 'obecny sposób'
ORDER BY a.ingredient_group IS NULL, a.waste_value DESC;
