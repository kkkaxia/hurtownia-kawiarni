"""Pomiar celów kalibracji na czystych danych, przed analizą i przed podłożeniem błędów."""

from __future__ import annotations

import numpy as np
import pandas as pd

PERISHABLE_SHELF_LIFE = 7

# (dolna granica, górna granica)
TARGETS = {
    "paragony": (295_000, 310_000),
    "pozycje_na_paragon": (2.0, 2.4),
    "sredni_paragon_po_rabacie": (28.0, 36.0),
    "udzial_paragonow_czlonkow": (0.36, 0.44),
    "przewaga_paragonu_czlonka": (0.08, 0.18),
    "udzial_brakow": (0.01, 0.03),
    "straty_do_dostaw_szybko_psujacych": (0.05, 0.10),
    "zmiennosc_utargu_w_podobne_dni": (0.14, 0.22),
}


def similar_days_cv(receipts: pd.DataFrame, calendar: pd.DataFrame, events: pd.DataFrame) -> float:
    """Średni współczynnik zmienności utargu w grupach: lokal, miesiąc i dzień tygodnia.

    Pomija święta, dni przed świętami, zdarzenia i zmianę okresu akademickiego.
    """
    daily = receipts.groupby(["store_id", "date"], as_index=False).net.sum().merge(calendar, left_on="date", right_on="full_date")
    daily = daily[(daily.is_holiday == 0) & (daily.is_day_before_holiday == 0)]
    for e in events[events.event_type.isin(["remont", "juwenalia", "zamówienie firmowe"])].itertuples():
        daily = daily[~((daily.store_id == e.store_id) & (daily.date >= e.date_from) & (daily.date <= e.date_to))]
    g = daily.groupby(["store_id", daily.date.str[:7], "day_name", "is_trading_sunday", "academic_period"]).net
    stats = g.agg(["mean", "var", "count"]).query("count >= 3")
    # Średnia wariancji względnej, a nie odchyleń, bo grupy są małe.
    return float(np.sqrt((stats["var"] / stats["mean"] ** 2).mean()))


def measure(clean: dict[str, pd.DataFrame]) -> dict[str, float]:
    """Liczy wszystkie wskaźniki z tabeli celów."""
    li, r = clean["pozycje_paragonow"], clean["paragony"]
    net = (li.unit_price * li.quantity - li.discount_amount).groupby(li.receipt_id).sum()
    rec = pd.DataFrame({"store_id": r.store_id, "date": r.sold_at.str[:10], "net": r.receipt_id.map(net), "member": r.customer_id != ""})
    # Zamówienia firmowe nie należą do zwykłych zakupów anonimowych.
    normal = rec[~r.receipt_id.isin(li.receipt_id[li.quantity >= 30])]
    avg = normal.groupby("member").net.mean()
    stock, ing = clean["magazyn_dzienny"], clean["surowce"].set_index("ingredient_id")
    short_life = stock.ingredient_id.map(ing.shelf_life_days) <= PERISHABLE_SHELF_LIFE
    cost = clean["koszty_surowcow"].groupby("ingredient_id").unit_cost.first()
    value = stock[["delivery_qty", "waste_qty"]].mul(stock.ingredient_id.map(cost), axis=0)[short_life].sum()
    return {
        "paragony": int(len(r)),
        "pozycje_na_paragon": len(li) / len(r),
        "sredni_paragon_po_rabacie": float(rec.net.mean()),
        "udzial_paragonow_czlonkow": float(rec.member.mean()),
        "przewaga_paragonu_czlonka": float(avg[True] / avg[False] - 1),
        "udzial_brakow": float((stock.stockout_time != "").mean()),
        "straty_do_dostaw_szybko_psujacych": float(value.waste_qty / value.delivery_qty),
        "zmiennosc_utargu_w_podobne_dni": similar_days_cv(rec, clean["kalendarz"], clean["zdarzenia"]),
    }
