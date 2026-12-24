-- Tabele z wynikami analiz data mining. Wypełnia je krok: python -m kawiarnie analizy.
CREATE TABLE dw.dm_association_rules (
    rule_id         integer PRIMARY KEY,
    part_of_day     text         NOT NULL,
    antecedent      text         NOT NULL,
    consequent      text         NOT NULL,
    receipt_count   integer      NOT NULL,
    support         numeric(8,5) NOT NULL,
    confidence      numeric(8,5) NOT NULL,
    lift            numeric(8,4) NOT NULL,
    leverage        numeric(9,6) NOT NULL,
    lift_2024       numeric(8,4),
    lift_2025       numeric(8,4),
    lift_centrum    numeric(8,4),
    lift_kampus     numeric(8,4),
    lift_galeria    numeric(8,4),
    lift_dworzec    numeric(8,4),
    is_stable       boolean      NOT NULL
);
COMMENT ON TABLE dw.dm_association_rules IS 'Reguły asocjacyjne z FP-Growth, osobno rano i po południu. Koszykiem jest paragon';
COMMENT ON COLUMN dw.dm_association_rules.is_stable IS 'Lift powyżej 1 w obu latach i w każdym typie lokalu';

CREATE TABLE dw.dm_promo_sets (
    set_id              smallint PRIMARY KEY,
    set_name            text          NOT NULL,
    part_of_day         text          NOT NULL,
    coffee_product_id   text          NOT NULL,
    addon_product_id    text          NOT NULL,
    support             numeric(8,5)  NOT NULL,
    confidence          numeric(8,5)  NOT NULL,
    lift                numeric(8,4)  NOT NULL,
    discount            numeric(4,2)  NOT NULL,
    price_regular       numeric(10,2) NOT NULL,
    price_set           numeric(10,2) NOT NULL,
    margin_regular      numeric(10,2) NOT NULL,
    margin_set          numeric(10,2) NOT NULL,
    margin_coffee_only  numeric(10,2) NOT NULL,
    pairs_per_month     numeric(10,1) NOT NULL,
    coffee_only_per_month numeric(10,1) NOT NULL,
    extra_sets_needed   numeric(10,1) NOT NULL,
    conversion_needed   numeric(8,5)  NOT NULL,
    ingredients         text          NOT NULL
);
COMMENT ON TABLE dw.dm_promo_sets IS 'Zestawy kawa i dodatek wybrane na podstawie reguł, razem z progiem opłacalności rabatu';
COMMENT ON COLUMN dw.dm_promo_sets.conversion_needed IS 'Jaka część klientów kupujących samą kawę musi dobrać dodatek, żeby rabat się zwrócił';

CREATE TABLE dw.dm_model_metrics (
    model_name  text          NOT NULL,
    dataset     text          NOT NULL,
    store_type  text          NOT NULL,
    mae         numeric(10,2) NOT NULL,
    rmse        numeric(10,2) NOT NULL,
    r2          numeric(8,4)  NOT NULL,
    mape        numeric(8,4)  NOT NULL,
    is_selected boolean       NOT NULL,
    PRIMARY KEY (model_name, dataset, store_type)
);
COMMENT ON TABLE dw.dm_model_metrics IS 'Błędy modeli prognozy dziennego utargu na walidacji i na okresie testowym';

CREATE TABLE dw.dm_revenue_forecast (
    date_key        integer       NOT NULL REFERENCES dw.dim_date,
    location_key    smallint      NOT NULL REFERENCES dw.dim_location,
    actual_revenue  numeric(12,2) NOT NULL,
    forecast_revenue numeric(12,2) NOT NULL,
    baseline_revenue numeric(12,2) NOT NULL,
    PRIMARY KEY (date_key, location_key)
);
COMMENT ON TABLE dw.dm_revenue_forecast IS 'Prognoza dziennego utargu wybranym modelem w okresie testowym 1.10-31.12.2025';
COMMENT ON COLUMN dw.dm_revenue_forecast.baseline_revenue IS 'Średnia z czterech poprzednich takich samych dni tygodnia';

