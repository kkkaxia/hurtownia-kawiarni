"""Reguły jakości R01-R15.

Każda reguła ma dwie funkcje: wykrycie (zwraca maskę albo klucze błędnych wierszy) i naprawę.
Wykrycie działa tak samo na surowych plikach i na tabelach staging, dlatego liczba błędów po czyszczeniu
jest mierzona, a nie przepisywana.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

Tables = dict[str, pd.DataFrame]
QTY = ["opening_qty", "delivery_qty", "usage_qty", "waste_qty", "closing_qty"]
STOCK_KEY = ["store_id", "ingredient_id", "date"]
UNKNOWN = "nieznany"
NO_DATA = "brak danych"
TOLERANCE = 0.00005
YEARS = ("2024", "2025")


@dataclass
class Rejected:
    """Wiersze odrzucone przez regułę wraz z powodem."""

    rule: str
    table: str
    rows: pd.DataFrame
    reason: str


@dataclass
class Rule:
    """Opis reguły: co sprawdza i co robi z błędnym wierszem."""

    code: str
    table: str
    name: str
    action: str
    detect: Callable[[Tables], pd.Series | pd.DataFrame]
    repair: Callable[[Tables, pd.Series | pd.DataFrame, list[Rejected]], None]
    rejects: bool = False


@dataclass
class Result:
    """Wynik jednej reguły w raporcie jakości."""

    rule: Rule
    before: int
    fixed: int
    rejected: int
    after: int = field(default=-1)


def _reject(t: Tables, table: str, mask: pd.Series, rule: str, reason: str, out: list[Rejected]) -> None:
    out.append(Rejected(rule, table, t[table][mask], reason))
    t[table] = t[table][~mask].reset_index(drop=True)


# --- R01-R06: pozycje paragonów ---------------------------------------------
def detect_duplicate_lines(t: Tables) -> pd.Series:
    """R01: ten sam paragon i numer pozycji występuje więcej niż raz."""
    return t["pozycje_paragonow"].duplicated(["receipt_id", "line_no"])


def fix_duplicate_lines(t, mask, out):
    _reject(t, "pozycje_paragonow", mask, "R01", "powtórzona pozycja paragonu", out)


def detect_price_format(t: Tables) -> pd.Series:
    """R02: cena z przecinkiem albo z dopiskiem zł."""
    return ~t["pozycje_paragonow"].unit_price.str.fullmatch(r"\d+(\.\d+)?")


def fix_price_format(t, mask, out):
    li = t["pozycje_paragonow"]
    li.loc[mask, "unit_price"] = li.unit_price[mask].str.replace("zł", "").str.replace(",", ".").str.strip()


def iso_date(sold_at: pd.Series) -> pd.Series:
    """Zwraca datę sprzedaży w zapisie ISO niezależnie od formatu źródłowego."""
    dotted = sold_at.str.fullmatch(r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}")
    return sold_at.str[:10].where(~dotted, sold_at.str[6:10] + "-" + sold_at.str[3:5] + "-" + sold_at.str[:2])


def list_price(t: Tables) -> pd.Series:
    """Cena z cennika obowiązująca w dniu sprzedaży, NaN, gdy nie da się jej ustalić."""
    li, r = t["pozycje_paragonow"], t["paragony"]
    day = li.receipt_id.map(pd.Series(iso_date(r.sold_at).to_numpy(), index=r.receipt_id))
    out = pd.Series(np.nan, index=li.index)
    for c in t["cennik"].sort_values("valid_from").itertuples():
        out[(li.product_id == c.product_id) & (day >= c.valid_from)] = float(c.unit_price)
    return out


def detect_price_scale(t: Tables) -> pd.Series:
    """R03: cena bez przecinka, sto razy większa niż w cenniku."""
    price = pd.to_numeric(t["pozycje_paragonow"].unit_price.str.replace("zł", "").str.replace(",", ".").str.strip(), errors="coerce")
    suspicious = price >= 500
    if not suspicious.any():
        return suspicious
    return suspicious & ((price / 100 - list_price(t)).abs() < 0.005)


def fix_price_scale(t, mask, out):
    li = t["pozycje_paragonow"]
    li.loc[mask, "unit_price"] = list_price(t)[mask].map("{:.2f}".format)


def detect_unknown_product(t: Tables) -> pd.Series:
    """R04: kodu produktu nie ma w słowniku."""
    return ~t["pozycje_paragonow"].product_id.isin(t["produkty"].product_id)


def fix_unknown_product(t, mask, out):
    _reject(t, "pozycje_paragonow", mask, "R04", "nieznany kod produktu", out)


def detect_quantity(t: Tables) -> pd.Series:
    """R05: ilość równa zero albo ujemna."""
    return pd.to_numeric(t["pozycje_paragonow"].quantity, errors="coerce").fillna(0) <= 0


def fix_quantity(t, mask, out):
    _reject(t, "pozycje_paragonow", mask, "R05", "ilość nie jest dodatnia", out)


def detect_orphan_lines(t: Tables) -> pd.Series:
    """R06: pozycja wskazuje na paragon, którego nie ma."""
    return ~t["pozycje_paragonow"].receipt_id.isin(t["paragony"].receipt_id)


def fix_orphan_lines(t, mask, out):
    _reject(t, "pozycje_paragonow", mask, "R06", "brak paragonu dla pozycji", out)


# --- R07-R09: paragony --------------------------------------------------------
def detect_missing_codes(t: Tables) -> pd.Series:
    """R07: brak sposobu płatności albo sprzedawcy."""
    r = t["paragony"]
    return (r.payment_id == "") | (r.employee_id == "")


def fix_missing_codes(t, mask, out):
    r = t["paragony"]
    for col in ("payment_id", "employee_id"):
        r.loc[r[col] == "", col] = UNKNOWN


def detect_date_format(t: Tables) -> pd.Series:
    """R08: data w zapisie 05.03.2024 08:15 zamiast ISO."""
    return ~t["paragony"].sold_at.str.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")


def fix_date_format(t, mask, out):
    r = t["paragony"]
    r.loc[mask, "sold_at"] = iso_date(r.sold_at[mask]) + r.sold_at[mask].str[10:]


def detect_clock_reset(t: Tables) -> pd.Series:
    """R09: data spoza lat 2024-2025, zegar kasy wrócił do ustawień fabrycznych."""
    return ~iso_date(t["paragony"].sold_at).str[:4].isin(YEARS)


def fix_clock_reset(t, mask, out):
    ids = t["paragony"].receipt_id[mask]
    _reject(t, "paragony", mask, "R09", "data sprzed uruchomienia sieci", out)
    lines = t["pozycje_paragonow"].receipt_id.isin(ids)
    _reject(t, "pozycje_paragonow", lines, "R09", "pozycja paragonu z błędną datą", out)


# --- R10-R12: klienci -----------------------------------------------------------
def _city_key(s: pd.Series) -> pd.Series:
    return s.str.strip().str.lower().str.translate(str.maketrans("ąćęłńóśźż", "acelnoszz"))


def detect_city(t: Tables) -> pd.Series:
    """R10: nazwa miasta inna niż w słowniku lokali."""
    return ~t["klienci"].city.isin(t["lokale"].city)


def fix_city(t, mask, out):
    names = t["lokale"].city.drop_duplicates()
    mapping = dict(zip(_city_key(names), names, strict=True))
    k = t["klienci"]
    k.loc[mask, "city"] = _city_key(k.city[mask]).map(mapping)


def detect_duplicate_customers(t: Tables) -> pd.Series:
    """R11: ten sam adres e-mail bez względu na wielkość liter."""
    return t["klienci"].email.str.strip().str.lower().duplicated()


def fix_duplicate_customers(t, mask, out):
    k = t["klienci"]
    email = k.email.str.strip().str.lower()
    first = pd.Series(k.customer_id[~mask].to_numpy(), index=email[~mask])
    mapping = dict(zip(k.customer_id[mask], email[mask].map(first), strict=True))
    r = t["paragony"]
    r["customer_id"] = r.customer_id.replace(mapping)
    lv = t["poziomy_klientow"]
    t["poziomy_klientow"] = lv[~lv.customer_id.isin(mapping)].reset_index(drop=True)
    t["klienci"] = k[~mask].reset_index(drop=True)


def detect_birth_year(t: Tables) -> pd.Series:
    """R12: rok urodzenia pusty albo spoza zakresu 1924-2011."""
    y = t["klienci"].birth_year
    number = pd.to_numeric(y, errors="coerce")
    return (y != NO_DATA) & ~number.between(1924, 2011)


def fix_birth_year(t, mask, out):
    t["klienci"].loc[mask, "birth_year"] = NO_DATA


# --- R13-R15: magazyn --------------------------------------------------------------
def _stock_numbers(t: Tables) -> pd.DataFrame:
    s = t["magazyn_dzienny"].sort_values(STOCK_KEY)
    return s.assign(**{c: s[c].astype(float) for c in QTY})


def detect_unit_error(t: Tables) -> pd.Series:
    """R13: ilości w gramach zamiast w kilogramach, stan początkowy tysiąc razy większy niż wczorajszy końcowy."""
    s = _stock_numbers(t)
    kg = s.ingredient_id.isin(t["surowce"].ingredient_id[t["surowce"].unit == "kg"])
    previous = s.groupby(["store_id", "ingredient_id"]).closing_qty.shift()
    bad = kg & (previous > 0) & ((s.opening_qty / 1000 - previous).abs() < 0.001) & (s.opening_qty > 20 * previous)
    return bad.reindex(t["magazyn_dzienny"].index)


def fix_unit_error(t, mask, out):
    s = t["magazyn_dzienny"]
    for c in QTY:
        s.loc[mask, c] = (s.loc[mask, c].astype(float) / 1000).map("{:.4f}".format)


def detect_balance(t: Tables) -> pd.Series:
    """R14: stan końcowy nie wynika ze stanu początkowego, dostawy, zużycia i strat."""
    o, d, u, w, c = (t["magazyn_dzienny"][x].astype(float) for x in QTY)
    return (o + d - u - w - c).abs() > TOLERANCE


def fix_balance(t, mask, out):
    s = t["magazyn_dzienny"]
    o, d, u, w, _ = (s.loc[mask, x].astype(float) for x in QTY)
    s.loc[mask, "closing_qty"] = (o + d - u - w).map("{:.4f}".format)


def detect_missing_days(t: Tables) -> pd.DataFrame:
    """R15: w magazynie brakuje wiersza dla dnia, lokalu i surowca. Zwraca brakujące klucze."""
    full = pd.MultiIndex.from_product([t["lokale"].store_id, t["surowce"].ingredient_id, t["kalendarz"].full_date], names=STOCK_KEY)
    present = pd.MultiIndex.from_frame(t["magazyn_dzienny"][STOCK_KEY])
    return full.difference(present).to_frame(index=False)


def recipe_usage(t: Tables, keys: pd.DataFrame) -> pd.Series:
    """Zużycie wynikające ze sprzedaży i receptur dla podanych kluczy dzień, lokal, surowiec."""
    r = t["paragony"][["receipt_id", "store_id", "sold_at"]]
    r = r.assign(date=r.sold_at.str[:10]).merge(keys[["store_id", "date"]].drop_duplicates())
    li = t["pozycje_paragonow"].merge(r, on="receipt_id").merge(t["receptury"], on="product_id", suffixes=("", "_recipe"))
    li["usage"] = li.quantity.astype(int) * li.quantity_recipe.astype(float)
    usage = li.groupby(STOCK_KEY).usage.sum()
    return keys.merge(usage.reset_index(), how="left", on=STOCK_KEY).usage.fillna(0.0)


def fix_missing_days(t, missing: pd.DataFrame, out):
    """Odtwarza dzień z sąsiednich stanów i ze sprzedaży. Dostawa i strata są znane tylko jako różnica."""
    s = t["magazyn_dzienny"]
    s["is_reconstructed"] = "0"
    if missing.empty:
        return
    both = pd.concat([s, missing.assign(is_reconstructed="1")]).sort_values(STOCK_KEY, ignore_index=True)
    g = both.groupby(["store_id", "ingredient_id"])
    prev_close, next_open = g.closing_qty.shift(), g.opening_qty.shift(-1)
    m = both.is_reconstructed == "1"
    rows = both[m].copy()
    usage = recipe_usage(t, rows[STOCK_KEY].reset_index(drop=True)).to_numpy()
    opening = prev_close[m].fillna(next_open[m]).astype(float).to_numpy()
    closing = next_open[m].fillna(prev_close[m]).astype(float).to_numpy()
    net = closing - opening + usage
    for c, v in zip(QTY, (opening, np.maximum(net, 0), usage, np.maximum(-net, 0), closing), strict=True):
        rows[c] = [f"{x:.4f}" for x in v]
    rows["stockout_time"] = ""
    t["magazyn_dzienny"] = pd.concat([both[~m], rows]).sort_values(["date", "store_id", "ingredient_id"], ignore_index=True)


RULES = [
    Rule("R01", "pozycje_paragonow", "Powtórzona pozycja paragonu", "usunięcie powtórzenia", detect_duplicate_lines, fix_duplicate_lines, True),
    Rule("R02", "pozycje_paragonow", "Cena z przecinkiem lub dopiskiem zł", "zamiana na liczbę", detect_price_format, fix_price_format),
    Rule("R03", "pozycje_paragonow", "Cena bez przecinka, np. 1490", "korekta według cennika", detect_price_scale, fix_price_scale),
    Rule("R04", "pozycje_paragonow", "Nieznany kod produktu", "odrzucenie", detect_unknown_product, fix_unknown_product, True),
    Rule("R05", "pozycje_paragonow", "Ilość zero lub ujemna", "odrzucenie", detect_quantity, fix_quantity, True),
    Rule("R06", "pozycje_paragonow", "Pozycja bez paragonu", "odrzucenie", detect_orphan_lines, fix_orphan_lines, True),
    Rule("R07", "paragony", "Brak płatności lub sprzedawcy", "wartość „nieznany”", detect_missing_codes, fix_missing_codes),
    Rule("R08", "paragony", "Data w zapisie 05.03.2024", "zamiana na ISO", detect_date_format, fix_date_format),
    Rule("R09", "paragony", "Data z 2000 roku", "odrzucenie z pozycjami", detect_clock_reset, fix_clock_reset, True),
    Rule("R10", "klienci", "Różne zapisy nazwy miasta", "normalizacja", detect_city, fix_city),
    Rule("R11", "klienci", "Klient zapisany dwa razy", "połączenie i przeniesienie paragonów", detect_duplicate_customers, fix_duplicate_customers),
    Rule("R12", "klienci", "Brak lub niemożliwy rok urodzenia", "wartość „brak danych”", detect_birth_year, fix_birth_year),
    Rule("R13", "magazyn_dzienny", "Gramy zamiast kilogramów", "podzielenie przez 1000", detect_unit_error, fix_unit_error),
    Rule("R14", "magazyn_dzienny", "Stan końcowy niezgodny z bilansem", "przeliczenie", detect_balance, fix_balance),
    Rule("R15", "magazyn_dzienny", "Brakujący dzień w magazynie", "odtworzenie", detect_missing_days, fix_missing_days),
]


def count(found: pd.Series | pd.DataFrame) -> int:
    """Liczba błędów: suma maski albo liczba brakujących kluczy."""
    return len(found) if isinstance(found, pd.DataFrame) else int(found.sum())


def apply_rules(t: Tables) -> tuple[list[Result], list[Rejected]]:
    """Wykonuje reguły po kolei. Zmienia tabele w miejscu i zwraca liczniki oraz odrzucone wiersze."""
    results, rejected = [], []
    for rule in RULES:
        found = rule.detect(t)
        n = count(found)
        rule.repair(t, found, rejected)
        results.append(Result(rule, n, 0 if rule.rejects else n, n if rule.rejects else 0))
    return results, rejected
