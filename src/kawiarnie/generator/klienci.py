"""Klienci programu, ich aktywność i miesięczne przeliczanie poziomu lojalnościowego."""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from kawiarnie.generator import parametry as P

FEMALE = ["Anna", "Katarzyna", "Maria", "Zofia", "Julia", "Maja", "Alicja", "Natalia", "Karolina", "Magdalena",
          "Agnieszka", "Ewa", "Joanna", "Paulina", "Weronika", "Oliwia", "Hanna", "Barbara"]  # fmt: skip
MALE = ["Jan", "Piotr", "Jakub", "Mateusz", "Tomasz", "Michał", "Adam", "Paweł", "Krzysztof", "Kamil",
        "Marcin", "Bartosz", "Filip", "Wojciech", "Szymon", "Łukasz"]  # fmt: skip
SURNAMES = ["Nowak", "Wójcik", "Kowalczyk", "Woźniak", "Mazur", "Krawczyk", "Kaczmarek", "Zając", "Król", "Wróbel",
            "Wieczorek", "Dudek", "Stępień", "Pawlak", "Sikora", "Walczak", "Baran", "Szewczyk", "Pietrzak", "Marciniak",
            "Bąk", "Duda", "Włodarczyk", "Borkowski", "Sawicki", "Jasiński", "Górski", "Rutkowski", "Szulc", "Lis"]  # fmt: skip
ASCII = str.maketrans("ąćęłńóśźż", "acelnoszz")


def token(kind: str, number: int) -> str:
    """Tworzy pseudonim karty płatniczej. Skrót nie pozwala odczytać numeru klienta z kolumny."""
    return "T" + hashlib.sha256(f"{kind}-{number}".encode()).hexdigest()[:12]


def level_for(visits: np.ndarray) -> np.ndarray:
    """Przypisuje numer poziomu z P.LEVELS na podstawie wizyt z ostatnich 90 dni."""
    return np.where(visits >= P.LEVELS[0][1], 0, np.where(visits >= P.LEVELS[1][1], 1, 2))


class Members:
    """Klienci programu lojalnościowego i historia ich wizyt."""

    def __init__(self, stores: pd.DataFrame, n_days: int, scale: float, rng: np.random.Generator):
        n = max(int(P.N_CUSTOMERS * scale), 160)
        self.stores, self.n = stores, n
        traffic = stores.avg_receipts_per_day.to_numpy() * stores.store_type.map(P.MEMBER_SHARE).to_numpy()
        self.home = rng.choice(len(stores), n, p=traffic / traffic.sum())
        self.activity = rng.gamma(0.9, 1.0, n) + 0.05
        at_start = rng.random(n) < P.MEMBERS_AT_START
        self.joined = np.where(at_start, -rng.integers(1, 700, n), rng.integers(0, n_days - 30, n))
        stay = rng.exponential(900, n).astype(int) + 60
        self.left = np.where(self.joined < 0, 0, self.joined) + stay
        city = stores.city.to_numpy()
        self.pool_weight = np.array([np.where(self.home == s, 1.0, np.where(city[self.home] == city[s], 0.09, 0.0))
                                     for s in range(len(stores))]) * self.activity
        # Historia 90 dni przed 1.01.2024 potrzebna do pierwszego poziomu.
        self.visits = np.zeros((n, P.LEVEL_WINDOW_DAYS + n_days), dtype=np.uint8)
        rate = 0.075 * self.activity[:, None] * (self.joined < 0)[:, None]
        self.visits[:, :P.LEVEL_WINDOW_DAYS] = rng.poisson(np.repeat(rate, P.LEVEL_WINDOW_DAYS, axis=1))
        self.level = np.full(n, 2)
        self.history: list[tuple[int, int, int]] = [(c, int(j), 2) for c, j in enumerate(self.joined) if j >= 0]
        self.tokens = np.array([token("klient", c) for c in range(n)])

    def update_levels(self, day: int) -> None:
        """Przelicza poziomy pierwszego dnia miesiąca i zapisuje tylko zmiany."""
        window = self.visits[:, day:day + P.LEVEL_WINDOW_DAYS].sum(axis=1)
        new = level_for(window)
        active = self.joined < day if day else self.joined < 0
        changed = active & ((new != self.level) | (day == 0))
        self.history += [(int(c), day, int(new[c])) for c in np.flatnonzero(changed)]
        self.level[changed] = new[changed]

    def draw(self, store: int, day: int, k: int, rng: np.random.Generator) -> np.ndarray:
        """Losuje klientów danego dnia bez powtórzeń, częściej tych bardziej aktywnych."""
        w = self.pool_weight[store] * ((self.joined <= day) & (self.left > day))
        k = min(k, int((w > 0).sum()))
        chosen = rng.choice(self.n, k, replace=False, p=w / w.sum()) if k else np.empty(0, int)
        self.visits[chosen, P.LEVEL_WINDOW_DAYS + day] += 1
        return chosen

    def frames(self, dates: pd.Series, rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Zwraca tabele klienci i poziomy_klientow z wymyślonymi danymi osobowymi."""
        female = rng.random(self.n) < 0.58
        first = np.where(female, rng.choice(FEMALE, self.n), rng.choice(MALE, self.n))
        last = rng.choice(SURNAMES, self.n)
        last = np.array([x[:-1] + "a" if f and x.endswith("ski") else x for x, f in zip(last, female, strict=True)])
        types = self.stores.store_type.to_numpy()[self.home]
        age = np.where(types == "kampus", rng.normal(24, 5, self.n), rng.normal(38, 12, self.n)).clip(17, 79).astype(int)
        start = pd.Timestamp(dates.iloc[0])
        customers = pd.DataFrame({
            "customer_id": [f"C{i:05d}" for i in range(1, self.n + 1)],
            "first_name": first, "last_name": last,
            "email": [f"{a}.{b}{i}@example.com".lower().translate(ASCII) for i, (a, b) in enumerate(zip(first, last, strict=True), 1)],
            "birth_year": (2024 - age).astype(str),
            "city": self.stores.city.to_numpy()[self.home],
            "registered_at": [(start + pd.Timedelta(days=int(j))).date().isoformat() for j in self.joined],
        })
        levels = pd.DataFrame([(f"C{c + 1:05d}", dates.iloc[d], P.LEVELS[lv][0]) for c, d, lv in self.history],
                              columns=["customer_id", "valid_from", "loyalty_level"])
        return customers, levels.sort_values(["customer_id", "valid_from"], ignore_index=True)


def build_employees(stores: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Tworzy po sześć osób w każdym lokalu: kierownik zmiany i bariści."""
    rows = []
    for s in stores.itertuples():
        for k in range(6):
            female = rng.random() < 0.6
            last = str(rng.choice(SURNAMES))
            if female and last.endswith("ski"):
                last = last[:-1] + "a"
            hired = pd.Timestamp("2021-01-01") + pd.Timedelta(days=int(rng.integers(0, 1050)))
            rows.append((f"E{len(rows) + 1:03d}", str(rng.choice(FEMALE if female else MALE)), last,
                         "kierownik zmiany" if k == 0 else "barista", s.store_id, hired.date().isoformat()))
    return pd.DataFrame(rows, columns=["employee_id", "first_name", "last_name", "position", "store_id", "hired_at"])
