-- Pytanie 6: Czy promocje zwiększają zużycie, straty lub braki surowców w lokalach?
-- Operacja: Drill-across (fact_sales i fact_stock_daily).
-- Cel: porównanie surowców objętych promocją i pozostałych: w czasie promocji i 7 dni po niej.
-- Dwóch tabel faktów nie łączy się bezpośrednio, bo mają różne ziarno i wiersze by się powieliły.
-- Sprzedaż najpierw wskazuje surowce objęte promocją, a magazyn jest agregowany osobno do tych samych wymiarów.
-- Punkt odniesienia: takie same dni tygodnia z 28 dni przed promocją, w tym samym lokalu.
WITH promo_ingredients AS (
    -- Udział produktów z promocji w zużyciu surowca, liczony w lokalach i dniach promocji.
    SELECT pr.promotion_key, f.location_key, b.ingredient_key
    FROM dw.dim_promotion pr
    JOIN dw.dim_date d ON d.full_date BETWEEN pr.valid_from AND pr.valid_to
    JOIN dw.fact_sales f ON f.date_key = d.date_key
    JOIN dw.bridge_recipe b USING (product_key)
    WHERE pr.promotion_type = 'rabat na kategorię'
      AND EXISTS (SELECT 1 FROM dw.fact_sales x WHERE x.promotion_key = pr.promotion_key AND x.location_key = f.location_key)
    GROUP BY 1, 2, 3
    HAVING sum(f.quantity * b.quantity) FILTER (WHERE f.promotion_key = pr.promotion_key) >= 0.25 * sum(f.quantity * b.quantity)
),
periods AS (
    SELECT DISTINCT pr.promotion_key, pr.valid_from, pr.valid_to, f.location_key
    FROM dw.dim_promotion pr JOIN dw.fact_sales f USING (promotion_key)
    WHERE pr.promotion_type = 'rabat na kategorię'
),
open_days AS (
    SELECT date_key, location_key FROM dw.fact_sales GROUP BY 1, 2
),
stock AS (
    SELECT s.*, d.full_date, d.day_of_week, i.is_perishable
    FROM dw.fact_stock_daily s JOIN open_days USING (date_key, location_key)
    JOIN dw.dim_date d USING (date_key) JOIN dw.dim_ingredient i USING (ingredient_key)
),
phases AS (
    SELECT p.promotion_key, p.location_key, s.ingredient_key, s.day_of_week, s.is_perishable,
           CASE WHEN s.full_date < p.valid_from THEN 'przed' WHEN s.full_date <= p.valid_to THEN 'promocja' ELSE '7 dni po' END AS phase,
           s.usage_value, s.delivery_value, s.waste_value, s.stockout_flag
    FROM periods p JOIN stock s ON s.location_key = p.location_key
     AND s.full_date BETWEEN p.valid_from - 28 AND p.valid_to + 7
),
baseline AS (
    SELECT promotion_key, location_key, ingredient_key, day_of_week,
           avg(usage_value) AS usage_value, avg(delivery_value) AS delivery_value,
           avg(waste_value) AS waste_value, avg(stockout_flag) AS stockout_share
    FROM phases WHERE phase = 'przed' GROUP BY 1, 2, 3, 4
)
SELECT CASE WHEN (ph.promotion_key, ph.location_key, ph.ingredient_key) IN (SELECT promotion_key, location_key, ingredient_key FROM promo_ingredients)
            THEN 'objęte promocją' ELSE 'pozostałe' END AS ingredient_scope,
       ph.phase,
       round(100 * (sum(ph.usage_value) / nullif(sum(b.usage_value), 0) - 1), 1) AS usage_change_pct,
       round(100 * sum(b.waste_value) FILTER (WHERE ph.is_perishable) / nullif(sum(b.delivery_value) FILTER (WHERE ph.is_perishable), 0), 1) AS waste_pct_before,
       round(100 * sum(ph.waste_value) FILTER (WHERE ph.is_perishable) / nullif(sum(ph.delivery_value) FILTER (WHERE ph.is_perishable), 0), 1) AS waste_pct,
       round(100 * avg(b.stockout_share), 1) AS stockout_pct_before,
       round(100 * avg(ph.stockout_flag), 1) AS stockout_pct
FROM phases ph
JOIN baseline b USING (promotion_key, location_key, ingredient_key, day_of_week)
WHERE ph.phase <> 'przed'
GROUP BY 1, 2
ORDER BY 1, 2 DESC;
