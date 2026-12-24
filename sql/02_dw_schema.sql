-- Hurtownia: 11 wymiarów, 2 tabele faktów i tabela pomostowa z recepturami.
-- Każdy wymiar ma wiersz z kluczem 0 dla wartości nieznanej albo nieobecnej, dzięki temu klucze obce w faktach są NOT NULL.
DROP SCHEMA IF EXISTS dw CASCADE;
CREATE SCHEMA dw;
COMMENT ON SCHEMA dw IS 'Hurtownia danych sieci kawiarni: sprzedaż paragonowa i dzienny stan surowców';

CREATE TABLE dw.dim_date (
    date_key          integer PRIMARY KEY,
    full_date         date     NOT NULL UNIQUE,
    day               smallint NOT NULL,
    month             smallint NOT NULL,
    month_name        text     NOT NULL,
    quarter           smallint NOT NULL,
    year              smallint NOT NULL,
    day_of_week       smallint NOT NULL,
    day_name          text     NOT NULL,
    is_weekend        boolean  NOT NULL,
    is_holiday        boolean  NOT NULL,
    holiday_name      text     NOT NULL,
    is_day_before_holiday boolean NOT NULL,
    is_trading_sunday boolean  NOT NULL,
    is_closed         boolean  NOT NULL,
    academic_period   text     NOT NULL,
    year_month        text     NOT NULL
);
COMMENT ON TABLE dw.dim_date IS 'Wymiar daty wspólny dla obu tabel faktów. Klucz w zapisie RRRRMMDD';
COMMENT ON COLUMN dw.dim_date.academic_period IS 'Okres roku akademickiego według kalendarza UMCS';
COMMENT ON COLUMN dw.dim_date.is_closed IS 'Dzień, w którym wszystkie lokale są zamknięte: Nowy Rok, Wielkanoc, 25 grudnia';

CREATE TABLE dw.dim_time (
    time_key         smallint PRIMARY KEY,
    hour             smallint NOT NULL,
    hour_label       text     NOT NULL,
    part_of_day      text     NOT NULL,
    part_of_day_sort smallint NOT NULL
);
COMMENT ON TABLE dw.dim_time IS 'Godzina sprzedaży. Klucz to godzina plus 1, a klucz 0 oznacza godzinę nieznaną';
COMMENT ON COLUMN dw.dim_time.part_of_day IS 'Rano 6-10, południe 11-13, popołudnie 14-17, wieczór 18-21, poza tym noc';

CREATE TABLE dw.dim_location (
    location_key smallint PRIMARY KEY,
    store_id     text NOT NULL UNIQUE,
    store_name   text NOT NULL,
    region       text NOT NULL,
    city         text NOT NULL,
    district     text NOT NULL,
    store_type   text NOT NULL,
    open_from    time,
    open_to      time
);
COMMENT ON TABLE dw.dim_location IS 'Lokal wspólny dla obu tabel faktów. Hierarchia: województwo, miasto, dzielnica, lokal';

CREATE TABLE dw.dim_product (
    product_key   integer PRIMARY KEY,
    product_id    text          NOT NULL,
    product_name  text          NOT NULL,
    category_name text          NOT NULL,
    temperature   text          NOT NULL,
    is_seasonal   boolean       NOT NULL,
    unit_price    numeric(10,2) NOT NULL,
    unit_cost     numeric(10,4) NOT NULL,
    valid_from    date          NOT NULL,
    valid_to      date          NOT NULL,
    is_current    boolean       NOT NULL,
    UNIQUE (product_id, valid_from),
    CHECK (valid_from <= valid_to)
);
COMMENT ON TABLE dw.dim_product IS 'Produkt, SCD typu 2: zmiana ceny lub kosztu tworzy nową wersję wiersza';
COMMENT ON COLUMN dw.dim_product.unit_cost IS 'Koszt surowców na jedną sztukę: receptura razy ceny surowców z danego okresu';

