"""Wczytanie słowników i zamiana ich na tablice używane w generatorze."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from kawiarnie.config import RAW, SLOWNIKI
from kawiarnie.generator import parametry as P
from kawiarnie.kalendarz import build_calendar
from kawiarnie.magazyn import SCALE
from kawiarnie.zakres import scope_mask


@dataclass
class World:
    """Słowniki i tablice opisujące sieć. Indeksy: p - produkt, i - surowiec, s - lokal, d - dzień."""

    stores: pd.DataFrame
    products: pd.DataFrame
    ingredients: pd.DataFrame
    promotions: pd.DataFrame
    events: pd.DataFrame
    calendar: pd.DataFrame
    weather: pd.DataFrame
    price_list: pd.DataFrame
    cost_list: pd.DataFrame
    recipe: np.ndarray      # [p, i] ilość całkowita w jednostkach 1/SCALE
    price: np.ndarray       # [d, p]
    available: np.ndarray   # [d, p] sezonowość
    discount: np.ndarray    # [d, s, p]
    promotion: np.ndarray   # [d, s, p] numer wiersza promocji albo -1


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(SLOWNIKI / f"{name}.csv")


def build_price_list(products: pd.DataFrame, changes: pd.DataFrame) -> pd.DataFrame:
    """Tworzy cennik z datami obowiązywania. Podwyżka zaokrągla cenę do 10 groszy."""
    rows = [(p.product_id, "2024-01-01", p.price_2024_01_01) for p in products.itertuples()]
    current = products.set_index("product_id").price_2024_01_01.to_dict()
    for c in changes.sort_values("valid_from").itertuples():
        for pid in products.product_id[scope_mask(c.scope_products, products)]:
            current[pid] = round(round(current[pid] * (1 + c.change) * 10) / 10, 2)
            rows.append((pid, c.valid_from, current[pid]))
    return pd.DataFrame(rows, columns=["product_id", "valid_from", "unit_price"]).sort_values(["product_id", "valid_from"])


def in_season(d: pd.Timestamp, start: str, end: str) -> bool:
    """Sprawdza sezon zapisany jako MM-DD. Sezon może przechodzić przez Nowy Rok."""
    if not isinstance(start, str):
        return True
    x = d.strftime("%m-%d")
    return start <= x <= end if start <= end else x >= start or x <= end


def load_world() -> World:
    """Czyta słowniki i przygotowuje tablice cen, sezonów, rabatów i receptur."""
    stores, products, ingredients = _read("lokale"), _read("produkty"), _read("surowce")
    promotions, events, recipes = _read("promocje"), _read("zdarzenia"), _read("receptury")
    calendar = build_calendar()
    days = pd.to_datetime(calendar.full_date)
    weather = pd.read_csv(RAW / "pogoda.csv", sep=";").set_index(["city", "date"])

    price_list = build_price_list(products, _read("zmiany_cen"))
    base_cost = ingredients[["ingredient_id", "unit_cost"]].assign(valid_from="2024-01-01")
    cost_list = pd.concat([base_cost, _read("zmiany_kosztow_surowcow")])[["ingredient_id", "valid_from", "unit_cost"]]
    cost_list = cost_list.sort_values(["ingredient_id", "valid_from"])

    p_ix = {p: n for n, p in enumerate(products.product_id)}
    i_ix = {i: n for n, i in enumerate(ingredients.ingredient_id)}
    recipe = np.zeros((len(products), len(ingredients)), dtype=np.int64)
    for r in recipes.itertuples():
        recipe[p_ix[r.product_id], i_ix[r.ingredient_id]] = round(r.quantity * SCALE)

    price = np.zeros((len(days), len(products)))
    for r in price_list.itertuples():
        price[(days >= r.valid_from).to_numpy(), p_ix[r.product_id]] = r.unit_price
    available = np.array([[in_season(d, a, b) for a, b in zip(products.season_from, products.season_to, strict=True)] for d in days])

    discount = np.zeros((len(days), len(stores), len(products)))
    promotion = np.full(discount.shape, -1)
    for n, r in enumerate(promotions.itertuples()):
        if r.promotion_type == "program lojalnościowy":
            continue
        d_mask = ((days >= r.valid_from) & (days <= r.valid_to)).to_numpy()
        s_mask = np.ones(len(stores), bool) if r.scope_stores == "wszystkie" else (stores.store_type == r.scope_stores.split(":")[1]).to_numpy()
        cube = np.ix_(d_mask, s_mask, scope_mask(r.scope_products, products))
        discount[cube], promotion[cube] = r.discount, n
    return World(stores, products, ingredients, promotions, events, calendar, weather, price_list, cost_list,
                 recipe, price, available, discount, promotion)


def expected_receipts(w: World) -> np.ndarray:
    """Liczy oczekiwaną liczbę paragonów [d, s]. Średnia roczna lokalu pochodzi z pliku lokale.csv."""
    cal, n_days = w.calendar, len(w.calendar)
    days = pd.to_datetime(cal.full_date)
    out = np.zeros((n_days, len(w.stores)))
    promo_day = w.discount.max(axis=2) > 0
    for s, store in enumerate(w.stores.itertuples()):
        t = store.store_type
        wx = w.weather.loc[store.city]
        for d in range(n_days):
            c, day = cal.iloc[d], days[d]
            if c.is_closed:
                continue
            f = P.DAY_OF_WEEK[t][day.weekday()] * P.MONTH[t][day.month - 1]
            if t == "kampus":
                f *= P.CAMPUS_JULY if day.month == 7 and c.academic_period == "sesja" else P.CAMPUS_PERIOD[c.academic_period]
            if t == "galeria" and day.weekday() == 6:
                f *= P.TRADING_SUNDAY if c.is_trading_sunday else P.NON_TRADING_SUNDAY
            if (day.month, day.day) == (12, 24):
                f *= P.CHRISTMAS_EVE
            elif (day.month, day.day) == (12, 31):
                f *= P.NEW_YEARS_EVE
            elif c.is_holiday:
                f *= P.HOLIDAY[t]
            elif c.is_day_before_holiday:
                f *= P.DAY_BEFORE_HOLIDAY[t]
            x = wx.loc[c.full_date]
            f *= 1 + P.RAIN[t] * min(x.precipitation_sum / 8, 1.0)
            if x.temperature_2m_max >= 29:
                f *= 1 + P.HOT_DAY[t]
            out[d, s] = f
        out[:, s] *= store.avg_receipts_per_day / out[out[:, s] > 0, s].mean()
        out[:, s] *= (1 + P.YEARLY_TREND) ** ((np.arange(n_days) - n_days / 2) / 365)
        out[promo_day[:, s], s] *= 1 + P.PROMO_TRAFFIC
    for e in w.events.itertuples():
        mask = ((days >= e.date_from) & (days <= e.date_to)).to_numpy()
        s = w.stores.index[w.stores.store_id == e.store_id][0]
        if e.event_type == "remont":
            out[mask, s] = 0
        elif e.event_type == "juwenalia":
            out[mask, s] *= P.JUWENALIA
    return out * P.BASE_SCALE
