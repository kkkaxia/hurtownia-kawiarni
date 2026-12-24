"""Lista liczb używanych w dokumentacji i na slajdach. Każda ma własne zapytanie, więc można ją sprawdzić w bazie."""

from __future__ import annotations

M = "SELECT {c} FROM dw.dm_model_metrics WHERE dataset = '{d}' AND store_type = '{t}' AND {w}"
N = "SELECT numeric_value{f} FROM dw.dm_analysis_notes WHERE note_name = '{n}'"
Q = "SELECT sum({c}) FROM staging.etl_quality_report"
SEL, LIN, LAST, MEAN = "is_selected", "model_name = 'Regresja liniowa'", "model_name = 'Ten sam dzień tydzień wcześniej'", "model_name = 'Średnia z 4 tygodni'"
SIM = """SELECT 100 * (sum({c}) FILTER (WHERE policy = 'według prognozy') / sum({c}) FILTER (WHERE policy = 'obecny sposób') - 1) FROM dw.dm_order_simulation"""
SUM = "SELECT sum({c}) FROM dw.dm_order_simulation WHERE policy = '{p}'"
TRADE = "SELECT 100 * {c} FROM dw.dm_order_tradeoff WHERE policy = '{p}' AND margin = {m}"
RULE = "SELECT {c} FROM dw.dm_association_rules WHERE part_of_day = '{t}' AND antecedent = '{a}' AND consequent = '{b}'"
CAPPUCCINO = "FROM dw.dim_product WHERE product_name = 'Cappuccino' AND"
DAILY = "(SELECT date_key, location_key, sum(net_amount) AS revenue FROM dw.fact_sales GROUP BY 1, 2) x"

DAY = ("SELECT avg(revenue) FROM (SELECT f.date_key, f.location_key, sum(f.net_amount) AS revenue FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key) "
       "JOIN dw.dim_location l USING (location_key) WHERE l.store_type = '{t}' AND d.day_of_week = {d} GROUP BY 1, 2) x")


def _rule(prefix: str, part: str, a: str, b: str) -> list[tuple]:
    q = lambda c: RULE.format(c=c, t=part, a=a, b=b)  # noqa: E731
    return [(f"{prefix}Support", 2, "%", q("100 * support")), (f"{prefix}Confidence", 1, "%", q("100 * confidence")),
            (f"{prefix}Lift", 2, "", q("lift")), (f"{prefix}Paragony", 0, "", q("receipt_count"))]


