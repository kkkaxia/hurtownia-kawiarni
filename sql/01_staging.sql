-- Strefa staging: czyste, typowane dane źródłowe oraz tabele kontroli jakości.
-- Skrypt jest częścią pełnego przeładowania, dlatego najpierw usuwa stare tabele stg_*.
CREATE SCHEMA IF NOT EXISTS staging;

CREATE TABLE IF NOT EXISTS staging.etl_log (
    log_id     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id   integer     NOT NULL,
    step_name  text        NOT NULL,
    row_count  bigint,
    logged_at  timestamptz NOT NULL DEFAULT clock_timestamp()
);
COMMENT ON TABLE staging.etl_log IS 'Dziennik kroków ETL. Kolejne uruchomienia dopisują wiersze z nowym batch_id';

DROP TABLE IF EXISTS
    staging.stg_stores, staging.stg_products, staging.stg_price_list, staging.stg_ingredients,
    staging.stg_ingredient_costs, staging.stg_recipes, staging.stg_employees, staging.stg_payments,
    staging.stg_channels, staging.stg_promotions, staging.stg_customers, staging.stg_customer_levels,
    staging.stg_weather, staging.stg_calendar, staging.stg_events, staging.stg_receipts,
    staging.stg_receipt_lines, staging.stg_stock_daily, staging.rejected_records, staging.etl_quality_report;

