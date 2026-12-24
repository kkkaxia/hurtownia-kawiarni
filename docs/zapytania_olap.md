# Zapytania OLAP

Plik tworzy polecenie `python -m kawiarnie olap`. Pełne wyniki są w folderze `docs/olap`, a pod każdym zapytaniem widać najwyżej 12 pierwszych wierszy.

## 01. Slice (jeden wymiar ustalony: rok 2025)

Plik: `sql/olap/01_slice_godziny_2025.sql`, wynik: `docs/olap/01.csv` (liczba wierszy: 55).

```sql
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
```

| store_type | hour_label | receipts | revenue | share_pct | avg_receipt |
| --- | --- | ---: | ---: | ---: | ---: |
| centrum | 07:00 | 647 | 21 489 | 1,5 | 33,21 |
| centrum | 08:00 | 2276 | 73 776 | 5,3 | 32,41 |
| centrum | 09:00 | 2940 | 96 195 | 6,9 | 32,72 |
| centrum | 10:00 | 3330 | 107 048 | 7,6 | 32,15 |
| centrum | 11:00 | 3250 | 122 648 | 8,7 | 37,74 |
| centrum | 12:00 | 3457 | 132 015 | 9,4 | 38,19 |
| centrum | 13:00 | 3471 | 130 917 | 9,3 | 37,72 |
| centrum | 14:00 | 3135 | 118 712 | 8,5 | 37,87 |
| centrum | 15:00 | 3487 | 133 481 | 9,5 | 38,28 |
| centrum | 16:00 | 3654 | 138 647 | 9,9 | 37,94 |
| centrum | 17:00 | 3224 | 120 366 | 8,6 | 37,33 |
| centrum | 18:00 | 2403 | 95 421 | 6,8 | 39,71 |

**Wniosek.** W 2025 r. godzina najwyższego utargu zależy od typu lokalu: dworzec 07:00 (10,8% utargu), kampus 11:00 (12,1% utargu), centrum 16:00 (9,9% utargu), galeria 16:00 (11,5% utargu). Na kampusie po godzinie 18 powstaje tylko 6,1% utargu, a w galerii 21,0%. Jeden zestaw w tych samych godzinach w całej sieci nie ma więc sensu.

## 02. Dice (po dwie lub trzy wartości w trzech wymiarach: pora dnia, typ lokalu, kategoria)

Plik: `sql/olap/02_dice_pora_typ_kategoria.sql`, wynik: `docs/olap/02.csv` (liczba wierszy: 12).

```sql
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
```

| store_type | part_of_day | category_name | receipts_with_addon | coffee_receipts | addon_share_pct |
| --- | --- | --- | ---: | ---: | ---: |
| dworzec | rano | Pieczywo słodkie | 12764 | 31462 | 40,6 |
| dworzec | rano | Śniadania | 7769 | 31462 | 24,7 |
| dworzec | rano | Ciasta i desery | 1372 | 31462 | 4,4 |
| dworzec | popołudnie | Pieczywo słodkie | 6163 | 22841 | 27,0 |
| dworzec | popołudnie | Ciasta i desery | 6147 | 22841 | 26,9 |
| dworzec | popołudnie | Śniadania | 1105 | 22841 | 4,8 |
| kampus | rano | Pieczywo słodkie | 10783 | 26771 | 40,3 |
| kampus | rano | Śniadania | 7033 | 26771 | 26,3 |
| kampus | rano | Ciasta i desery | 2458 | 26771 | 9,2 |
| kampus | popołudnie | Ciasta i desery | 4482 | 13377 | 33,5 |
| kampus | popołudnie | Pieczywo słodkie | 2594 | 13377 | 19,4 |
| kampus | popołudnie | Śniadania | 1407 | 13377 | 10,5 |

**Wniosek.** Rano do kawy najczęściej trafia słodkie pieczywo: na 40,6% paragonów z kawą na dworcu i 40,3% na kampusie. Ciasto pojawia się rano na 9,2% takich paragonów na kampusie, a po południu już na 33,5%. Reguły asocjacyjne trzeba więc liczyć osobno dla obu pór dnia.

## 03. Roll-up z ROLLUP i GROUPING

Plik: `sql/olap/03_rollup_lokalizacja.sql`, wynik: `docs/olap/03.csv` (liczba wierszy: 13).

```sql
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
```

