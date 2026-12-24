"""Analizy data mining: reguły asocjacyjne, regresja i analiza przekrojowa."""

from __future__ import annotations

import logging

import pandas as pd

from kawiarnie.config import connect

log = logging.getLogger(__name__)


def collect_notes(rules: dict, regression: dict, orders: dict) -> pd.DataFrame:
    """Zbiera wyniki pośrednie, których nie ma w innych tabelach, żeby dokumentacja brała je z bazy."""
    from kawiarnie.mining.reguly import MIN_SUPPORT, PARTS, compare_algorithms, encode, support_table

    rows: list[tuple] = [("min_support", MIN_SUPPORT, None, "Wybrany próg support")]
    for part, name in zip(PARTS, ("morning", "afternoon"), strict=True):
        basket = encode(rules["lines"][rules["lines"].part_of_day == part])
        check = compare_algorithms(basket)
        rows += [
            (f"baskets_{name}", len(basket), None, f"Liczba koszyków, {part}"),
            (f"itemsets_{name}", check["zbiory"], None, f"Częste zbiory przy wybranym progu, {part}"),
            (f"algorithms_agree_{name}", int(check["identyczne"]), None, f"1, gdy Apriori i FP-Growth dały te same zbiory, {part}"),
        ]
        rows += [(f"rules_{name}_{r.min_support}", r.reguly, None, f"Liczba reguł przy progu support {r.min_support}, {part}")
                 for r in support_table(basket).itertuples()]
    popular = rules["pairs"].nlargest(1, "support").iloc[0]
    params = ", ".join(f"{k}={v}" for k, v in regression["cv"].iloc[0].params.items())
    rows += [
        ("popular_pair_conversion", popular.conversion_needed, popular.set_name, "Najczęstsza para kawy z jedzeniem i próg opłacalności rabatu"),
        ("best_params", None, params, "Parametry wybranego modelu"),
        ("train_rows", len(regression["train"]), None, "Wiersze części uczącej"),
        ("test_rows", len(regression["test"]), None, "Wiersze części testowej"),
        ("mae_weather_error", regression["weather"]["mae_z_bledem_pogody"], None, "MAE na teście przy błędzie prognozy temperatury 2 stopnie"),
        ("simulator_match", orders["check"]["zgodne"], None, "Udział zapisów magazynu odtworzonych przez symulator"),
        ("restored_demand_ratio", orders["demand_restored"], None, "Popyt odtworzony do zużycia zapisanego w dni z brakiem"),
    ]
    return pd.DataFrame(rows, columns=["note_name", "numeric_value", "text_value", "description"])


def run_all() -> dict:
    """Liczy wszystkie analizy i zapisuje wyniki w tabelach dw.dm_*."""
    from kawiarnie.mining import przekroj, regresja, reguly
    from kawiarnie.mining.dane import replace_table

    with connect() as conn:
        rules = reguly.run(conn)
        regression = regresja.run(conn)
        orders = przekroj.order_simulation(conn, regression, regresja.FEATURES)
        log.info("Symulator odtwarza %.1f%% zapisów magazynu z okresu testowego", 100 * orders["check"]["zgodne"])
        advice = przekroj.recommendations(conn, rules)
        replace_table(conn, "dm_promotion_effect", przekroj.promotions_vs_stock(conn))
        replace_table(conn, "dm_analysis_notes", collect_notes(rules, regression, orders))
    return {"rules": rules, "regression": regression, "orders": orders, "recommendations": advice}
