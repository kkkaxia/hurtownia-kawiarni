-- Zasilenie hurtowni ze strefy staging. Kolejność: wymiary, receptury, fakty, indeksy.

-- Wymiar daty -----------------------------------------------------------------
INSERT INTO dw.dim_date
VALUES (0, DATE '1900-01-01', 1, 1, 'nieznany', 1, 1900, 1, 'nieznany', false, false, 'brak', false, false, false, 'nieznany', 'nieznany');

INSERT INTO dw.dim_date
SELECT to_char(full_date, 'YYYYMMDD')::integer, full_date,
       extract(day FROM full_date), extract(month FROM full_date), month_name,
       extract(quarter FROM full_date), extract(year FROM full_date),
       extract(isodow FROM full_date), day_name, extract(isodow FROM full_date) >= 6,
       is_holiday, coalesce(holiday_name, 'brak'), is_day_before_holiday, is_trading_sunday, is_closed,
       academic_period, to_char(full_date, 'YYYY-MM')
FROM staging.stg_calendar;

-- Wymiar godziny ----------------------------------------------------------------
INSERT INTO dw.dim_time VALUES (0, -1, 'nieznana', 'nieznana', 9);

INSERT INTO dw.dim_time
SELECT h + 1, h, to_char(h, 'FM00') || ':00',
       CASE WHEN h BETWEEN 6 AND 10 THEN 'rano' WHEN h BETWEEN 11 AND 13 THEN 'południe'
            WHEN h BETWEEN 14 AND 17 THEN 'popołudnie' WHEN h BETWEEN 18 AND 21 THEN 'wieczór' ELSE 'noc' END,
       CASE WHEN h BETWEEN 6 AND 10 THEN 1 WHEN h BETWEEN 11 AND 13 THEN 2
            WHEN h BETWEEN 14 AND 17 THEN 3 WHEN h BETWEEN 18 AND 21 THEN 4 ELSE 5 END
FROM generate_series(0, 23) AS h;

-- Proste wymiary --------------------------------------------------------------------
INSERT INTO dw.dim_location VALUES (0, 'brak', 'nieznany', 'nieznany', 'nieznany', 'nieznany', 'nieznany', NULL, NULL);
INSERT INTO dw.dim_location
SELECT row_number() OVER (ORDER BY store_id), store_id, store_name, region, city, district, store_type, open_from, open_to
FROM staging.stg_stores;

INSERT INTO dw.dim_employee VALUES (0, 'nieznany', 'nieznany', 'nieznany', NULL);
INSERT INTO dw.dim_employee
SELECT row_number() OVER (ORDER BY employee_id), employee_id, position, store_id, hired_at
FROM staging.stg_employees;

INSERT INTO dw.dim_payment VALUES (0, 'nieznany', 'nieznany');
INSERT INTO dw.dim_payment
SELECT row_number() OVER (ORDER BY payment_id), payment_id, payment_name FROM staging.stg_payments;

INSERT INTO dw.dim_channel VALUES (0, 'nieznany', 'nieznany');
INSERT INTO dw.dim_channel
SELECT row_number() OVER (ORDER BY channel_id), channel_id, channel_name FROM staging.stg_channels;

INSERT INTO dw.dim_promotion VALUES (0, 'brak', 'bez promocji', 'brak', 0);
INSERT INTO dw.dim_promotion
SELECT row_number() OVER (ORDER BY promotion_id), promotion_id, promotion_name, promotion_type, discount, valid_from, valid_to, scope_products, scope_stores
FROM staging.stg_promotions;

INSERT INTO dw.dim_ingredient VALUES (0, 'brak', 'nieznany', 'nieznany', 'szt', 0, false, 'brak', 1);
INSERT INTO dw.dim_ingredient
SELECT row_number() OVER (ORDER BY ingredient_id), ingredient_id, ingredient_name, ingredient_group, unit,
       shelf_life_days, shelf_life_days <= 7, delivery_days, pack_size
FROM staging.stg_ingredients;

INSERT INTO dw.dim_weather
VALUES (0, 'nieznane', DATE '1900-01-01', 0, 0, 0, 0, 0, 0, 0, 'nieznana', 9, 'nieznane', 9);
INSERT INTO dw.dim_weather
SELECT row_number() OVER (ORDER BY city, date), city, date, weather_code,
       temperature_2m_mean, temperature_2m_max, temperature_2m_min, precipitation_sum,
       round(sunshine_duration / 3600, 2), wind_speed_10m_max,
       CASE WHEN temperature_2m_max < 0 THEN 'mróz, poniżej 0' WHEN temperature_2m_max < 10 THEN 'chłodno, 0-10'
            WHEN temperature_2m_max < 20 THEN 'umiarkowanie, 10-20' WHEN temperature_2m_max < 28 THEN 'ciepło, 20-28'
            ELSE 'upał, od 28' END,
       CASE WHEN temperature_2m_max < 0 THEN 1 WHEN temperature_2m_max < 10 THEN 2
            WHEN temperature_2m_max < 20 THEN 3 WHEN temperature_2m_max < 28 THEN 4 ELSE 5 END,
       CASE WHEN precipitation_sum < 0.2 THEN 'bez opadów' WHEN precipitation_sum < 5 THEN 'słabe opady' ELSE 'silne opady' END,
       CASE WHEN precipitation_sum < 0.2 THEN 1 WHEN precipitation_sum < 5 THEN 2 ELSE 3 END
