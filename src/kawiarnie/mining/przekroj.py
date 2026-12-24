"""Analiza przekrojowa: promocje i magazyn, zamówienia według prognozy oraz rekomendacje zestawów."""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
import psycopg

from kawiarnie.config import SQL, TEST_FROM
from kawiarnie.magazyn import (
    SAFETY_MARGIN,
    SCALE,
    Batches,
    cover_days,
    order_quantity,
    parse_delivery_days,
    weekday_mean,
)
from kawiarnie.mining.dane import COMPANY_ORDER_MIN, query, replace_table
from kawiarnie.mining.reguly import FOOD, N_MONTHS

log = logging.getLogger(__name__)
CURRENT, FORECAST = "obecny sposób", "według prognozy"
WARM_UP_FROM = pd.Timestamp("2025-08-25")
MARGINS = (0.0, 0.06, 0.12, 0.18, 0.24, 0.30)
MIN_SHARE_BEFORE_STOCKOUT = 0.15
SCENARIO_CONVERSION = 0.10   # założenie scenariusza: co dziesiąty klient z samą kawą dobiera dodatek
HIGH_STOCKOUT = 0.05
TYPES_PER_SET = 2
MIN_SCENARIO_MARGIN = 5.0     # poniżej 5 zł miesięcznie zestawu nie warto wprowadzać
CALM_LIMIT = 1.10             # dzień bez szczytu: prognoza najwyżej 10% ponad medianę dni tygodnia dla typu lokalu


def promotions_vs_stock(conn: psycopg.Connection) -> pd.DataFrame:
    """Część A: zużycie, straty i braki w czasie promocji i 7 dni po niej. Liczy to zapytanie OLAP nr 10."""
    return query(conn, (SQL / "olap" / "10_promocje_i_magazyn.sql").read_text(encoding="utf-8"))


STOCK_SQL = """
SELECT d.full_date, d.day_of_week - 1 AS weekday, l.location_key, l.store_type, i.ingredient_key, i.shelf_life_days, i.delivery_days,
       i.pack_size, s.opening_qty, s.delivery_qty, s.usage_qty, s.waste_qty, s.stockout_flag,
       extract(hour FROM s.stockout_time)::int AS stockout_hour, coalesce(c.company_qty, 0) AS company_qty,
       (o.location_key IS NOT NULL) AS is_open, (s.delivery_value / nullif(s.delivery_qty, 0)) AS delivery_cost
FROM dw.fact_stock_daily s
JOIN dw.dim_date d USING (date_key) JOIN dw.dim_location l USING (location_key) JOIN dw.dim_ingredient i USING (ingredient_key)
LEFT JOIN (SELECT DISTINCT date_key, location_key FROM dw.fact_sales) o USING (date_key, location_key)
LEFT JOIN (
    SELECT f.date_key, f.location_key, b.ingredient_key, sum(f.quantity * b.quantity) AS company_qty
    FROM dw.fact_sales f JOIN dw.bridge_recipe b USING (product_key) WHERE f.quantity >= %s GROUP BY 1, 2, 3
) c USING (date_key, location_key, ingredient_key)
WHERE i.is_perishable AND d.full_date >= DATE '2025-07-01'
ORDER BY l.location_key, i.ingredient_key, d.full_date
"""

PROFILE_SQL = """
SELECT l.store_type, b.ingredient_key, t.hour, sum(f.quantity * b.quantity) AS qty
FROM dw.fact_sales f JOIN dw.dim_location l USING (location_key) JOIN dw.dim_time t USING (time_key)
JOIN dw.dim_date d USING (date_key) JOIN dw.bridge_recipe b USING (product_key)
WHERE d.full_date < %s AND f.quantity < %s
GROUP BY 1, 2, 3
"""


def load_stock(conn: psycopg.Connection) -> pd.DataFrame:
    """Stan surowców szybko psujących się od lipca 2025 r. wraz z odtworzonym popytem w dni z brakiem."""
    s = query(conn, STOCK_SQL, (COMPANY_ORDER_MIN,))
    s["full_date"] = pd.to_datetime(s.full_date)
    s["regular_qty"] = s.usage_qty - s.company_qty
    profile = query(conn, PROFILE_SQL, (TEST_FROM, COMPANY_ORDER_MIN)).pivot_table(
        index=["store_type", "ingredient_key"], columns="hour", values="qty", fill_value=0.0)
    before = profile.div(profile.sum(axis=1), axis=0).cumsum(axis=1).shift(axis=1).fillna(0.0)
    # Jaka część dziennego zużycia przypada zwykle przed godziną, w której zabrakło surowca.
    share = pd.Series(1.0, index=s.index)
    out = s.stockout_flag == 1
    share[out] = [before.at[(r.store_type, r.ingredient_key), int(r.stockout_hour)] if int(r.stockout_hour) in before.columns else 1.0
                  for r in s[out].itertuples()]
    s["demand_qty"] = s.regular_qty / share.clip(lower=MIN_SHARE_BEFORE_STOCKOUT)
    return s


