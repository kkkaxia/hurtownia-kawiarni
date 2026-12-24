-- Pytanie 1: W jakich godzinach i lokalizacjach opłaca się wprowadzić zestawy promocyjne?
-- Operacja: Slice (jeden wymiar ustalony: rok 2025).
-- Cel: utarg i liczba paragonów według godziny i typu lokalu, żeby znaleźć godziny o dużym i małym ruchu.
SELECT l.store_type, t.hour_label,
       count(DISTINCT f.receipt_id) AS receipts,
       round(sum(f.net_amount), 0) AS revenue,
       round(100 * sum(f.net_amount) / sum(sum(f.net_amount)) OVER (PARTITION BY l.store_type), 1) AS share_pct,
       round(sum(f.net_amount) / count(DISTINCT f.receipt_id), 2) AS avg_receipt
FROM dw.fact_sales f
JOIN dw.dim_date d USING (date_key)
JOIN dw.dim_time t USING (time_key)
JOIN dw.dim_location l USING (location_key)
WHERE d.year = 2025
GROUP BY l.store_type, t.hour, t.hour_label
ORDER BY l.store_type, t.hour;