CREATE TABLE dw.dm_feature_importance (
    feature         text          PRIMARY KEY,
    feature_label   text          NOT NULL,
    importance      numeric(10,3) NOT NULL,
    importance_std  numeric(10,3) NOT NULL
);
COMMENT ON TABLE dw.dm_feature_importance IS 'Ważność permutacyjna: o ile złotych rośnie MAE po wymieszaniu wartości cechy';

CREATE TABLE dw.dm_order_simulation (
    date_key       integer       NOT NULL REFERENCES dw.dim_date,
    location_key   smallint      NOT NULL REFERENCES dw.dim_location,
    ingredient_key smallint      NOT NULL REFERENCES dw.dim_ingredient,
    policy         text          NOT NULL,
    demand_qty     numeric(12,4) NOT NULL,
    delivery_qty   numeric(12,4) NOT NULL,
    usage_qty      numeric(12,4) NOT NULL,
    waste_qty      numeric(12,4) NOT NULL,
    shortage_qty   numeric(12,4) NOT NULL,
    stockout_flag  smallint      NOT NULL,
    delivery_value numeric(12,2) NOT NULL,
    waste_value    numeric(12,2) NOT NULL,
    shortage_value numeric(12,2) NOT NULL,
    PRIMARY KEY (date_key, location_key, ingredient_key, policy)
);
COMMENT ON TABLE dw.dm_order_simulation IS 'Symulacja zamówień surowców szybko psujących się: obecny sposób i zamówienie według prognozy przy tym samym popycie';

CREATE TABLE dw.dm_analysis_notes (
    note_name     text PRIMARY KEY,
    numeric_value numeric,
    text_value    text,
    description   text NOT NULL
);
COMMENT ON TABLE dw.dm_analysis_notes IS 'Pojedyncze wyniki pośrednie analiz, które trafiają do dokumentacji';

CREATE TABLE dw.dm_order_tradeoff (
    policy             text          NOT NULL,
    margin             numeric(4,2)  NOT NULL,
    delivery_value     numeric(12,2) NOT NULL,
    waste_value        numeric(12,2) NOT NULL,
    waste_share        numeric(8,5)  NOT NULL,
    shortage_value     numeric(12,2) NOT NULL,
    shortage_share     numeric(8,5)  NOT NULL,
    stockout_day_share numeric(8,5)  NOT NULL,
    PRIMARY KEY (policy, margin)
);
COMMENT ON TABLE dw.dm_order_tradeoff IS 'Straty i braki dla obu sposobów zamawiania przy różnym zapasie bezpieczeństwa (margin)';

CREATE TABLE dw.dm_recommendations (
    recommendation_id smallint PRIMARY KEY,
    set_id           smallint      NOT NULL REFERENCES dw.dm_promo_sets,
    store_type       text          NOT NULL,
    part_of_day      text          NOT NULL,
    best_hours       text          NOT NULL,
    best_days        text          NOT NULL,
    lift             numeric(8,4)  NOT NULL,
    coffee_only_per_month numeric(10,1) NOT NULL,
    stockout_share   numeric(8,5)  NOT NULL,
    waste_share      numeric(8,5)  NOT NULL,
    scenario_margin_per_month numeric(12,2) NOT NULL,
    order_advice     text          NOT NULL
);
COMMENT ON TABLE dw.dm_recommendations IS 'Gdzie i kiedy wprowadzić zestaw oraz które surowce zamawiać z większym zapasem';

CREATE TABLE dw.dm_promotion_effect (
    ingredient_scope   text         NOT NULL,
    phase              text         NOT NULL,
    usage_change_pct   numeric(6,1) NOT NULL,
    waste_pct_before   numeric(6,1) NOT NULL,
    waste_pct          numeric(6,1) NOT NULL,
    stockout_pct_before numeric(6,1) NOT NULL,
    stockout_pct       numeric(6,1) NOT NULL,
    PRIMARY KEY (ingredient_scope, phase)
);
COMMENT ON TABLE dw.dm_promotion_effect IS 'Wynik zapytania OLAP 10 dla raportu: surowce przed promocją, w jej trakcie i 7 dni po niej';