def simulate(s: pd.DataFrame, demand_column: str, factor: pd.Series | None = None, margin: float = SAFETY_MARGIN) -> pd.DataFrame:
    """Symuluje zamówienia dzień po dniu dla każdego lokalu i surowca.

    Oczekiwane zużycie to średnia z czterech takich samych dni tygodnia. Gdy podano factor, każdy dzień jest mnożony
    przez stosunek prognozy utargu do średniego utargu z tych samych czterech dni.
    """
    rows = []
    for (loc, ing), g in s.groupby(["location_key", "ingredient_key"], sort=False):
        g = g.reset_index(drop=True)
        first = g.iloc[0]
        schedule, pack = parse_delivery_days(first.delivery_days), round(first.pack_size * SCALE)
        weekdays = g.weekday.to_numpy()
        demand = (g[demand_column] * SCALE).round().astype(int).to_numpy()
        company = (g.company_qty * SCALE).round().astype(int).to_numpy()
        f = np.ones(len(g)) if factor is None else factor.reindex(pd.MultiIndex.from_product([[loc], g.full_date])).fillna(1.0).to_numpy()
        start = int((g.full_date == WARM_UP_FROM).to_numpy().argmax())
        dates, is_open = g.full_date.to_numpy(), g.is_open.to_numpy()
        regular = (g.regular_qty * SCALE).round().astype(int).to_numpy()
        history = [(int(weekdays[k]), int(regular[k])) for k in range(start) if is_open[k]]
        batches, pending = Batches(int(first.shelf_life_days)), False
        batches.deliver(round(g.opening_qty[start] * SCALE), start)
        for k in range(start, len(g)):
            opening, delivery, used, short = batches.total, 0, 0, 0
            if is_open[k]:
                if int(weekdays[k]) in schedule or pending:
                    expected = sum(weekday_mean(history, int(weekdays[x])) * f[x] for x in cover_days(k, weekdays, schedule))
                    delivery = order_quantity(expected, opening, pack, 0.0, int(first.shelf_life_days), margin)
                    batches.deliver(delivery, k)
                    pending = False
                batches.deliver(int(company[k]), k)
                used = min(int(demand[k]), batches.total - int(company[k]))
                short = int(demand[k]) - used
                batches.use(used + int(company[k]))
                history.append((int(weekdays[k]), used))
            else:
                pending = True
            waste = batches.expire(k)
            rows.append((dates[k], loc, ing, demand[k], delivery + company[k], used + company[k], waste, short))
    out = pd.DataFrame(rows, columns=["full_date", "location_key", "ingredient_key", "demand_qty", "delivery_qty", "usage_qty", "waste_qty", "shortage_qty"])
    quantities = ["demand_qty", "delivery_qty", "usage_qty", "waste_qty", "shortage_qty"]
    out[quantities] = out[quantities] / SCALE
    out["stockout_flag"] = (out.shortage_qty > 0).astype(int)
    return out[out.full_date >= pd.Timestamp(TEST_FROM)].reset_index(drop=True)


def reproduction_check(s: pd.DataFrame) -> dict[str, float]:
    """Sprawdza, czy symulator z zapisanym zużyciem odtwarza rzeczywiste dostawy i straty z okresu testowego."""
    sim = simulate(s, "regular_qty")
    real = s[s.full_date >= pd.Timestamp(TEST_FROM)][["full_date", "location_key", "ingredient_key", "delivery_qty", "waste_qty"]]
    m = sim.merge(real, on=["full_date", "location_key", "ingredient_key"], suffixes=("", "_real"))
    same = ((m.delivery_qty - m.delivery_qty_real).abs() < 0.001) & ((m.waste_qty - m.waste_qty_real).abs() < 0.001)
    return {"wiersze": len(m), "zgodne": float(same.mean()),
            "dostawy_stosunek": float(m.delivery_qty.sum() / m.delivery_qty_real.sum()), "straty_stosunek": float(m.waste_qty.sum() / m.waste_qty_real.sum())}