| region | city | store_name | grouping_level | revenue | margin | margin_pct | avg_receipt |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| lubelskie | Lublin | Kawiarnia Lublin Śródmieście | 0 | 1 391 010 | 1 084 022 | 77,9 | 35,82 |
| lubelskie | Lublin | Kawiarnia Lublin Wieniawa | 0 | 1 139 415 | 888 618 | 78,0 | 33,81 |
| lubelskie | razem | razem | 3 | 2 530 425 | 1 972 640 | 78,0 | 34,89 |
| małopolskie | Kraków | Kawiarnia Kraków Krowodrza | 0 | 1 183 785 | 924 160 | 78,1 | 33,96 |
| małopolskie | Kraków | Kawiarnia Kraków Stare Miasto | 0 | 1 342 688 | 1 048 630 | 78,1 | 31,79 |
| małopolskie | razem | razem | 3 | 2 526 472 | 1 972 790 | 78,1 | 32,77 |
| mazowieckie | Warszawa | Kawiarnia Warszawa Mokotów | 0 | 1 421 808 | 1 099 234 | 77,3 | 37,42 |
| mazowieckie | Warszawa | Kawiarnia Warszawa Ochota | 0 | 1 428 526 | 1 116 178 | 78,1 | 31,92 |
| mazowieckie | razem | razem | 3 | 2 850 335 | 2 215 413 | 77,7 | 34,45 |
| pomorskie | Gdańsk | Kawiarnia Gdańsk Śródmieście | 0 | 1 295 153 | 1 011 063 | 78,1 | 36,23 |
| pomorskie | Gdańsk | Kawiarnia Gdańsk Wrzeszcz | 0 | 1 267 155 | 979 486 | 77,3 | 37,42 |
| pomorskie | razem | razem | 3 | 2 562 309 | 1 990 549 | 77,7 | 36,81 |

**Wniosek.** Sieć uzyskała w dwa lata 10 469 540 zł utargu i 8 151 391 zł marży po koszcie surowców. Najwyższy utarg ma Kawiarnia Warszawa Ochota (1 428 526 zł), najniższy Kawiarnia Lublin Wieniawa (1 139 415 zł). Procent marży różni się między lokalami najwyżej o 0,8 punktu procentowego, więc o wyniku lokalu decyduje liczba paragonów i ich wartość. Najwyższy średni paragon, 37,42 zł, ma Kawiarnia Warszawa Mokotów.

## 04. Drill-down (rok, kwartał, miesiąc, dzień) z GROUPING SETS

Plik: `sql/olap/04_drilldown_spadek.sql`, wynik: `docs/olap/04.csv` (liczba wierszy: 38).

```sql
-- Pytanie 5: Jak dzień tygodnia, sezon i pogoda wpływają na dzienny utarg lokali?
-- Operacja: Drill-down (rok, kwartał, miesiąc, dzień) z GROUPING SETS.
-- Cel: znaleźć lokal i miesiąc z największym spadkiem rok do roku i zejść do dni, żeby poznać przyczynę.
WITH monthly AS (
    SELECT f.location_key, d.year, d.month, sum(f.net_amount) AS revenue
    FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key)
    GROUP BY 1, 2, 3
),
worst AS (
    SELECT b.location_key, b.month
    FROM monthly a JOIN monthly b ON b.location_key = a.location_key AND b.month = a.month AND a.year = 2024 AND b.year = 2025
    ORDER BY b.revenue / a.revenue LIMIT 1
),
days AS (
    SELECT l.store_name, d.year, d.quarter, d.month, d.full_date, coalesce(s.revenue, 0) AS revenue,
           (d.month = w.month) AS in_worst_month, (d.quarter = (w.month + 2) / 3) AS in_worst_quarter
    FROM worst w
    JOIN dw.dim_location l USING (location_key)
    JOIN dw.dim_date d ON d.date_key > 0
    LEFT JOIN (SELECT date_key, location_key, sum(net_amount) AS revenue FROM dw.fact_sales GROUP BY 1, 2) s
           ON s.date_key = d.date_key AND s.location_key = w.location_key
)
SELECT store_name,
       CASE GROUPING(year, quarter, month, full_date) WHEN 7 THEN '1 rok' WHEN 3 THEN '2 kwartał' WHEN 1 THEN '3 miesiąc' ELSE '4 dzień' END AS drill_level,
       year, quarter, month, full_date,
       round(sum(revenue), 0) AS revenue,
       count(*) FILTER (WHERE revenue = 0) AS days_without_sales
FROM days
GROUP BY GROUPING SETS ((store_name, year), (store_name, year, quarter), (store_name, year, quarter, month), (store_name, year, quarter, month, full_date))
HAVING GROUPING(quarter) = 1
    OR (GROUPING(month) = 1 AND bool_and(in_worst_quarter))
    OR (GROUPING(full_date) = 1 AND GROUPING(month) = 0 AND bool_and(in_worst_quarter))
    OR (GROUPING(full_date) = 0 AND year = 2025 AND bool_and(in_worst_month))
ORDER BY drill_level, year, quarter, month, full_date;
```

