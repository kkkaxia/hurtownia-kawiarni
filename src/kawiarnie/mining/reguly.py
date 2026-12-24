"""Reguły asocjacyjne: koszyki z paragonów, Apriori i FP-Growth, wybór zestawów promocyjnych."""

from __future__ import annotations

import logging
import time

import pandas as pd
import psycopg
from mlxtend.frequent_patterns import apriori, association_rules, fpgrowth
from mlxtend.preprocessing import TransactionEncoder

from kawiarnie.mining.dane import COMPANY_ORDER_MIN, query, replace_table

log = logging.getLogger(__name__)
PARTS = ("rano", "popołudnie")
SUPPORT_GRID = (0.05, 0.03, 0.02, 0.01, 0.005)
MIN_SUPPORT = 0.005
MIN_LIFT = 1.2
MIN_CONFIDENCE = 0.05
STORE_TYPES = ("centrum", "kampus", "galeria", "dworzec")
SET_DISCOUNT = 0.10
N_SETS = 6
N_MONTHS = 24
FOOD = ("Pieczywo słodkie", "Śniadania", "Lunch", "Ciasta i desery")

BASKETS_SQL = f"""
SELECT f.receipt_id, t.part_of_day, t.hour, d.year, d.day_name, l.store_type, p.product_name, p.product_id, p.category_name
FROM dw.fact_sales f
JOIN dw.dim_time t USING (time_key) JOIN dw.dim_date d USING (date_key)
JOIN dw.dim_location l USING (location_key) JOIN dw.dim_product p USING (product_key)
WHERE t.part_of_day IN ('rano', 'popołudnie')
  AND f.receipt_id NOT IN (SELECT receipt_id FROM dw.fact_sales WHERE quantity >= {COMPANY_ORDER_MIN})
ORDER BY f.receipt_id, p.product_name
"""


def load_lines(conn: psycopg.Connection) -> pd.DataFrame:
    """Pozycje paragonów z rana i z popołudnia bez zamówień firmowych."""
    return query(conn, BASKETS_SQL)


def encode(lines: pd.DataFrame) -> pd.DataFrame:
    """Zamienia pozycje na tabelę zero-jedynkową: wiersz to paragon, kolumna to produkt."""
    baskets = lines.groupby("receipt_id").product_name.agg(list)
    te = TransactionEncoder()
    return pd.DataFrame(te.fit_transform(baskets), columns=te.columns_, index=baskets.index)


def _itemset_table(frequent: pd.DataFrame) -> dict[frozenset, float]:
    return {s: round(v, 10) for s, v in zip(frequent.itemsets, frequent.support, strict=True)}


def compare_algorithms(basket: pd.DataFrame, min_support: float = MIN_SUPPORT) -> dict[str, float | bool | int]:
    """Porównuje Apriori i FP-Growth: czas i identyczność znalezionych zbiorów."""
    t = time.perf_counter()
    a = apriori(basket, min_support=min_support, use_colnames=True)
    t_a = time.perf_counter() - t
    t = time.perf_counter()
    f = fpgrowth(basket, min_support=min_support, use_colnames=True)
    t_f = time.perf_counter() - t
    return {"apriori_s": t_a, "fpgrowth_s": t_f, "zbiory": len(f), "identyczne": _itemset_table(a) == _itemset_table(f)}


def find_rules(basket: pd.DataFrame, min_support: float = MIN_SUPPORT) -> pd.DataFrame:
    """Szuka reguł jeden do jednego i dłuższych, z lift i confidence powyżej progów."""
    frequent = fpgrowth(basket, min_support=min_support, use_colnames=True)
    if not (frequent.itemsets.map(len) > 1).any():
        return pd.DataFrame(columns=["antecedents", "consequents", "support", "confidence", "lift", "leverage"])
    r = association_rules(frequent, metric="lift", min_threshold=MIN_LIFT)
    return r[r.confidence >= MIN_CONFIDENCE].sort_values("lift", ascending=False, ignore_index=True)