def forecast_factor(data: pd.DataFrame, model, features: list[str]) -> pd.Series:
    """Stosunek prognozy utargu do średniej z czterech takich samych dni tygodnia, dla okresu testowego."""
    test = data[data.full_date >= TEST_FROM]
    ratio = model.predict(test[features]) / test.revenue_mean_4
    return pd.Series(ratio.to_numpy(), index=pd.MultiIndex.from_arrays([test.location_key, pd.to_datetime(test.full_date)]))


def summarize(sim: pd.DataFrame, cost: pd.Series) -> dict[str, float]:
    """Straty, braki i dostawy w złotych oraz w procentach."""
    c = sim.ingredient_key.map(cost)
    delivery, waste, demand, short = ((sim[k] * c).sum() for k in ("delivery_qty", "waste_qty", "demand_qty", "shortage_qty"))
    return {"delivery_value": delivery, "waste_value": waste, "waste_share": waste / delivery, "shortage_value": short,
            "shortage_share": short / demand, "stockout_day_share": sim.stockout_flag.mean()}


def order_simulation(conn: psycopg.Connection, regression: dict, features: list[str]) -> dict:
    """Część B: obecny sposób i zamówienie według prognozy przy tym samym odtworzonym popycie."""
    s = load_stock(conn)
    check = reproduction_check(s)
    factor = forecast_factor(regression["data"], regression["model"], features)
    cost = s.groupby("ingredient_key").delivery_cost.last()
    policies = {CURRENT: simulate(s, "demand_qty"), FORECAST: simulate(s, "demand_qty", factor)}
    curve = []
    for m in MARGINS:
        for name, f in ((CURRENT, None), (FORECAST, factor)):
            curve.append({"policy": name, "margin": m, **summarize(simulate(s, "demand_qty", f, m), cost)})
    frames = []
    for name, sim in policies.items():
        c = sim.ingredient_key.map(cost)
        frames.append(sim.assign(policy=name, date_key=sim.full_date.dt.strftime("%Y%m%d").astype(int),
                                 delivery_value=(sim.delivery_qty * c).round(2), waste_value=(sim.waste_qty * c).round(2),
                                 shortage_value=(sim.shortage_qty * c).round(2)).drop(columns="full_date"))
    replace_table(conn, "dm_order_simulation", pd.concat(frames, ignore_index=True))
    replace_table(conn, "dm_order_tradeoff", pd.DataFrame(curve).round(5))
    return {"check": check, "curve": pd.DataFrame(curve), "summary": pd.DataFrame({k: summarize(v, cost) for k, v in policies.items()}).T,
            "demand_restored": float(s.demand_qty[s.stockout_flag == 1].sum() / s.regular_qty[s.stockout_flag == 1].sum())}


HOURS_SQL = """
SELECT l.store_type, d.day_of_week, d.day_name, t.hour, count(DISTINCT f.receipt_id) AS receipts
FROM dw.fact_sales f JOIN dw.dim_product p USING (product_key) JOIN dw.dim_location l USING (location_key)
JOIN dw.dim_time t USING (time_key) JOIN dw.dim_date d USING (date_key)
WHERE p.product_id = %s AND t.part_of_day = %s
  AND NOT EXISTS (SELECT 1 FROM dw.fact_sales x JOIN dw.dim_product q USING (product_key)
                  WHERE x.receipt_id = f.receipt_id AND q.category_name = ANY(%s))
GROUP BY 1, 2, 3, 4
"""

RESERVE_SQL = """
SELECT l.store_type, d.day_of_week, i.ingredient_name, i.shelf_life_days,
       avg(s.stockout_flag) AS stockout_share, sum(s.waste_value) AS waste_value, sum(s.delivery_value) AS delivery_value
FROM dw.fact_stock_daily s JOIN dw.dim_location l USING (location_key) JOIN dw.dim_date d USING (date_key)
JOIN dw.dim_ingredient i USING (ingredient_key)
WHERE i.ingredient_key IN (SELECT b.ingredient_key FROM dw.bridge_recipe b JOIN dw.dim_product p USING (product_key)
                           WHERE p.product_id = %s AND p.is_current)
  AND EXISTS (SELECT 1 FROM dw.fact_sales f WHERE f.date_key = s.date_key AND f.location_key = s.location_key)
GROUP BY 1, 2, 3, 4
"""