| store_name | drill_level | year | quarter | month | full_date | revenue | days_without_sales |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: |
| Kawiarnia Gdańsk Śródmieście | 1 rok | 2024 |  |  |  | 621 266 | 3 |
| Kawiarnia Gdańsk Śródmieście | 1 rok | 2025 |  |  |  | 673 887 | 17 |
| Kawiarnia Gdańsk Śródmieście | 2 kwartał | 2024 | 1 |  |  | 131 374 | 2 |
| Kawiarnia Gdańsk Śródmieście | 2 kwartał | 2025 | 1 |  |  | 125 049 | 15 |
| Kawiarnia Gdańsk Śródmieście | 3 miesiąc | 2024 | 1 | 1 |  | 42 155 | 1 |
| Kawiarnia Gdańsk Śródmieście | 3 miesiąc | 2024 | 1 | 2 |  | 41 920 | 0 |
| Kawiarnia Gdańsk Śródmieście | 3 miesiąc | 2024 | 1 | 3 |  | 47 299 | 1 |
| Kawiarnia Gdańsk Śródmieście | 3 miesiąc | 2025 | 1 | 1 |  | 44 753 | 1 |
| Kawiarnia Gdańsk Śródmieście | 3 miesiąc | 2025 | 1 | 2 |  | 23 209 | 14 |
| Kawiarnia Gdańsk Śródmieście | 3 miesiąc | 2025 | 1 | 3 |  | 57 087 | 0 |
| Kawiarnia Gdańsk Śródmieście | 4 dzień | 2025 | 1 | 2 | 2025-02-01 | 2 449 | 0 |
| Kawiarnia Gdańsk Śródmieście | 4 dzień | 2025 | 1 | 2 | 2025-02-02 | 2 041 | 0 |

**Wniosek.** Największy spadek miesięcznego utargu rok do roku ma Kawiarnia Gdańsk Śródmieście: luty 2025 r. przyniósł 23 209 zł wobec 41 920 zł rok wcześniej (-44,6%). Na poziomie dni widać przyczynę: lokal nie sprzedawał od 03.02 do 16.02.2025, czyli 14 dni. W tabeli zdarzeń jest wtedy zapisany remont, więc spadek nie oznacza utraty klientów.

## 05. CUBE (wszystkie kombinacje trzech wymiarów z sumami częściowymi)

Plik: `sql/olap/05_cube_kategoria_pora_typ.sql`, wynik: `docs/olap/05.csv` (liczba wierszy: 225).

```sql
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
```

| category_name | part_of_day | store_type | revenue | margin | margin_pct |
| --- | --- | --- | ---: | ---: | ---: |
| razem | cały dzień | wszystkie typy | 10 469 540 | 8 151 391 | 77,9 |
| razem | cały dzień | dworzec | 2 771 214 | 2 164 808 | 78,1 |
| razem | cały dzień | galeria | 2 688 964 | 2 078 720 | 77,3 |
| razem | cały dzień | centrum | 2 686 163 | 2 095 085 | 78,0 |
| razem | cały dzień | kampus | 2 323 199 | 1 812 778 | 78,0 |
| razem | popołudnie | wszystkie typy | 3 614 936 | 2 807 583 | 77,7 |
| razem | rano | wszystkie typy | 2 735 598 | 2 150 026 | 78,6 |
| razem | południe | wszystkie typy | 2 629 119 | 2 035 281 | 77,4 |
| razem | wieczór | wszystkie typy | 1 489 888 | 1 158 501 | 77,8 |
| razem | popołudnie | galeria | 1 155 230 | 893 002 | 77,3 |
| razem | rano | dworzec | 1 018 379 | 803 237 | 78,9 |
| razem | popołudnie | centrum | 980 672 | 764 180 | 77,9 |