# nazwa makra, miejsca po przecinku, dopisek, zapytanie
NUMBERS: list[tuple[str, int, str, str]] = [
    ("Paragony", 0, "", "SELECT count(DISTINCT receipt_id) FROM dw.fact_sales"),
    ("Pozycje", 0, "", "SELECT count(*) FROM dw.fact_sales"),
    ("PozycjeNaParagon", 2, "", "SELECT count(*)::numeric / count(DISTINCT receipt_id) FROM dw.fact_sales"),
    ("WierszeMagazynu", 0, "", "SELECT count(*) FROM dw.fact_stock_daily"),
    ("Lokale", 0, "", "SELECT count(*) FROM dw.dim_location WHERE location_key > 0"),
    ("Miasta", 0, "", "SELECT count(DISTINCT city) FROM dw.dim_location WHERE location_key > 0"),
    ("Produkty", 0, "", "SELECT count(DISTINCT product_id) FROM dw.dim_product WHERE product_key > 0"),
    ("WersjeProduktow", 0, "", "SELECT count(*) FROM dw.dim_product WHERE product_key > 0"),
    ("Surowce", 0, "", "SELECT count(*) FROM dw.dim_ingredient WHERE ingredient_key > 0"),
    ("SurowceSzybkoPsujace", 0, "", "SELECT count(*) FROM dw.dim_ingredient WHERE ingredient_key > 0 AND is_perishable"),
    ("Czlonkowie", 0, "", "SELECT count(DISTINCT customer_id) FROM dw.dim_customer WHERE customer_key > 0"),
    ("WersjeKlientow", 0, "", "SELECT count(*) FROM dw.dim_customer WHERE customer_key > 0"),
    ("DniPogody", 0, "", "SELECT count(DISTINCT full_date) FROM dw.dim_weather WHERE weather_key > 0"),
    ("WierszePogody", 0, "", "SELECT count(*) FROM dw.dim_weather WHERE weather_key > 0"),
    ("Utarg", 0, " zł", "SELECT sum(net_amount) FROM dw.fact_sales"),
    ("UtargMln", 2, " mln", "SELECT sum(net_amount) / 1000000 FROM dw.fact_sales"),
    ("Marza", 0, " zł", "SELECT sum(margin_amount) FROM dw.fact_sales"),
    ("MarzaMln", 2, " mln", "SELECT sum(margin_amount) / 1000000 FROM dw.fact_sales"),
    ("MarzaProc", 1, "%", "SELECT 100 * sum(margin_amount) / sum(net_amount) FROM dw.fact_sales"),
    ("SredniParagon", 2, " zł", "SELECT sum(net_amount) / count(DISTINCT receipt_id) FROM dw.fact_sales"),
    ("SredniUtargDnia", 0, " zł", f"SELECT avg(revenue) FROM {DAILY}"),
    ("WzrostUtargu", 1, "%", "SELECT 100 * (sum(net_amount) FILTER (WHERE d.year = 2025) / sum(net_amount) FILTER (WHERE d.year = 2024) - 1) FROM dw.fact_sales JOIN dw.dim_date d USING (date_key)"),
    ("UdzialCzlonkow", 1, "%", "SELECT 100.0 * count(DISTINCT receipt_id) FILTER (WHERE customer_key > 0) / count(DISTINCT receipt_id) FROM dw.fact_sales"),
    ("StratyProc", 1, "%", "SELECT 100 * sum(waste_value) / sum(delivery_value) FROM dw.fact_stock_daily JOIN dw.dim_ingredient USING (ingredient_key) WHERE is_perishable"),
    ("BrakiProc", 1, "%", "SELECT 100 * avg(stockout_flag) FROM dw.fact_stock_daily"),
    ("BledyRazem", 0, "", Q.format(c="rows_before")),
    ("BledyPoprawione", 0, "", Q.format(c="rows_fixed")),
    ("BledyOdrzucone", 0, "", Q.format(c="rows_rejected")),
    ("BledyPo", 0, "", Q.format(c="rows_after")),
    ("RegulyJakosci", 0, "", "SELECT count(DISTINCT rule_code) FROM staging.etl_quality_report"),
    ("KoszykiRano", 0, "", N.format(f="", n="baskets_morning")),
    ("KoszykiPopoludnie", 0, "", N.format(f="", n="baskets_afternoon")),
    ("ProgSupport", 1, "%", N.format(f=" * 100", n="min_support")),
    ("ZbioryRano", 0, "", N.format(f="", n="itemsets_morning")),
    ("ZbioryPopoludnie", 0, "", N.format(f="", n="itemsets_afternoon")),
    ("RegulyRazem", 0, "", "SELECT count(*) FROM dw.dm_association_rules"),
    ("RegulyRano", 0, "", "SELECT count(*) FROM dw.dm_association_rules WHERE part_of_day = 'rano'"),
    ("RegulyPopoludnie", 0, "", "SELECT count(*) FROM dw.dm_association_rules WHERE part_of_day = 'popołudnie'"),
    ("RegulyStabilne", 0, "", "SELECT count(*) FROM dw.dm_association_rules WHERE is_stable"),
    *_rule("RegulaRano", "rano", "Cappuccino", "Croissant maślany"),
    *_rule("RegulaPopoludnie", "popołudnie", "Gorąca czekolada", "Sernik"),
    ("Zestawy", 0, "", "SELECT count(*) FROM dw.dm_promo_sets"),
    ("KonwersjaMinRano", 1, "%", "SELECT 100 * min(conversion_needed) FROM dw.dm_promo_sets WHERE part_of_day = 'rano'"),
    ("KonwersjaMaxRano", 1, "%", "SELECT 100 * max(conversion_needed) FROM dw.dm_promo_sets WHERE part_of_day = 'rano'"),
    ("KonwersjaMinPopoludnie", 1, "%", "SELECT 100 * min(conversion_needed) FROM dw.dm_promo_sets WHERE part_of_day = 'popołudnie'"),
    ("KonwersjaMaxPopoludnie", 1, "%", "SELECT 100 * max(conversion_needed) FROM dw.dm_promo_sets WHERE part_of_day = 'popołudnie'"),
    ("KonwersjaNajczestszej", 1, "%", N.format(f=" * 100", n="popular_pair_conversion")),
    ("WierszeUczace", 0, "", N.format(f="", n="train_rows")),
    ("WierszeTestowe", 0, "", N.format(f="", n="test_rows")),
    ("MaeWalidacja", 0, " zł", M.format(c="mae", d="walidacja", t="wszystkie", w=SEL)),
    ("MaeWalidacjaLiniowa", 0, " zł", M.format(c="mae", d="walidacja", t="wszystkie", w=LIN)),
    ("MaeWalidacjaSrednia", 0, " zł", M.format(c="mae", d="walidacja", t="wszystkie", w=MEAN)),
    ("MaeWalidacjaTydzien", 0, " zł", M.format(c="mae", d="walidacja", t="wszystkie", w=LAST)),
    ("MaeTest", 0, " zł", M.format(c="mae", d="test", t="wszystkie", w=SEL)),
    ("MaeTestLiniowa", 0, " zł", M.format(c="mae", d="test", t="wszystkie", w=LIN)),
    ("MaeTestSrednia", 0, " zł", M.format(c="mae", d="test", t="wszystkie", w=MEAN)),
    ("MaeTestTydzien", 0, " zł", M.format(c="mae", d="test", t="wszystkie", w=LAST)),
    ("RmseTest", 0, " zł", M.format(c="rmse", d="test", t="wszystkie", w=SEL)),
    ("RkwadratTest", 2, "", M.format(c="r2", d="test", t="wszystkie", w=SEL)),
    ("MapeTest", 1, "%", M.format(c="100 * mape", d="test", t="wszystkie", w=SEL)),
    *[(f"Mape{t.capitalize()}", 1, "%", M.format(c="100 * mape", d="test", t=t, w=SEL)) for t in ("centrum", "kampus", "galeria", "dworzec")],
    ("PoprawaMae", 1, "%", "SELECT 100 * (1 - (SELECT mae FROM dw.dm_model_metrics WHERE dataset = 'test' AND store_type = 'wszystkie' AND is_selected) / mae) "
                           "FROM dw.dm_model_metrics WHERE dataset = 'test' AND store_type = 'wszystkie' AND model_name = 'Średnia z 4 tygodni'"),
    ("MaeBladPogody", 1, " zł", N.format(f="", n="mae_weather_error")),
    ("MaeTestDokladnie", 1, " zł", M.format(c="mae", d="test", t="wszystkie", w=SEL)),
    ("SymulatorZgodnosc", 1, "%", N.format(f=" * 100", n="simulator_match")),
    ("StratyObecne", 0, " zł", SUM.format(c="waste_value", p="obecny sposób")),
    ("StratyPrognoza", 0, " zł", SUM.format(c="waste_value", p="według prognozy")),
    ("BrakiObecne", 0, " zł", SUM.format(c="shortage_value", p="obecny sposób")),
    ("BrakiPrognoza", 0, " zł", SUM.format(c="shortage_value", p="według prognozy")),
    ("StratyZmiana", 1, "%", SIM.format(c="waste_value")),
    ("BrakiZmiana", 1, "%", SIM.format(c="shortage_value")),
    *[(f"{n}{k}{lab}", 1, "%", TRADE.format(c=c, p=p, m=m)) for n, c in (("Straty", "waste_share"), ("Braki", "shortage_share"))
      for k, p in (("Obecny", "obecny sposób"), ("Prognoza", "według prognozy")) for lab, m in (("Dwanascie", 0.12), ("Osiemnascie", 0.18))],
    ("ZamowieniaFirmowe", 0, "", "SELECT count(*) FROM staging.stg_events WHERE event_type = 'zamówienie firmowe'"),
    ("ZamowieniaFirmoweMin", 0, "", "SELECT min(quantity) FROM staging.stg_events WHERE event_type = 'zamówienie firmowe'"),
    ("ZamowieniaFirmoweMax", 0, "", "SELECT max(quantity) FROM staging.stg_events WHERE event_type = 'zamówienie firmowe'"),
    ("Zdarzenia", 0, "", "SELECT count(*) FROM staging.stg_events"),
    ("OdrzuconeWiersze", 0, "", "SELECT count(*) FROM staging.rejected_records"),
    ("GaleriaSobota", 0, " zł", DAY.format(t="galeria", d=6)), ("GaleriaNiedziela", 0, " zł", DAY.format(t="galeria", d=7)),
    ("KampusSroda", 0, " zł", DAY.format(t="kampus", d=3)), ("KampusNiedziela", 0, " zł", DAY.format(t="kampus", d=7)),
    ("Promocje", 0, "", "SELECT count(*) FROM dw.dim_promotion WHERE promotion_type = 'rabat na kategorię'"),
    ("NajmniejParagonow", 0, "", "SELECT min(receipt_count) FROM dw.dm_association_rules"),
    ("NajwyzszyLift", 2, "", "SELECT max(lift) FROM dw.dm_association_rules"),
    ("Rekomendacje", 0, "", "SELECT count(*) FROM dw.dm_recommendations"),
    ("RekomendacjeZamowienie", 0, "", "SELECT count(*) FROM dw.dm_recommendations WHERE order_advice <> 'obecny zapas wystarcza'"),
    ("ScenariuszNajlepszy", 2, " zł", "SELECT max(scenario_margin_per_month) FROM dw.dm_recommendations"),
    ("ScenariuszRazem", 0, " zł", "SELECT sum(scenario_margin_per_month) FROM dw.dm_recommendations"),
    ("ScenariuszUdzial", 2, "%", "SELECT 100 * (SELECT sum(scenario_margin_per_month) FROM dw.dm_recommendations) / (sum(net_amount) / 24) FROM dw.fact_sales"),
    ("RegulyPary", 0, "", "SELECT count(DISTINCT (part_of_day, least(antecedent, consequent), greatest(antecedent, consequent))) FROM dw.dm_association_rules"),
    ("DostawyZmiana", 1, "%", SIM.format(c="delivery_value")),
    ("PrognozaWobecSredniej", 1, "%", "SELECT 100 * (sum(forecast_revenue) / sum(baseline_revenue) - 1) FROM dw.dm_revenue_forecast"),
    ("MaeGaleriaLas", 0, " zł", M.format(c="mae", d="test", t="galeria", w=SEL)), ("MaeGaleriaLiniowa", 0, " zł", M.format(c="mae", d="test", t="galeria", w=LIN)),
    # Dwie wersje produktu na slajdzie o SCD typu 2.
    ("ScdKluczStary", 0, "", f"SELECT product_key {CAPPUCCINO} NOT is_current"),
    ("ScdCenaStara", 2, " zł", f"SELECT unit_price {CAPPUCCINO} NOT is_current"),
    ("ScdOdStara", 0, "", f"SELECT valid_from::text {CAPPUCCINO} NOT is_current"),
    ("ScdDoStara", 0, "", f"SELECT valid_to::text {CAPPUCCINO} NOT is_current"),
    ("ScdKluczNowy", 0, "", f"SELECT product_key {CAPPUCCINO} is_current"),
    ("ScdCenaNowa", 2, " zł", f"SELECT unit_price {CAPPUCCINO} is_current"),
    ("ScdOdNowa", 0, "", f"SELECT valid_from::text {CAPPUCCINO} is_current"),
    # Uwagi z notebooków: model zaniża utarg, a najsłabszy zestaw traci w scenariuszu 10%.
    ("ModelZanizenie", 0, " zł", "SELECT avg(actual_revenue - forecast_revenue) FROM dw.dm_revenue_forecast"),
    ("ModelZanizenieGaleria", 0, " zł", "SELECT avg(actual_revenue - forecast_revenue) FROM dw.dm_revenue_forecast JOIN dw.dim_location USING (location_key) JOIN dw.dim_date USING (date_key) "
     "WHERE store_type = 'galeria' AND month = 12"),
    ("StrataSzarlotka", 0, " zł", "SELECT pairs_per_month * (margin_regular - margin_set) - 0.10 * coffee_only_per_month * (margin_set - margin_coffee_only) "
     "FROM dw.dm_promo_sets WHERE set_name LIKE '%%Szarlotka'"),
]