CALM_SQL = """
SELECT l.store_type, d.day_of_week, d.day_name, avg(r.forecast_revenue) AS forecast
FROM dw.dm_revenue_forecast r JOIN dw.dim_location l USING (location_key) JOIN dw.dim_date d USING (date_key)
GROUP BY 1, 2, 3
"""


def best_hours(h: pd.DataFrame) -> tuple[int, int]:
    """Dwie sąsiednie godziny z największą liczbą paragonów z samą kawą."""
    by_hour = h.groupby("hour").receipts.sum()
    pairs = {x: by_hour[x] + by_hour.get(x + 1, 0) for x in by_hour.index if x + 1 in by_hour.index}
    best = max(pairs, key=pairs.get)
    return best, best + 1


def recommendations(conn: psycopg.Connection, rules_result: dict) -> pd.DataFrame:
    """Część C: dla każdego zestawu typ lokalu, godziny i dni bez szczytu w prognozie, w których zapas wystarcza."""
    lines, sets = rules_result["lines"], rules_result["sets"]
    calm = query(conn, CALM_SQL)
    calm["relative"] = calm.forecast / calm.groupby("store_type").forecast.transform("median")
    rows = []
    for r in sets.itertuples():
        hours = query(conn, HOURS_SQL, (r.coffee_product_id, r.part_of_day, list(FOOD)))
        reserve = query(conn, RESERVE_SQL, (r.addon_product_id,))
        b = lines[lines.part_of_day == r.part_of_day]
        options = []
        for t, h in hours.groupby("store_type"):
            in_type = b[b.store_type == t]
            n = in_type.receipt_id.nunique()
            has_c = set(in_type.receipt_id[in_type.product_id == r.coffee_product_id])
            has_a = set(in_type.receipt_id[in_type.product_id == r.addon_product_id])
            both = has_c & has_a
            res = reserve[reserve.store_type == t]
            days = calm[calm.store_type == t].set_index("day_of_week").sort_index()
            days["stockout"] = res.groupby("day_of_week").stockout_share.max()
            good = days[(days.relative <= CALM_LIMIT) & (days.stockout <= max(HIGH_STOCKOUT, days.stockout.median()))]
            # Scenariusz liczy tylko wybrane dni i godziny, bo poza nimi zestaw nie obowiązuje.
            at = best_hours(h)
            coffee_only = h.receipts[h.day_of_week.isin(good.index) & h.hour.isin(at)].sum() / N_MONTHS
            pairs = in_type[in_type.receipt_id.isin(both) & in_type.day_name.isin(good.day_name) & in_type.hour.isin(at)].receipt_id.nunique() / N_MONTHS
            worst = res.groupby("ingredient_name").agg(stockout=("stockout_share", "mean"))
            tight = worst[worst.stockout > HIGH_STOCKOUT].sort_values("stockout", ascending=False)
            gain = coffee_only * SCENARIO_CONVERSION * (r.margin_set - r.margin_coffee_only) - pairs * (r.price_regular - r.price_set)
            options.append({
                "set_id": r.set_id, "store_type": t, "part_of_day": r.part_of_day, "best_hours": f"{at[0]}:00-{at[1] + 1}:00",
                "best_days": ", ".join(good.day_name), "lift": len(both) * n / (len(has_c) * len(has_a)),
                "coffee_only_per_month": coffee_only, "stockout_share": float(worst.stockout.max()),
                "waste_share": float(res.waste_value.sum() / res.delivery_value.sum()), "scenario_margin_per_month": gain,
                "order_advice": "zwiększyć zamówienie: " + ", ".join(tight.index) if len(tight) else "obecny zapas wystarcza",
            })
        # Zestaw trafia do dwóch typów lokali z najwyższą marżą w scenariuszu, o ile reguła tam działa.
        useful = [o for o in options if o["lift"] > 1 and o["scenario_margin_per_month"] >= MIN_SCENARIO_MARGIN]
        rows += sorted(useful, key=lambda o: -o["scenario_margin_per_month"])[:TYPES_PER_SET]
    if not rows:
        log.warning("Rekomendacje: żaden zestaw nie osiąga %.0f zł marży miesięcznie w scenariuszu", MIN_SCENARIO_MARGIN)
        return pd.DataFrame()
    out = pd.DataFrame(rows).sort_values("scenario_margin_per_month", ascending=False, ignore_index=True)
    out.insert(0, "recommendation_id", range(1, len(out) + 1))
    replace_table(conn, "dm_recommendations", out)
    log.info("Rekomendacje: %d", len(out))
    return out
