-- Pytanie 4: Czy członkowie programu lojalnościowego kupują częściej i za więcej niż klienci anonimowi?
-- Operacja: agregacja warunkowa FILTER i COUNT(DISTINCT).
-- Cel: paragony na aktywny miesiąc i średni paragon. Klient spoza programu jest rozpoznawany po pseudonimie karty.
-- Pułapka SCD2: klient ma kilka wersji, więc liczy się customer_id, a nie customer_key.
-- Liczba osób i wizyt dotyczy płatności kartą lub telefonem, inaczej porównanie częstości byłoby nierówne. Średni paragon obejmuje wszystkie płatności.
WITH receipts AS (
    SELECT f.receipt_id, d.year_month, c.customer_type,
           CASE WHEN f.customer_key > 0 THEN c.customer_id ELSE f.card_token END AS person_id,
           f.customer_key, f.card_token IS NOT NULL AS paid_by_card, sum(f.net_amount) AS net_amount, max(f.quantity) AS max_quantity
    FROM dw.fact_sales f
    JOIN dw.dim_customer c USING (customer_key)
    JOIN dw.dim_date d USING (date_key)
    GROUP BY 1, 2, 3, 4, 5, 6
),
person_month AS (
    SELECT customer_type, person_id, year_month, count(*) AS visits
    FROM receipts WHERE paid_by_card AND max_quantity < 30 GROUP BY 1, 2, 3
)
SELECT r.customer_type,
       count(*) AS receipts,
       count(DISTINCT r.person_id) FILTER (WHERE r.paid_by_card) AS people_by_id,
       CASE WHEN r.customer_type = 'członek programu' THEN count(DISTINCT r.customer_key) FILTER (WHERE r.paid_by_card) END AS people_by_scd2_key,
       round(avg(r.net_amount) FILTER (WHERE r.max_quantity < 30), 2) AS avg_receipt,
       (SELECT round(avg(visits), 2) FROM person_month p WHERE p.customer_type = r.customer_type) AS visits_per_active_month,
       (SELECT round(100.0 * count(*) FILTER (WHERE m > 1) / count(*), 1)
        FROM (SELECT person_id, count(DISTINCT year_month) AS m FROM person_month p WHERE p.customer_type = r.customer_type GROUP BY 1) x) AS returning_pct
FROM receipts r
GROUP BY r.customer_type
ORDER BY r.customer_type DESC;