**Wniosek.** Kawa daje 41,5% utargu i 44,8% marży. Najwyższy procent marży ma kategoria Herbata i czekolada (88,1%), najniższy kategoria Do domu (48,5%). Najwyższą marżę ma połączenie: Kawa, rano, dworzec (407 216 zł).

## 06. Funkcje okienkowe RANK i DENSE_RANK

Plik: `sql/olap/06_ranking_produktow.sql`, wynik: `docs/olap/06.csv` (liczba wierszy: 107).

```sql
-- Pytanie 3: Które produkty dają największy przychód i marżę w poszczególnych lokalach i porach dnia?
-- Operacja: funkcje okienkowe RANK i DENSE_RANK.
-- Cel: trzy najlepsze produkty w każdym lokalu i porze dnia według utargu i według marży oraz miejsca, w których listy się różnią.
WITH product_sales AS (
    SELECT l.store_name, t.part_of_day, t.part_of_day_sort, p.product_name,
           sum(f.net_amount) AS revenue, sum(f.margin_amount) AS margin
    FROM dw.fact_sales f
    JOIN dw.dim_location l USING (location_key)
    JOIN dw.dim_time t USING (time_key)
    JOIN dw.dim_product p USING (product_key)
    GROUP BY 1, 2, 3, 4
),
ranked AS (
    SELECT *,
           RANK()       OVER (PARTITION BY store_name, part_of_day ORDER BY revenue DESC) AS revenue_rank,
           DENSE_RANK() OVER (PARTITION BY store_name, part_of_day ORDER BY margin DESC)  AS margin_rank
    FROM product_sales
)
SELECT store_name, part_of_day, product_name, round(revenue, 0) AS revenue, round(margin, 0) AS margin,
       revenue_rank, margin_rank, (revenue_rank <= 3) <> (margin_rank <= 3) AS only_on_one_list
FROM ranked
WHERE revenue_rank <= 3 OR margin_rank <= 3
ORDER BY store_name, part_of_day_sort, revenue_rank;
```

| store_name | part_of_day | product_name | revenue | margin | revenue_rank | margin_rank | only_on_one_list |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| Kawiarnia Gdańsk Śródmieście | rano | Cappuccino | 24 293 | 20 503 | 1 | 1 | nie |
| Kawiarnia Gdańsk Śródmieście | rano | Latte | 22 451 | 18 563 | 2 | 2 | nie |
| Kawiarnia Gdańsk Śródmieście | rano | Flat white | 16 631 | 14 148 | 3 | 3 | nie |
| Kawiarnia Gdańsk Śródmieście | południe | Sałatka z kurczakiem | 24 057 | 17 780 | 1 | 3 | nie |
| Kawiarnia Gdańsk Śródmieście | południe | Cappuccino | 23 794 | 20 075 | 2 | 1 | nie |
| Kawiarnia Gdańsk Śródmieście | południe | Latte | 22 978 | 19 002 | 3 | 2 | nie |
| Kawiarnia Gdańsk Śródmieście | popołudnie | Latte | 42 827 | 35 415 | 1 | 1 | nie |
| Kawiarnia Gdańsk Śródmieście | popołudnie | Cappuccino | 40 135 | 33 870 | 2 | 2 | nie |
| Kawiarnia Gdańsk Śródmieście | popołudnie | Sernik | 28 169 | 18 723 | 3 | 4 | tak |
| Kawiarnia Gdańsk Śródmieście | popołudnie | Flat white | 27 223 | 23 163 | 4 | 3 | tak |
| Kawiarnia Gdańsk Śródmieście | wieczór | Latte | 18 334 | 15 163 | 1 | 2 | nie |
| Kawiarnia Gdańsk Śródmieście | wieczór | Cappuccino | 18 027 | 15 208 | 2 | 1 | nie |

**Wniosek.** Na pierwszym miejscu według utargu najczęściej są Cappuccino i Latte, każde w 12 z 32 połączeń lokalu i pory dnia. W 11 z nich lista trzech najlepszych produktów według marży różni się od listy według utargu. Najczęściej z listy marży wypada Sernik (8 razy), bo ma droższe surowce niż kawa.

## 07. Funkcje okienkowe LAG, średnia krocząca 7 dni i suma narastająca