def support_table(basket: pd.DataFrame) -> pd.DataFrame:
    """Pokazuje, ile zbiorów i reguł daje każdy próg support i ilu paragonom odpowiada."""
    rows = []
    for s in SUPPORT_GRID:
        frequent = fpgrowth(basket, min_support=s, use_colnames=True)
        rows.append({"min_support": s, "min_paragonow": int(s * len(basket)), "zbiory": len(frequent),
                     "zbiory_2_plus": int((frequent.itemsets.map(len) > 1).sum()), "reguly": len(find_rules(basket, s))})
    return pd.DataFrame(rows)


def rule_lift(basket: pd.DataFrame, a: frozenset, c: frozenset) -> float:
    """Lift jednej reguły w dowolnym podzbiorze paragonów. Służy do sprawdzenia stabilności."""
    has_a, has_c = basket[list(a)].all(axis=1), basket[list(c)].all(axis=1)
    expected = has_a.mean() * has_c.mean()
    return float((has_a & has_c).mean() / expected) if expected else float("nan")


def rules_with_stability(lines: pd.DataFrame) -> pd.DataFrame:
    """Reguły dla obu pór dnia z liftem policzonym osobno dla lat i typów lokali."""
    frames = []
    for part in PARTS:
        sub = lines[lines.part_of_day == part]
        basket = encode(sub)
        info = sub.drop_duplicates("receipt_id").set_index("receipt_id").loc[basket.index]
        rules = find_rules(basket)
        for col, values in (("year", (2024, 2025)), ("store_type", STORE_TYPES)):
            for v in values:
                part_basket = basket[(info[col] == v).to_numpy()]
                rules[f"lift_{v}"] = [rule_lift(part_basket, a, c) for a, c in zip(rules.antecedents, rules.consequents, strict=True)]
        rules.insert(0, "part_of_day", part)
        rules["receipt_count"] = (rules.support * len(basket)).round().astype(int)
        frames.append(rules)
    out = pd.concat(frames, ignore_index=True)
    checks = [f"lift_{v}" for v in (2024, 2025, *STORE_TYPES)]
    out["is_stable"] = (out[checks] > 1).all(axis=1)
    return out


SET_SQL = """
SELECT p.product_id, p.product_name, p.category_name, p.unit_price, p.unit_cost, p.is_seasonal,
       string_agg(i.ingredient_name, ', ' ORDER BY b.quantity * 1.0 DESC, i.ingredient_name) AS ingredients
FROM dw.dim_product p JOIN dw.bridge_recipe b USING (product_key) JOIN dw.dim_ingredient i USING (ingredient_key)
WHERE p.is_current AND p.product_key > 0
GROUP BY p.product_key
"""


def set_economics(pairs: float, coffee_only: float, coffee, addon, discount: float = SET_DISCOUNT) -> dict[str, float]:
    """Liczy marżę zestawu i liczbę dodatkowych zestawów, przy której rabat się zwraca.

    Rabat dostają też klienci, którzy i tak kupiliby oba produkty. Stratę na nich muszą pokryć klienci,
    którzy do samej kawy dobiorą dodatek.
    """
    price = coffee.unit_price + addon.unit_price
    cost = coffee.unit_cost + addon.unit_cost
    price_set = round(price * (1 - discount), 1)
    margin_coffee = coffee.unit_price - coffee.unit_cost
    gain = price_set - cost - margin_coffee
    lost = pairs * (price - price_set)
    extra = lost / gain if gain > 0 else float("inf")
    return {
        "discount": discount, "price_regular": price, "price_set": price_set, "margin_regular": price - cost,
        "margin_set": price_set - cost, "margin_coffee_only": margin_coffee, "pairs_per_month": pairs,
        "coffee_only_per_month": coffee_only, "extra_sets_needed": extra, "conversion_needed": extra / coffee_only,
    }


