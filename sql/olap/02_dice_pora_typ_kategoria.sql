-- Pytania 1 i 2: Gdzie i kiedy wprowadzić zestawy oraz co klienci dokupują do kawy rano, a co po południu?
-- Operacja: Dice (po dwie lub trzy wartości w trzech wymiarach: pora dnia, typ lokalu, kategoria).
-- Cel: jaka część paragonów z kawą zawiera słodkie pieczywo, śniadanie albo ciasto na kampusie i na dworcu.
WITH coffee AS (
    SELECT DISTINCT f.receipt_id, t.part_of_day, t.part_of_day_sort, l.store_type
    FROM dw.fact_sales f
    JOIN dw.dim_product p USING (product_key)
    JOIN dw.dim_time t USING (time_key)
    JOIN dw.dim_location l USING (location_key)
    WHERE p.category_name = 'Kawa' AND t.part_of_day IN ('rano', 'popołudnie') AND l.store_type IN ('kampus', 'dworzec')
),
addons AS (
    SELECT DISTINCT f.receipt_id, p.category_name
    FROM dw.fact_sales f JOIN dw.dim_product p USING (product_key)
    WHERE p.category_name IN ('Pieczywo słodkie', 'Śniadania', 'Ciasta i desery')
)
SELECT c.store_type, c.part_of_day, a.category_name,
       count(*) AS receipts_with_addon,
       max(n.coffee_receipts) AS coffee_receipts,
       round(100.0 * count(*) / max(n.coffee_receipts), 1) AS addon_share_pct
FROM coffee c
JOIN addons a USING (receipt_id)
JOIN (SELECT store_type, part_of_day, count(*) AS coffee_receipts FROM coffee GROUP BY 1, 2) n USING (store_type, part_of_day)
GROUP BY c.store_type, c.part_of_day, c.part_of_day_sort, a.category_name
ORDER BY c.store_type, c.part_of_day_sort, addon_share_pct DESC;