Plik: `sql/olap/07_dynamika_lag.sql`, wynik: `docs/olap/07.csv` (liczba wierszy: 24).

```sql
-- Pytanie 5: Jak dzień tygodnia, sezon i pogoda wpływają na dzienny utarg lokali?
-- Operacja: funkcje okienkowe LAG, średnia krocząca 7 dni i suma narastająca.
-- Cel: zmiana utargu miesiąc do miesiąca i rok do roku oraz najwyższa średnia krocząca w miesiącu.
WITH daily AS (
    SELECT d.full_date, d.year, d.month, d.year_month, coalesce(sum(f.net_amount), 0) AS revenue
    FROM dw.dim_date d LEFT JOIN dw.fact_sales f USING (date_key)
    WHERE d.date_key > 0
    GROUP BY 1, 2, 3, 4
),
smoothed AS (
    SELECT *, avg(revenue) OVER (ORDER BY full_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS moving_avg_7
    FROM daily
),
monthly AS (
    SELECT year, month, year_month, sum(revenue) AS revenue, max(moving_avg_7) AS best_week_avg
    FROM smoothed GROUP BY 1, 2, 3
)
SELECT year_month, round(revenue, 0) AS revenue,
       round(100 * (revenue / LAG(revenue) OVER w - 1), 1) AS month_change_pct,
       round(100 * (revenue / LAG(revenue, 12) OVER w - 1), 1) AS year_change_pct,
       round(best_week_avg, 0) AS best_7_day_avg,
       round(sum(revenue) OVER (PARTITION BY year ORDER BY month), 0) AS revenue_ytd
FROM monthly
WINDOW w AS (ORDER BY year_month)
ORDER BY year_month;
```

| year_month | revenue | month_change_pct | year_change_pct | best_7_day_avg | revenue_ytd |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2024-01 | 375 167 |  |  | 13 483 | 375 167 |
| 2024-02 | 372 380 | -0,7 |  | 13 452 | 747 547 |
| 2024-03 | 402 327 | 8,0 |  | 13 904 | 1 149 874 |
| 2024-04 | 410 325 | 2,0 |  | 14 673 | 1 560 199 |
| 2024-05 | 443 954 | 8,2 |  | 15 213 | 2 004 153 |
| 2024-06 | 432 760 | -2,5 |  | 14 859 | 2 436 913 |
| 2024-07 | 400 177 | -7,5 |  | 14 248 | 2 837 090 |
| 2024-08 | 399 001 | -0,3 |  | 13 322 | 3 236 091 |
| 2024-09 | 371 682 | -6,8 |  | 12 771 | 3 607 773 |
| 2024-10 | 445 392 | 19,8 |  | 14 770 | 4 053 165 |
| 2024-11 | 445 211 | 0,0 |  | 15 358 | 4 498 376 |
| 2024-12 | 445 542 | 0,1 |  | 16 726 | 4 943 918 |

**Wniosek.** Utarg w 2025 r. był wyższy o 11,8% niż w 2024 r. Największy wzrost rok do roku przypada na marzec 2025 (+17,5%), a spadek tylko na luty 2025 (-0,8%), gdy jeden lokal był w remoncie, a luty 2024 r. miał o jeden dzień więcej. Najlepszy miesiąc to grudzień 2025 z utargiem 511 354 zł.

## 08. Agregacja warunkowa FILTER i COUNT(DISTINCT)

Plik: `sql/olap/08_czlonkowie_i_anonimowi.sql`, wynik: `docs/olap/08.csv` (liczba wierszy: 2).

```sql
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
```

| customer_type | receipts | people_by_id | people_by_scd2_key | avg_receipt | visits_per_active_month | returning_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| członek programu | 120498 | 2456 | 7 598 | 37,25 | 3,32 | 95,4 |
| anonimowy | 181490 | 58507 |  | 32,93 | 1,20 | 13,3 |

**Wniosek.** Średni paragon członka programu to 37,25 zł, a klienta anonimowego 32,93 zł (+13,1%). W miesiącu, w którym klient się pojawia, członek kupuje 3,32 raza, a klient rozpoznany po karcie 1,20 raza. Nie dowodzi to jeszcze, że program zwiększa zakupy, bo mogły się do niego zapisać osoby, które i tak kupują często. Liczenie po customer_key zamiast customer_id zawyżyłoby liczbę członków z 2 456 do 7 598, bo każda zmiana poziomu tworzy nową wersję klienta.