CREATE TABLE dw.dim_customer (
    customer_key  integer PRIMARY KEY,
    customer_id   text    NOT NULL,
    customer_type text    NOT NULL,
    loyalty_level text    NOT NULL,
    age_group     text    NOT NULL,
    city          text    NOT NULL,
    registered_at date,
    valid_from    date    NOT NULL,
    valid_to      date    NOT NULL,
    is_current    boolean NOT NULL,
    UNIQUE (customer_id, valid_from),
    CHECK (valid_from <= valid_to)
);
COMMENT ON TABLE dw.dim_customer IS 'Klient programu, SCD typu 2: zmiana poziomu lojalnościowego tworzy nową wersję. Bez imion i adresów e-mail';

CREATE TABLE dw.dim_employee (
    employee_key integer PRIMARY KEY,
    employee_id  text NOT NULL UNIQUE,
    position     text NOT NULL,
    store_id     text NOT NULL,
    hired_at     date
);
COMMENT ON TABLE dw.dim_employee IS 'Sprzedawca. Imiona i nazwiska zostają w staging';

CREATE TABLE dw.dim_payment (
    payment_key  smallint PRIMARY KEY,
    payment_id   text NOT NULL UNIQUE,
    payment_name text NOT NULL
);
COMMENT ON TABLE dw.dim_payment IS 'Sposób płatności';

CREATE TABLE dw.dim_channel (
    channel_key  smallint PRIMARY KEY,
    channel_id   text NOT NULL UNIQUE,
    channel_name text NOT NULL
);
COMMENT ON TABLE dw.dim_channel IS 'Kanał sprzedaży';

CREATE TABLE dw.dim_promotion (
    promotion_key  smallint PRIMARY KEY,
    promotion_id   text         NOT NULL UNIQUE,
    promotion_name text         NOT NULL,
    promotion_type text         NOT NULL,
    discount       numeric(5,3) NOT NULL,
    valid_from     date,
    valid_to       date, scope_products text, scope_stores text
);
COMMENT ON TABLE dw.dim_promotion IS 'Promocja lub rabat klubowy z zakresem produktów i lokali. Klucz 0 oznacza sprzedaż bez rabatu';

CREATE TABLE dw.dim_ingredient (
    ingredient_key   smallint PRIMARY KEY,
    ingredient_id    text          NOT NULL UNIQUE,
    ingredient_name  text          NOT NULL,
    ingredient_group text          NOT NULL,
    unit             text          NOT NULL,
    shelf_life_days  integer       NOT NULL,
    is_perishable    boolean       NOT NULL,
    delivery_days    text          NOT NULL,
    pack_size        numeric(10,3) NOT NULL
);
COMMENT ON TABLE dw.dim_ingredient IS 'Surowiec z terminem ważności i dniami dostaw';
COMMENT ON COLUMN dw.dim_ingredient.is_perishable IS 'Surowiec szybko psujący się: termin ważności do 7 dni';

CREATE TABLE dw.dim_weather (
    weather_key         integer PRIMARY KEY,
    city                text         NOT NULL,
    full_date           date         NOT NULL,
    weather_code        smallint     NOT NULL,
    temperature_mean    numeric(5,1) NOT NULL,
    temperature_max     numeric(5,1) NOT NULL,
    temperature_min     numeric(5,1) NOT NULL,
    precipitation_mm    numeric(6,2) NOT NULL,
    sunshine_hours      numeric(5,2) NOT NULL,
    wind_speed_max      numeric(5,1) NOT NULL,
    temperature_group   text         NOT NULL,
    temperature_sort    smallint     NOT NULL,
    precipitation_group text         NOT NULL,
    precipitation_sort  smallint     NOT NULL,
    UNIQUE (city, full_date)
);
COMMENT ON TABLE dw.dim_weather IS 'Rzeczywista pogoda z Open-Meteo, jeden wiersz na dzień i miasto';