FROM staging.stg_weather;

-- Produkt, SCD typu 2 -----------------------------------------------------------------
-- Nowa wersja powstaje w dniu zmiany ceny albo ceny któregoś surowca z receptury.
INSERT INTO dw.dim_product
VALUES (0, 'brak', 'nieznany', 'nieznany', 'nie dotyczy', false, 0, 0, DATE '1900-01-01', DATE '9999-12-31', true);

WITH change_dates AS (
    SELECT product_id, valid_from FROM staging.stg_price_list
    UNION
    SELECT r.product_id, c.valid_from
    FROM staging.stg_recipes r JOIN staging.stg_ingredient_costs c USING (ingredient_id)
),
priced AS (
    SELECT d.product_id, d.valid_from,
           (SELECT p.unit_price FROM staging.stg_price_list p
            WHERE p.product_id = d.product_id AND p.valid_from <= d.valid_from
            ORDER BY p.valid_from DESC LIMIT 1) AS unit_price,
           (SELECT round(sum(r.quantity * (
                       SELECT c.unit_cost FROM staging.stg_ingredient_costs c
                       WHERE c.ingredient_id = r.ingredient_id AND c.valid_from <= d.valid_from
                       ORDER BY c.valid_from DESC LIMIT 1)), 4)
            FROM staging.stg_recipes r WHERE r.product_id = d.product_id) AS unit_cost
    FROM change_dates d
),
changed AS (
    SELECT *, lag(unit_price) OVER w AS previous_price, lag(unit_cost) OVER w AS previous_cost
    FROM priced WINDOW w AS (PARTITION BY product_id ORDER BY valid_from)
),
versions AS (
    SELECT product_id, valid_from, unit_price, unit_cost,
           lead(valid_from) OVER (PARTITION BY product_id ORDER BY valid_from) AS next_from
    FROM changed
    WHERE previous_price IS NULL OR (unit_price, unit_cost) IS DISTINCT FROM (previous_price, previous_cost)
)
INSERT INTO dw.dim_product
SELECT row_number() OVER (ORDER BY v.product_id, v.valid_from), v.product_id, p.product_name, p.category_name,
       coalesce(p.temperature, 'nie dotyczy'), p.season_from IS NOT NULL, v.unit_price, v.unit_cost,
       v.valid_from, coalesce(v.next_from - 1, DATE '9999-12-31'), v.next_from IS NULL
FROM versions v JOIN staging.stg_products p USING (product_id);

-- Klient, SCD typu 2 --------------------------------------------------------------------
-- Klucz 0 to sprzedaż anonimowa: klient nie pokazał karty programu.
INSERT INTO dw.dim_customer
VALUES (0, 'brak', 'anonimowy', 'brak', 'brak danych', 'nieznane', NULL, DATE '1900-01-01', DATE '9999-12-31', true);

WITH changed AS (
    SELECT customer_id, valid_from, loyalty_level,
           lag(loyalty_level) OVER (PARTITION BY customer_id ORDER BY valid_from) AS previous_level
    FROM staging.stg_customer_levels
),
versions AS (
    SELECT customer_id, valid_from, loyalty_level,
           lead(valid_from) OVER (PARTITION BY customer_id ORDER BY valid_from) AS next_from
    FROM changed WHERE loyalty_level IS DISTINCT FROM previous_level
)
INSERT INTO dw.dim_customer
SELECT row_number() OVER (ORDER BY v.customer_id, v.valid_from), v.customer_id, 'członek programu', v.loyalty_level,
       CASE WHEN c.birth_year IS NULL THEN 'brak danych' WHEN 2025 - c.birth_year < 25 THEN 'do 24 lat'
            WHEN 2025 - c.birth_year < 35 THEN '25-34' WHEN 2025 - c.birth_year < 50 THEN '35-49'
            WHEN 2025 - c.birth_year < 65 THEN '50-64' ELSE '65 i więcej' END,
       c.city, c.registered_at, v.valid_from, coalesce(v.next_from - 1, DATE '9999-12-31'), v.next_from IS NULL