## 09. Pivot przez FILTER

Plik: `sql/olap/09_pivot_pogoda.sql`, wynik: `docs/olap/09.csv` (liczba wierszy: 15).

```sql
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
```

| temperature_group | precipitation_group | store_days | centrum | kampus | galeria | dworzec | cold_drinks_pct |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| mróz, poniżej 0 | bez opadów | 83 | 1 394 | 1 865 | 1 491 | 1 673 | 7,5 |
| mróz, poniżej 0 | słabe opady | 71 | 1 613 | 1 404 | 1 887 | 1 770 | 8,5 |
| mróz, poniżej 0 | silne opady | 14 | 1 225 | 660 | 2 066 | 1 864 | 7,6 |
| chłodno, 0-10 | bez opadów | 817 | 1 825 | 1 779 | 1 961 | 1 855 | 11,2 |
| chłodno, 0-10 | słabe opady | 871 | 1 716 | 1 760 | 1 935 | 1 858 | 11,3 |
| chłodno, 0-10 | silne opady | 204 | 1 567 | 1 918 | 1 990 | 1 773 | 11,5 |
| umiarkowanie, 10-20 | bez opadów | 792 | 1 949 | 1 890 | 1 869 | 1 914 | 13,1 |
| umiarkowanie, 10-20 | słabe opady | 698 | 1 877 | 1 803 | 1 804 | 1 920 | 13,3 |
| umiarkowanie, 10-20 | silne opady | 254 | 1 729 | 1 525 | 1 992 | 1 846 | 13,7 |
| ciepło, 20-28 | bez opadów | 778 | 2 048 | 1 315 | 1 744 | 1 939 | 19,9 |
| ciepło, 20-28 | słabe opady | 664 | 2 021 | 1 392 | 1 736 | 2 027 | 19,9 |
| ciepło, 20-28 | silne opady | 218 | 1 886 | 1 137 | 1 840 | 1 935 | 20,3 |

**Wniosek.** Pogoda wpływa głównie na wybór produktów: udział zimnych napojów rośnie z 7,9% przy mrozie do 27,7% w upał. Silne opady obniżają utarg w centrum: przy 10-20 stopniach z 1 949 do 1 729 zł dziennie, a w galerii utarg rośnie z 1 869 do 1 992 zł. Niski utarg kampusu w ciepłe dni bez opadów (1 315 zł) bierze się głównie z przerwy wakacyjnej. Mroźnych dni jest mało, więc ich średnie są niepewne.

## 10. Drill-across (fact_sales i fact_stock_daily)

Plik: `sql/olap/10_promocje_i_magazyn.sql`, wynik: `docs/olap/10.csv` (liczba wierszy: 4).

```sql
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
```

| ingredient_scope | phase | usage_change_pct | waste_pct_before | waste_pct | stockout_pct_before | stockout_pct |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| objęte promocją | promocja | 20,9 | 4,2 | 2,8 | 2,4 | 5,5 |
| objęte promocją | 7 dni po | 3,7 | 3,7 | 3,7 | 2,3 | 2,0 |
| pozostałe | promocja | 3,1 | 9,7 | 9,3 | 3,0 | 3,4 |
| pozostałe | 7 dni po | 1,6 | 9,5 | 9,3 | 3,2 | 2,7 |

**Wniosek.** W czasie promocji zużycie objętych nią surowców rośnie o 20,9%, a pozostałych o 3,1%. Udział dni z brakiem surowca zmienia się z 2,4% na 5,5%, a straty surowców szybko psujących się z 4,2% na 2,8% dostaw. W ciągu 7 dni po promocji braki wynoszą 2,0%, a straty 3,7%. Promocjom towarzyszą więc większe zużycie i częstsze braki, a strat jest mniej. Samo porównanie okresów nie dowodzi jednak przyczyny.

## 11. Drill-across (fact_sales, fact_stock_daily i tabele wyników dm_*)

Plik: `sql/olap/11_zestawy_gdzie_i_kiedy.sql`, wynik: `docs/olap/11.csv` (liczba wierszy: 6).

```sql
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
```