CREATE TABLE staging.stg_stores (
    store_id text PRIMARY KEY, store_name text NOT NULL, city text NOT NULL, region text NOT NULL,
    district text NOT NULL, store_type text NOT NULL, open_from time NOT NULL, open_to time NOT NULL
);
CREATE TABLE staging.stg_products (
    product_id text PRIMARY KEY, product_name text NOT NULL, category_name text NOT NULL,
    temperature text, season_from text, season_to text
);
CREATE TABLE staging.stg_price_list (
    product_id text NOT NULL, valid_from date NOT NULL, unit_price numeric(10,2) NOT NULL,
    PRIMARY KEY (product_id, valid_from)
);
CREATE TABLE staging.stg_ingredients (
    ingredient_id text PRIMARY KEY, ingredient_name text NOT NULL, ingredient_group text NOT NULL,
    unit text NOT NULL, shelf_life_days integer NOT NULL, delivery_days text NOT NULL, pack_size numeric(10,3) NOT NULL
);
CREATE TABLE staging.stg_ingredient_costs (
    ingredient_id text NOT NULL, valid_from date NOT NULL, unit_cost numeric(10,2) NOT NULL,
    PRIMARY KEY (ingredient_id, valid_from)
);
CREATE TABLE staging.stg_recipes (
    product_id text NOT NULL, ingredient_id text NOT NULL, quantity numeric(10,4) NOT NULL,
    PRIMARY KEY (product_id, ingredient_id)
);
CREATE TABLE staging.stg_employees (
    employee_id text PRIMARY KEY, first_name text NOT NULL, last_name text NOT NULL,
    position text NOT NULL, store_id text NOT NULL, hired_at date NOT NULL
);
CREATE TABLE staging.stg_payments (payment_id text PRIMARY KEY, payment_name text NOT NULL);
CREATE TABLE staging.stg_channels (channel_id text PRIMARY KEY, channel_name text NOT NULL);
CREATE TABLE staging.stg_promotions (
    promotion_id text PRIMARY KEY, promotion_name text NOT NULL, promotion_type text NOT NULL,
    valid_from date NOT NULL, valid_to date NOT NULL, discount numeric(5,3) NOT NULL,
    scope_products text NOT NULL, scope_stores text NOT NULL
);
CREATE TABLE staging.stg_customers (
    customer_id text PRIMARY KEY, first_name text NOT NULL, last_name text NOT NULL, email text NOT NULL,
    birth_year smallint, birth_year_status text NOT NULL, city text NOT NULL, registered_at date NOT NULL
);
COMMENT ON COLUMN staging.stg_customers.email IS 'Dane osobowe zostają w staging i nie trafiają do hurtowni';
CREATE TABLE staging.stg_customer_levels (
    customer_id text NOT NULL, valid_from date NOT NULL, loyalty_level text NOT NULL,
    PRIMARY KEY (customer_id, valid_from)
);
CREATE TABLE staging.stg_weather (
    city text NOT NULL, date date NOT NULL, weather_code smallint NOT NULL,
    temperature_2m_mean numeric(5,1) NOT NULL, temperature_2m_max numeric(5,1) NOT NULL,
    temperature_2m_min numeric(5,1) NOT NULL, precipitation_sum numeric(6,2) NOT NULL,
    rain_sum numeric(6,2) NOT NULL, snowfall_sum numeric(6,2) NOT NULL, precipitation_hours numeric(5,1) NOT NULL,
    sunshine_duration numeric(9,2) NOT NULL, wind_speed_10m_max numeric(5,1) NOT NULL,
    PRIMARY KEY (city, date)
);
CREATE TABLE staging.stg_calendar (
    full_date date PRIMARY KEY, month_name text NOT NULL, day_name text NOT NULL, is_holiday boolean NOT NULL,
    holiday_name text, is_trading_sunday boolean NOT NULL, is_day_before_holiday boolean NOT NULL,
    is_closed boolean NOT NULL, academic_period text NOT NULL
);
CREATE TABLE staging.stg_events (
    event_id text PRIMARY KEY, event_type text NOT NULL, event_name text NOT NULL, store_id text NOT NULL,
    date_from date NOT NULL, date_to date NOT NULL, product_id text, quantity integer, description text NOT NULL
);
CREATE TABLE staging.stg_receipts (
    receipt_id bigint PRIMARY KEY, store_id text NOT NULL, sold_at timestamp NOT NULL, employee_id text NOT NULL,
    customer_id text, payment_id text NOT NULL, channel_id text NOT NULL, card_token text
);
CREATE TABLE staging.stg_receipt_lines (
    receipt_id bigint NOT NULL, line_no smallint NOT NULL, product_id text NOT NULL, quantity integer NOT NULL,
    unit_price numeric(10,2) NOT NULL, discount_amount numeric(10,2) NOT NULL, promotion_id text,
    PRIMARY KEY (receipt_id, line_no)
);
CREATE TABLE staging.stg_stock_daily (
    date date NOT NULL, store_id text NOT NULL, ingredient_id text NOT NULL,
    opening_qty numeric(12,4) NOT NULL, delivery_qty numeric(12,4) NOT NULL, usage_qty numeric(12,4) NOT NULL,
    waste_qty numeric(12,4) NOT NULL, closing_qty numeric(12,4) NOT NULL, stockout_time time,
    is_reconstructed boolean NOT NULL,
    PRIMARY KEY (date, store_id, ingredient_id)
);
COMMENT ON COLUMN staging.stg_stock_daily.is_reconstructed IS 'Wiersz odtworzony przez regułę R15, bo w pliku źródłowym brakowało dnia';

CREATE TABLE staging.rejected_records (
    rejected_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id     integer NOT NULL,
    rule_code    text    NOT NULL,
    source_table text    NOT NULL,
    source_row   jsonb   NOT NULL,
    reason       text    NOT NULL
);
COMMENT ON TABLE staging.rejected_records IS 'Wiersze odrzucone przez reguły jakości razem z oryginalną treścią';

CREATE TABLE staging.etl_quality_report (
    batch_id      integer NOT NULL,
    rule_code     text    NOT NULL,
    source_table  text    NOT NULL,
    rule_name     text    NOT NULL,
    action        text    NOT NULL,
    rows_before   integer NOT NULL,
    rows_fixed    integer NOT NULL,
    rows_rejected integer NOT NULL,
    rows_after    integer NOT NULL,
    PRIMARY KEY (rule_code, source_table)
);
COMMENT ON TABLE staging.etl_quality_report IS 'Liczba błędów przed czyszczeniem i po nim. Wartość po jest liczona ponownie na tabelach staging';