FROM versions v JOIN staging.stg_customers c USING (customer_id);

-- Receptury dla każdej wersji produktu ------------------------------------------------------
INSERT INTO dw.bridge_recipe
SELECT p.product_key, i.ingredient_key, r.quantity
FROM staging.stg_recipes r
JOIN dw.dim_product p USING (product_id)
JOIN dw.dim_ingredient i USING (ingredient_id);

-- Fakty sprzedaży ------------------------------------------------------------------------------
-- Wersja produktu i klienta jest wybierana po dacie sprzedaży, a nie po znaczniku is_current.
INSERT INTO dw.fact_sales
SELECT l.receipt_id, l.line_no, d.date_key, extract(hour FROM r.sold_at)::smallint + 1, s.location_key, p.product_key,
       coalesce(c.customer_key, 0), e.employee_key, pay.payment_key, ch.channel_key, coalesce(pr.promotion_key, 0), w.weather_key,
       r.card_token, l.quantity, l.unit_price,
       l.quantity * l.unit_price, l.discount_amount, l.quantity * l.unit_price - l.discount_amount,
       round(l.quantity * p.unit_cost, 2),
       l.quantity * l.unit_price - l.discount_amount - round(l.quantity * p.unit_cost, 2)
FROM staging.stg_receipt_lines l
JOIN staging.stg_receipts r USING (receipt_id)
JOIN dw.dim_date d ON d.full_date = r.sold_at::date
JOIN dw.dim_location s USING (store_id)
JOIN dw.dim_product p ON p.product_id = l.product_id AND r.sold_at::date BETWEEN p.valid_from AND p.valid_to
JOIN dw.dim_employee e USING (employee_id)
JOIN dw.dim_payment pay USING (payment_id)
JOIN dw.dim_channel ch USING (channel_id)
JOIN dw.dim_weather w ON w.city = s.city AND w.full_date = r.sold_at::date
LEFT JOIN dw.dim_promotion pr ON pr.promotion_id = l.promotion_id
LEFT JOIN dw.dim_customer c ON c.customer_id = r.customer_id AND r.sold_at::date BETWEEN c.valid_from AND c.valid_to;

-- Fakty magazynowe ---------------------------------------------------------------------------------
WITH costs AS (
    SELECT ingredient_id, unit_cost, valid_from,
           coalesce(lead(valid_from) OVER (PARTITION BY ingredient_id ORDER BY valid_from) - 1, DATE '9999-12-31') AS valid_to
    FROM staging.stg_ingredient_costs
)
INSERT INTO dw.fact_stock_daily
SELECT d.date_key, s.location_key, i.ingredient_key, m.opening_qty, m.delivery_qty, m.usage_qty, m.waste_qty, m.closing_qty,
       (m.stockout_time IS NOT NULL)::integer, m.stockout_time,
       round(m.delivery_qty * c.unit_cost, 2), round(m.usage_qty * c.unit_cost, 2), round(m.waste_qty * c.unit_cost, 2)
FROM staging.stg_stock_daily m
JOIN dw.dim_date d ON d.full_date = m.date
JOIN dw.dim_location s USING (store_id)
JOIN dw.dim_ingredient i USING (ingredient_id)
JOIN costs c ON c.ingredient_id = m.ingredient_id AND m.date BETWEEN c.valid_from AND c.valid_to;

-- Indeksy na kluczach obcych, zakładane po załadowaniu, bo tak jest szybciej -----------------------------
CREATE INDEX ix_sales_date      ON dw.fact_sales (date_key);
CREATE INDEX ix_sales_time      ON dw.fact_sales (time_key);
CREATE INDEX ix_sales_location  ON dw.fact_sales (location_key);
CREATE INDEX ix_sales_product   ON dw.fact_sales (product_key);
CREATE INDEX ix_sales_customer  ON dw.fact_sales (customer_key);
CREATE INDEX ix_sales_employee  ON dw.fact_sales (employee_key);
CREATE INDEX ix_sales_payment   ON dw.fact_sales (payment_key);
CREATE INDEX ix_sales_channel   ON dw.fact_sales (channel_key);
CREATE INDEX ix_sales_promotion ON dw.fact_sales (promotion_key);
CREATE INDEX ix_sales_weather   ON dw.fact_sales (weather_key);
CREATE INDEX ix_stock_location  ON dw.fact_stock_daily (location_key);
CREATE INDEX ix_stock_ingredient ON dw.fact_stock_daily (ingredient_key);
CREATE INDEX ix_recipe_ingredient ON dw.bridge_recipe (ingredient_key);

ANALYZE dw.dim_date, dw.dim_product, dw.dim_customer, dw.dim_weather, dw.fact_sales, dw.fact_stock_daily, dw.bridge_recipe;
