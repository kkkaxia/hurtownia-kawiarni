"""Podkładanie błędów R01-R15 do czystych danych i zapis dziennika.

Rekordy odrzucane przez ETL (R01, R04, R05, R06, R09) są dodatkowymi, fałszywymi wierszami,
dlatego po czyszczeniu sprzedaż nadal zgadza się ze zużyciem surowców.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from kawiarnie.generator import parametry as P

CITY_VARIANTS = {
    "Warszawa": ["Warszawa ", "WARSZAWA", "warszawa"],
    "Kraków": ["KRAKOW", "Krakow", " Kraków"],
    "Lublin": ["Lublin ", "LUBLIN", "lublin"],
    "Gdańsk": ["Gdansk", "GDAŃSK", "Gdańsk "],
}
IMPOSSIBLE_YEARS = ["1024", "1890", "2031", "19", "2099", "1870", "0", "2050"]
QTY = ["opening_qty", "delivery_qty", "usage_qty", "waste_qty", "closing_qty"]


class Journal:
    """Dziennik podłożonych błędów. Czytają go tylko testy, nigdy ETL."""

    def __init__(self):
        self.rows: list[tuple] = []

    def add(self, code: str, table: str, key: str, column: str, before: object, after: object) -> None:
        self.rows.append((code, table, key, column, before, after))

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows, columns=["error_code", "table_name", "record_key", "column_name", "true_value", "injected_value"])


def _count(share: float, n: int) -> int:
    return max(round(share * n), 1)


def inject_errors(clean: dict[str, pd.DataFrame], price_list: pd.DataFrame, rng: np.random.Generator):
    """Zwraca zabrudzone kopie tabel i dziennik błędów."""
    out = dict(clean)
    j = Journal()
    receipts, lines = _sales_errors(clean["paragony"], clean["pozycje_paragonow"], price_list, rng, j)
    customers, levels, receipts = _customer_errors(clean["klienci"], clean["poziomy_klientow"], receipts, rng, j)
    out.update(paragony=receipts, pozycje_paragonow=lines, klienci=customers, poziomy_klientow=levels,
               magazyn_dzienny=_stock_errors(clean["magazyn_dzienny"], clean["surowce"], rng, j))
    return out, j.frame()


def _sales_errors(r: pd.DataFrame, li: pd.DataFrame, price_list: pd.DataFrame, rng: np.random.Generator, j: Journal):
    r, li = r.copy(), li.copy()
    e, n, m = P.ERRORS, len(li), len(r)
    li["unit_price"] = li.unit_price.map("{:.2f}".format)
    li["discount_amount"] = li.discount_amount.map("{:.2f}".format)
    li["quantity"] = li.quantity.astype(int)
    sizes = {c: _count(e[c], n) for c in ("R01", "R02", "R03", "R04", "R05", "R06")}
    pick = np.split(rng.permutation(n)[:sum(sizes.values())], np.cumsum(list(sizes.values()))[:-1])
    pick = dict(zip(sizes, pick, strict=True))
    key = (li.receipt_id.astype(str) + "/" + li.line_no.astype(str)).to_numpy()
    price = li.unit_price.to_numpy(dtype=object).copy()
    for i in pick["R02"]:
        new = price[i].replace(".", ",") if rng.random() < 0.6 else price[i] + " zł"
        j.add("R02", "pozycje_paragonow", key[i], "unit_price", price[i], new)
        price[i] = new
    for i in pick["R03"]:
        new = price[i].replace(".", "")
        j.add("R03", "pozycje_paragonow", key[i], "unit_price", price[i], new)
        price[i] = new
    li["unit_price"] = price

    last_line = li.groupby("receipt_id").line_no.transform("max").to_numpy()
    duplicates = li.iloc[pick["R01"]]
    for k in key[pick["R01"]]:
        j.add("R01", "pozycje_paragonow", k, "", "", "powtórzony wiersz")
    unknown = li.iloc[pick["R04"]].copy()
    unknown["line_no"] = last_line[pick["R04"]] + 1
    unknown["product_id"] = rng.choice(["P999", "P051", "X012", "P0O5"], len(unknown))
    void = li.iloc[pick["R05"]].copy()
    void["line_no"] = last_line[pick["R05"]] + 2
    void["quantity"] = rng.choice([0, -1, -2], len(void))
    void["discount_amount"] = "0.00"
    orphan = li.iloc[pick["R06"]].copy()
    orphan["receipt_id"] = 9_000_000 + np.arange(len(orphan))
    orphan["line_no"] = 1
    # Dodatkowe wiersze powstają z poprawnych cen, żeby każdy miał tylko jeden błąd.
    true_price = {c: v for c, v in zip(price_list.product_id, price_list.unit_price, strict=True)}
    for code, df, col in (("R04", unknown, "product_id"), ("R05", void, "quantity"), ("R06", orphan, "receipt_id")):
        for x in df.itertuples():
            j.add(code, "pozycje_paragonow", f"{x.receipt_id}/{x.line_no}", col, "", getattr(x, col))

    k7, k8, k9 = (_count(e[c], m) for c in ("R07", "R08", "R09"))
    p = rng.permutation(m)
    r = r.astype({"payment_id": object, "employee_id": object, "sold_at": object})
    for i in p[:k7]:
        col = "payment_id" if rng.random() < 0.5 else "employee_id"
        c = r.columns.get_loc(col)
        j.add("R07", "paragony", str(r.iat[i, 0]), col, r.iat[i, c], "")
        r.iat[i, c] = ""
    c = r.columns.get_loc("sold_at")
    for i in p[k7:k7 + k8]:
        old = r.iat[i, c]
        new = f"{old[8:10]}.{old[5:7]}.{old[:4]} {old[11:]}"
        j.add("R08", "paragony", str(r.iat[i, 0]), "sold_at", old, new)
        r.iat[i, c] = new
    ghost = r.iloc[p[k7 + k8:k7 + k8 + k9]].copy()
    ghost_lines = []
    for n9, g in enumerate(range(len(ghost))):
        rid = 9_500_000 + n9
        ghost.iat[g, 0], ghost.iat[g, c] = rid, f"2000-01-01 00:{n9 % 60:02d}"
        pid = "P005" if n9 % 2 else "P027"
        ghost_lines.append((rid, 1, pid, 1, f"{true_price[pid]:.2f}", "0.00", ""))
        j.add("R09", "paragony", str(rid), "sold_at", "", ghost.iat[g, c])
    lines = pd.concat([li, duplicates, unknown, void, orphan, pd.DataFrame(ghost_lines, columns=li.columns)], ignore_index=True)
    receipts = pd.concat([r, ghost], ignore_index=True)
    return receipts, lines.sort_values(["receipt_id", "line_no"], kind="stable", ignore_index=True)


def _customer_errors(cust: pd.DataFrame, levels: pd.DataFrame, r: pd.DataFrame, rng: np.random.Generator, j: Journal):
    cust, r, e = cust.copy().astype(object), r.copy(), P.ERRORS
    n = len(cust)
    order = rng.permutation(n)
    k10, k12 = _count(e["R10"], n), _count(e["R12"], n)
    city, year = cust.columns.get_loc("city"), cust.columns.get_loc("birth_year")
    for i in order[:k10]:
        old = cust.iat[i, city]
        cust.iat[i, city] = str(rng.choice(CITY_VARIANTS[old]))
        j.add("R10", "klienci", cust.iat[i, 0], "city", old, cust.iat[i, city])
    rest = order[k10:]
    for i in rest[:k12]:
        j.add("R12", "klienci", cust.iat[i, 0], "birth_year", cust.iat[i, year], "")
        cust.iat[i, year] = ""
    for i, bad in zip(rest[k12:k12 + e["R12_year"]], IMPOSSIBLE_YEARS, strict=True):
        j.add("R12", "klienci", cust.iat[i, 0], "birth_year", cust.iat[i, year], bad)
        cust.iat[i, year] = bad
    # Klient zapisany dwa razy: nowy numer, ten sam adres e-mail zapisany inną wielkością liter, część paragonów pod nowym numerem.
    counts = r.customer_id.value_counts()
    pool = [i for i in rest[k12 + e["R12_year"]:] if counts.get(cust.iat[i, 0], 0) >= 6][:min(e["R11"], n // 20)]
    copies, new_levels = [], []
    ids = r.customer_id.to_numpy(dtype=object).copy()
    for k, i in enumerate(pool, 1):
        row = cust.iloc[i].copy()
        old_id, new_id = row.customer_id, f"C{n + k:05d}"
        mine = np.flatnonzero(ids == old_id)
        ids[rng.choice(mine, len(mine) // 3, replace=False)] = new_id
        row["customer_id"], row["email"] = new_id, row.email.upper() if k % 2 else row.email.title()
        copies.append(row)
        new_levels.append((new_id, max(row.registered_at, "2024-01-01"), "brązowy"))
        j.add("R11", "klienci", new_id, "customer_id", old_id, new_id)
    r["customer_id"] = ids
    cust = pd.concat([cust, pd.DataFrame(copies)], ignore_index=True)
    levels = pd.concat([levels, pd.DataFrame(new_levels, columns=levels.columns)], ignore_index=True)
    return cust, levels, r


def _stock_errors(stock: pd.DataFrame, ingredients: pd.DataFrame, rng: np.random.Generator, j: Journal) -> pd.DataFrame:
    s = stock.copy()
    e = P.ERRORS
    n_group = s.store_id.nunique() * s.ingredient_id.nunique()
    kg = s.ingredient_id.isin(ingredients.ingredient_id[ingredients.unit == "kg"]).to_numpy()
    inner = (s.index >= 2 * n_group) & (s.index < len(s) - 2 * n_group)
    key = (s.date + "/" + s.store_id + "/" + s.ingredient_id).to_numpy()
    used = np.zeros(len(s), bool)

    def take(mask: np.ndarray, k: int) -> list[int]:
        """Losuje wiersze tak, żeby błędy nie sąsiadowały ze sobą w czasie."""
        chosen = []
        for i in rng.permutation(np.flatnonzero(mask)):
            if len(chosen) == k:
                break
            near = i + n_group * np.arange(-2, 3)
            if not used[near].any():
                used[i] = True
                chosen.append(int(i))
        return chosen

    q = s[QTY].to_numpy(copy=True)
    for i in take(inner & kg & (s.opening_qty > 0.05).to_numpy(), e["R13"]):
        j.add("R13", "magazyn_dzienny", key[i], "wszystkie ilości", f"{q[i, 0]:.4f}", f"{q[i, 0] * 1000:.4f}")
        q[i] *= 1000
    for i in take(inner & (s.closing_qty > 0.5).to_numpy(), e["R14"]):
        old = q[i, 4]
        q[i, 4] = round(old * float(rng.choice([0.5, 0.8, 1.25, 1.6])) + 0.1, 4)
        j.add("R14", "magazyn_dzienny", key[i], "closing_qty", f"{old:.4f}", f"{q[i, 4]:.4f}")
    missing = take(inner, e["R15"])
    for i in missing:
        j.add("R15", "magazyn_dzienny", key[i], "", "/".join(f"{v:.4f}" for v in q[i]), "brak wiersza")
    for k, col in enumerate(QTY):
        s[col] = [f"{v:.4f}" for v in q[:, k]]
    return s.drop(index=missing).reset_index(drop=True)
