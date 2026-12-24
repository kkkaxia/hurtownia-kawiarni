-- Kontrole spójności hurtowni. Każdy wiersz wyniku to jedna kontrola, a violations musi być równe 0.
SELECT 'liczba pozycji sprzedaży zgodna ze staging' AS check_name,
       abs((SELECT count(*) FROM staging.stg_receipt_lines) - (SELECT count(*) FROM dw.fact_sales)) AS violations
UNION ALL
SELECT 'liczba wierszy magazynu zgodna ze staging',
       abs((SELECT count(*) FROM staging.stg_stock_daily) - (SELECT count(*) FROM dw.fact_stock_daily))
UNION ALL
SELECT 'magazyn kompletny: dni razy lokale razy surowce',
       abs((SELECT count(*) FROM dw.dim_date WHERE date_key > 0) * (SELECT count(*) FROM dw.dim_location WHERE location_key > 0)
           * (SELECT count(*) FROM dw.dim_ingredient WHERE ingredient_key > 0) - (SELECT count(*) FROM dw.fact_stock_daily))
UNION ALL
SELECT 'utarg w groszach zgodny ze staging',
       abs((SELECT sum(quantity * unit_price - discount_amount) FROM staging.stg_receipt_lines) - (SELECT sum(net_amount) FROM dw.fact_sales)) * 100
UNION ALL
SELECT 'zużycie surowców zgodne ze staging',
       abs((SELECT sum(usage_qty) FROM staging.stg_stock_daily) - (SELECT sum(usage_qty) FROM dw.fact_stock_daily))
UNION ALL
SELECT 'fakty bez wymiaru: data, godzina, produkt, lokal, pogoda lub kanał',
       (SELECT count(*) FROM dw.fact_sales WHERE 0 IN (date_key, time_key, product_key, location_key, weather_key, channel_key))
UNION ALL
SELECT 'klient ze staging bez wersji w wymiarze',
       (SELECT count(*) FROM staging.stg_receipts r JOIN dw.fact_sales f ON f.receipt_id = r.receipt_id AND f.line_no = 1
        WHERE r.customer_id IS NOT NULL AND f.customer_key = 0)
UNION ALL
SELECT 'dziury lub nakładanie się wersji produktu',
       (SELECT count(*) FROM (SELECT valid_from, lag(valid_to) OVER (PARTITION BY product_id ORDER BY valid_from) AS previous_to
                              FROM dw.dim_product) v WHERE previous_to IS NOT NULL AND valid_from <> previous_to + 1)
UNION ALL
SELECT 'dziury lub nakładanie się wersji klienta',
       (SELECT count(*) FROM (SELECT valid_from, lag(valid_to) OVER (PARTITION BY customer_id ORDER BY valid_from) AS previous_to
                              FROM dw.dim_customer) v WHERE previous_to IS NOT NULL AND valid_from <> previous_to + 1)
UNION ALL
SELECT 'produkt bez dokładnie jednej bieżącej wersji',
       (SELECT count(*) FROM (SELECT product_id FROM dw.dim_product GROUP BY product_id HAVING count(*) FILTER (WHERE is_current) <> 1) x)
UNION ALL
SELECT 'klient bez dokładnie jednej bieżącej wersji',
       (SELECT count(*) FROM (SELECT customer_id FROM dw.dim_customer GROUP BY customer_id HAVING count(*) FILTER (WHERE is_current) <> 1) x)
UNION ALL
SELECT 'cena w fakcie różna od ceny wersji produktu',
       (SELECT count(*) FROM dw.fact_sales f JOIN dw.dim_product p USING (product_key) WHERE f.unit_price <> p.unit_price)
UNION ALL
SELECT 'bilans magazynu niezgodny',
       (SELECT count(*) FROM dw.fact_stock_daily WHERE closing_qty <> opening_qty + delivery_qty - usage_qty - waste_qty)
UNION ALL
SELECT 'stan początkowy różny od wczorajszego końcowego',
       (SELECT count(*) FROM (SELECT opening_qty, lag(closing_qty) OVER (PARTITION BY location_key, ingredient_key ORDER BY date_key) AS previous_closing
                              FROM dw.fact_stock_daily) m WHERE opening_qty <> previous_closing)
UNION ALL
SELECT 'zużycie różne od sprzedaży razy receptura',
       (SELECT count(*) FROM (
            SELECT date_key, location_key, ingredient_key, sum(f.quantity * b.quantity) AS expected
            FROM dw.fact_sales f JOIN dw.bridge_recipe b USING (product_key) GROUP BY 1, 2, 3) s
        FULL JOIN dw.fact_stock_daily m USING (date_key, location_key, ingredient_key)
        WHERE coalesce(s.expected, 0) <> coalesce(m.usage_qty, 0))
UNION ALL
SELECT 'paragon z więcej niż jedną datą, lokalem lub klientem',
       (SELECT count(*) FROM (SELECT receipt_id FROM dw.fact_sales GROUP BY receipt_id
                              HAVING count(DISTINCT (date_key, time_key, location_key, customer_key)) > 1) x);