def candidate_pairs(rules: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    """Stabilne reguły jeden do jednego: całoroczna kawa -> całoroczny produkt do jedzenia."""
    p = products.set_index("product_name")
    single = rules[(rules.antecedents.map(len) == 1) & (rules.consequents.map(len) == 1) & rules.is_stable].copy()
    single["coffee"], single["addon"] = single.antecedents.map(lambda s: next(iter(s))), single.consequents.map(lambda s: next(iter(s)))
    ok = (single.coffee.map(p.category_name) == "Kawa") & single.addon.map(p.category_name).isin(FOOD)
    ok &= ~single.coffee.map(p.is_seasonal) & ~single.addon.map(p.is_seasonal)
    return single[ok].reset_index(drop=True)


def evaluate_pairs(lines: pd.DataFrame, rules: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    """Liczy próg opłacalności dla każdej pary. Najlepsza para wymaga najmniejszej części klientów, którzy dobiorą dodatek."""
    p = products.set_index("product_name")
    rows = []
    for r in candidate_pairs(rules, products).itertuples():
        b = lines[lines.part_of_day == r.part_of_day]
        with_coffee = b[b.receipt_id.isin(b.receipt_id[b.product_name == r.coffee])]
        pairs = with_coffee.receipt_id[with_coffee.product_name == r.addon].nunique()
        no_food = with_coffee.receipt_id.nunique() - with_coffee.receipt_id[with_coffee.category_name.isin(FOOD)].nunique()
        coffee, addon = p.loc[r.coffee], p.loc[r.addon]
        rows.append({
            "set_name": f"{r.coffee} + {r.addon}", "part_of_day": r.part_of_day,
            "coffee_product_id": coffee.product_id, "addon_product_id": addon.product_id,
            "support": r.support, "confidence": r.confidence, "lift": r.lift,
            **set_economics(pairs / N_MONTHS, no_food / N_MONTHS, coffee, addon),
            "ingredients": f"{coffee.ingredients}; {addon.ingredients}",
        })
    return pd.DataFrame(rows).sort_values(["part_of_day", "conversion_needed"], ascending=[False, True], ignore_index=True)


def choose_sets(pairs: pd.DataFrame) -> pd.DataFrame:
    """Wybiera po trzy pary na porę dnia o najniższym progu opłacalności. Dodatek występuje raz, kawa najwyżej dwa razy."""
    chosen = []
    for part in PARTS:
        addons: list[str] = []
        coffees: list[str] = []
        for r in pairs[pairs.part_of_day == part].to_dict("records"):
            if r["addon_product_id"] in addons or coffees.count(r["coffee_product_id"]) == 2 or len(addons) == N_SETS // len(PARTS):
                continue
            addons.append(r["addon_product_id"])
            coffees.append(r["coffee_product_id"])
            chosen.append({"set_id": len(chosen) + 1, **r})
    return pd.DataFrame(chosen)


def _names(items: frozenset) -> str:
    return ", ".join(sorted(items))


def run(conn: psycopg.Connection) -> dict[str, pd.DataFrame]:
    """Liczy reguły i zestawy oraz zapisuje je w dw.dm_association_rules i dw.dm_promo_sets."""
    lines = load_lines(conn)
    rules = rules_with_stability(lines)
    pairs = evaluate_pairs(lines, rules, query(conn, SET_SQL))
    sets = choose_sets(pairs)
    out = rules.assign(antecedent=rules.antecedents.map(_names), consequent=rules.consequents.map(_names))
    out = out.sort_values(["part_of_day", "lift", "antecedent"], ascending=[False, False, True], ignore_index=True)
    out.insert(0, "rule_id", range(1, len(out) + 1))
    columns = ["rule_id", "part_of_day", "antecedent", "consequent", "receipt_count", "support", "confidence", "lift", "leverage",
               "lift_2024", "lift_2025", *[f"lift_{t}" for t in STORE_TYPES], "is_stable"]
    replace_table(conn, "dm_association_rules", out[columns])
    replace_table(conn, "dm_promo_sets", sets)
    log.info("Reguły: %d reguł, w tym %d stabilnych, %d zestawów", len(out), out.is_stable.sum(), len(sets))
    return {"lines": lines, "rules": rules, "pairs": pairs, "sets": sets}
