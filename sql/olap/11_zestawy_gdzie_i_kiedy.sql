-- Pytania 1 i 6: Gdzie i kiedy wprowadzić zestawy oraz czy wystarczy surowców?
-- Operacja: Drill-across (fact_sales, fact_stock_daily i tabele wyników dm_*).
-- Cel: dla każdej rekomendacji utarg typu lokalu w danej porze dnia oraz braki i straty surowców dodatku.
-- Każdy proces jest najpierw agregowany do typu lokalu, a dopiero potem łączony.
WITH sales AS (
    SELECT l.store_type, t.part_of_day, sum(f.net_amount) / 24 AS revenue_per_month
    FROM dw.fact_sales f JOIN dw.dim_location l USING (location_key) JOIN dw.dim_time t USING (time_key)
    GROUP BY 1, 2
),
stock AS (
    SELECT s.set_id, l.store_type, avg(f.stockout_flag) AS stockout_share, sum(f.waste_value) / nullif(sum(f.delivery_value), 0) AS waste_share
    FROM dw.dm_promo_sets s
    JOIN dw.dim_product p ON p.product_id = s.addon_product_id AND p.is_current
    JOIN dw.bridge_recipe b USING (product_key)
    JOIN dw.fact_stock_daily f USING (ingredient_key)
    JOIN dw.dim_location l USING (location_key)
    GROUP BY 1, 2
)
SELECT r.recommendation_id, s.set_name, s.price_set, r.store_type, r.part_of_day, r.best_hours, r.best_days,
       round(sa.revenue_per_month, 0) AS revenue_per_month, round(r.lift, 2) AS lift,
       round(100 * s.conversion_needed, 1) AS conversion_needed_pct,
       round(100 * st.stockout_share, 1) AS avg_stockout_pct, round(100 * r.stockout_share, 1) AS worst_stockout_pct, round(100 * st.waste_share, 1) AS waste_pct,
       r.scenario_margin_per_month, r.order_advice
FROM dw.dm_recommendations r
JOIN dw.dm_promo_sets s USING (set_id)
JOIN sales sa ON sa.store_type = r.store_type AND sa.part_of_day = r.part_of_day
JOIN stock st ON st.set_id = r.set_id AND st.store_type = r.store_type
ORDER BY r.recommendation_id;