| recommendation_id | set_name | price_set | store_type | part_of_day | best_hours | best_days | revenue_per_month | lift | conversion_needed_pct | avg_stockout_pct | worst_stockout_pct | waste_pct | scenario_margin_per_month | order_advice |
| ---: | --- | ---: | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | Kawa filtrowana + Owsianka z owocami | 28,8 | dworzec | rano | 7:00-9:00 | poniedziałek, wtorek, środa, czwartek, sobota, niedziela | 42 432 | 1,29 | 2,9 | 0,4 | 1,2 | 0,0 | 27,57 | obecny zapas wystarcza |
| 2 | Americano + Granola z jogurtem | 29,7 | kampus | rano | 9:00-11:00 | poniedziałek, wtorek, czwartek, piątek, sobota | 37 960 | 1,53 | 3,2 | 0,8 | 1,9 | 1,4 | 25,71 | obecny zapas wystarcza |
| 3 | Americano + Kanapka z hummusem | 30,7 | dworzec | rano | 7:00-9:00 | poniedziałek, środa, czwartek, sobota | 42 432 | 1,33 | 3,4 | 3,3 | 6,3 | 5,0 | 25,38 | zwiększyć zamówienie: Pieczywo kanapkowe |
| 4 | Americano + Granola z jogurtem | 29,7 | dworzec | rano | 7:00-9:00 | poniedziałek, wtorek, czwartek, sobota | 42 432 | 1,33 | 3,2 | 0,9 | 2,8 | 0,0 | 23,23 | obecny zapas wystarcza |
| 5 | Kawa filtrowana + Owsianka z owocami | 28,8 | kampus | rano | 9:00-11:00 | poniedziałek, środa, piątek, sobota | 37 960 | 1,23 | 2,9 | 2,2 | 6,2 | 1,7 | 17,78 | zwiększyć zamówienie: Mleko krowie |
| 6 | Americano + Kanapka z hummusem | 30,7 | centrum | rano | 9:00-11:00 | poniedziałek, wtorek, środa, czwartek | 23 706 | 1,28 | 3,4 | 2,8 | 5,9 | 6,7 | 15,70 | zwiększyć zamówienie: Pieczywo kanapkowe |

**Wniosek.** Najwyższą marżę w scenariuszu daje zestaw Kawa filtrowana + Owsianka z owocami (dworzec, rano, 7:00-9:00): 27,57 zł miesięcznie w dwóch lokalach tego typu, gdy 10% klientów z samą kawą dobierze dodatek. To mała kwota, bo rabat dostają też klienci, którzy i tak kupiliby oba produkty. W 3 z 6 rekomendacji trzeba zwiększyć zamówienie, bo jednego ze składników dodatku brakuje w ponad 5% dni pracy lokalu.

## 12. Drill-across (fact_stock_daily i dm_order_simulation) z ROLLUP po grupach surowców

Plik: `sql/olap/12_zamowienie_wedlug_prognozy.sql`, wynik: `docs/olap/12.csv` (liczba wierszy: 6).

```sql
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
```

| ingredient_group | recorded_waste | waste_current | waste_forecast | waste_change_pct | shortage_current | shortage_forecast | shortage_change_pct | stockout_pct_current | stockout_pct_forecast |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| pieczywo | 6 624 | 6 629 | 6 088 | -8,2 | 3 242 | 3 244 | 0,1 | 8,0 | 8,7 |
| ciasta | 4 260 | 4 216 | 3 686 | -12,6 | 3 935 | 4 519 | 14,9 | 6,0 | 7,0 |
| owoce i warzywa | 626 | 643 | 657 | 2,1 | 223 | 265 | 18,9 | 3,4 | 3,9 |
| mięso i ryby | 550 | 577 | 522 | -9,5 | 875 | 864 | -1,2 | 7,7 | 6,8 |
| nabiał | 153 | 152 | 88 | -42,0 | 514 | 396 | -23,0 | 5,3 | 4,2 |
| razem | 12 213 | 12 217 | 11 042 | -9,6 | 8 789 | 9 288 | 5,7 | 6,7 | 7,3 |

**Wniosek.** Zamówienie według prognozy zmienia straty z 12 217 zł na 11 042 zł (-9,6%), a wartość braków z 8 789 zł na 9 288 zł (+5,7%). Najlepszy wynik ma grupa nabiał: straty -42,0%, braki -23,0%. Braki rosną wyraźnie w grupach: ciasta oraz owoce i warzywa. Prognoza ogranicza straty, ale sama nie rozwiązuje problemu braków.