CREATE TABLE dw.fact_sales (
    receipt_id      bigint        NOT NULL,
    line_no         smallint      NOT NULL,
    date_key        integer       NOT NULL REFERENCES dw.dim_date,
    time_key        smallint      NOT NULL REFERENCES dw.dim_time,
    location_key    smallint      NOT NULL REFERENCES dw.dim_location,
    product_key     integer       NOT NULL REFERENCES dw.dim_product,
    customer_key    integer       NOT NULL REFERENCES dw.dim_customer,
    employee_key    integer       NOT NULL REFERENCES dw.dim_employee,
    payment_key     smallint      NOT NULL REFERENCES dw.dim_payment,
    channel_key     smallint      NOT NULL REFERENCES dw.dim_channel,
    promotion_key   smallint      NOT NULL REFERENCES dw.dim_promotion,
    weather_key     integer       NOT NULL REFERENCES dw.dim_weather,
    card_token      text,
    quantity        integer       NOT NULL CHECK (quantity > 0),
    unit_price      numeric(10,2) NOT NULL CHECK (unit_price > 0),
    gross_amount    numeric(12,2) NOT NULL,
    discount_amount numeric(12,2) NOT NULL,
    net_amount      numeric(12,2) NOT NULL,
    cost_amount     numeric(12,2) NOT NULL CHECK (cost_amount >= 0),
    margin_amount   numeric(12,2) NOT NULL,
    PRIMARY KEY (receipt_id, line_no),
    CHECK (gross_amount = quantity * unit_price),
    CHECK (discount_amount BETWEEN 0 AND gross_amount),
    CHECK (net_amount = gross_amount - discount_amount),
    CHECK (margin_amount = net_amount - cost_amount)
);
COMMENT ON TABLE dw.fact_sales IS 'Proces: sprzedaż paragonowa. Ziarno: jedna pozycja paragonu';
COMMENT ON COLUMN dw.fact_sales.card_token IS 'Pseudonim karty płatniczej, pusty przy gotówce i BLIK. Pozwala policzyć powroty klientów spoza programu';
COMMENT ON COLUMN dw.fact_sales.gross_amount IS 'Cena razy ilość przed rabatem. Ceny zawierają VAT, podatku nie wydzielono';
COMMENT ON COLUMN dw.fact_sales.net_amount IS 'Wartość po rabacie, czyli utarg';
COMMENT ON COLUMN dw.fact_sales.margin_amount IS 'Utarg minus koszt surowców, bez płac i czynszu';

CREATE TABLE dw.fact_stock_daily (
    date_key       integer       NOT NULL REFERENCES dw.dim_date,
    location_key   smallint      NOT NULL REFERENCES dw.dim_location,
    ingredient_key smallint      NOT NULL REFERENCES dw.dim_ingredient,
    opening_qty    numeric(12,4) NOT NULL CHECK (opening_qty >= 0),
    delivery_qty   numeric(12,4) NOT NULL CHECK (delivery_qty >= 0),
    usage_qty      numeric(12,4) NOT NULL CHECK (usage_qty >= 0),
    waste_qty      numeric(12,4) NOT NULL CHECK (waste_qty >= 0),
    closing_qty    numeric(12,4) NOT NULL CHECK (closing_qty >= 0),
    stockout_flag  smallint      NOT NULL CHECK (stockout_flag IN (0, 1)),
    stockout_time  time,
    delivery_value numeric(12,2) NOT NULL,
    usage_value    numeric(12,2) NOT NULL,
    waste_value    numeric(12,2) NOT NULL,
    PRIMARY KEY (date_key, location_key, ingredient_key),
    CHECK (closing_qty = opening_qty + delivery_qty - usage_qty - waste_qty)
);
COMMENT ON TABLE dw.fact_stock_daily IS 'Proces: dzienne stany surowców. Ziarno: dzień, lokal i surowiec';
COMMENT ON COLUMN dw.fact_stock_daily.closing_qty IS 'Stan końcowy jest miarą póładdytywną: wolno sumować po lokalach, nie wolno po dniach';
COMMENT ON COLUMN dw.fact_stock_daily.stockout_flag IS '1, gdy tego dnia zabrakło surowca dla co najmniej jednego klienta';

CREATE TABLE dw.bridge_recipe (
    product_key    integer       NOT NULL REFERENCES dw.dim_product,
    ingredient_key smallint      NOT NULL REFERENCES dw.dim_ingredient,
    quantity       numeric(10,4) NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (product_key, ingredient_key)
);
COMMENT ON TABLE dw.bridge_recipe IS 'Receptura: ilość surowca na sztukę produktu. Łączy sprzedaż ze zużyciem magazynu';
