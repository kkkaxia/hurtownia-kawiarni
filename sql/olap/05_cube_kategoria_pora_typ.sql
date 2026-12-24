-- Pytanie 3: Które produkty dają największy przychód i marżę w poszczególnych lokalach i porach dnia?
-- Operacja: CUBE (wszystkie kombinacje trzech wymiarów z sumami częściowymi).
-- Cel: utarg i marża kategorii według pory dnia i typu lokalu bez pisania ośmiu osobnych zapytań.
SELECT coalesce(p.category_name, 'razem') AS category_name,
       coalesce(t.part_of_day, 'cały dzień') AS part_of_day,
       coalesce(l.store_type, 'wszystkie typy') AS store_type,
       round(sum(f.net_amount), 0) AS revenue,
       round(sum(f.margin_amount), 0) AS margin,
       round(100 * sum(f.margin_amount) / sum(f.net_amount), 1) AS margin_pct
FROM dw.fact_sales f
JOIN dw.dim_product p USING (product_key)
JOIN dw.dim_time t USING (time_key)
JOIN dw.dim_location l USING (location_key)
GROUP BY CUBE (p.category_name, t.part_of_day, l.store_type)
ORDER BY GROUPING(p.category_name, t.part_of_day, l.store_type) DESC, revenue DESC;
