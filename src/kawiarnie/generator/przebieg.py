"""Symulacja sprzedaży i magazynu dzień po dniu oraz zapis plików do data/raw."""

from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd

from kawiarnie.config import RAW
from kawiarnie.generator import parametry as P
from kawiarnie.generator.bledy import inject_errors
from kawiarnie.generator.kalibracja import measure
from kawiarnie.generator.klienci import Members, build_employees, token
from kawiarnie.generator.slowniki import World, expected_receipts, load_world
from kawiarnie.magazyn import (
    DURABLE_SHELF_LIFE,
    HISTORY_WEEKS,
    SCALE,
    Batches,
    cover_days,
    order_quantity,
    parse_delivery_days,
)

log = logging.getLogger(__name__)
PART_OF_HOUR = np.array([0] * 11 + [1] * 3 + [2] * 4 + [3] * 6)


def _cumulative(weights: np.ndarray) -> np.ndarray:
    return np.cumsum(weights) / weights.sum()


def _open_hours(store) -> tuple[int, int]:
    return int(store.open_from[:2]), int(store.open_to[:2])


class Simulation:
    """Stan symulacji: słowniki, klienci, zapasy i historia zużycia."""

    def __init__(self, scale: float, seed: int):
        self.rng = np.random.default_rng(seed)
        self.scale = scale
        self.w: World = load_world()
        w = self.w
        self.mu = expected_receipts(w) * scale
        self.n_days, self.n_stores = self.mu.shape
        self.n_prod, self.n_ingr = w.recipe.shape
        self.weekday = pd.to_datetime(w.calendar.full_date).dt.day_of_week.to_numpy()
        self.members = Members(w.stores, self.n_days, scale, np.random.default_rng(seed + 1))
        self.employees = build_employees(w.stores, np.random.default_rng(seed + 2))
        self.staff = [self.employees.employee_id[self.employees.store_id == s].to_numpy() for s in w.stores.store_id]
        self.temperature = w.products.temperature.fillna("").to_numpy()
        self.category = w.products.category_name.to_numpy()
        p_ix = {p: n for n, p in enumerate(w.products.product_id)}
        self.group = {g: np.zeros(self.n_prod) for g in P.GROUPS}
        for g, items in P.GROUPS.items():
            for pid, weight in items.items():
                self.group[g][p_ix[pid]] = weight
        self.popularity = sum(v / v.sum() for v in self.group.values())
        regular_rng = np.random.default_rng(seed + 3)
        n_reg = max(int(P.REGULARS_PER_STORE * scale), 30)
        self.regular_cum = [_cumulative(regular_rng.gamma(0.6, 1.0, n_reg)) for _ in range(self.n_stores)]
        self.regular_tokens = [np.array([token(f"stały-{s}", c) for c in range(n_reg)]) for s in range(self.n_stores)]
        self.one_time = 0
        self.events: dict[tuple[int, int], list] = {}
        dates = pd.Index(w.calendar.full_date)
        self.juwenalia = np.zeros((self.n_days, self.n_stores), bool)
        for e in w.events.itertuples():
            a, b, s = dates.get_loc(e.date_from), dates.get_loc(e.date_to), w.stores.index[w.stores.store_id == e.store_id][0]
            if e.event_type == "juwenalia":
                self.juwenalia[a:b + 1, s] = True
            elif e.event_type == "zamówienie firmowe":
                self.events.setdefault((a, s), []).append((p_ix[e.product_id], int(e.quantity)))
        self._init_stock(seed)

    # --- popyt ---------------------------------------------------------------
    def hour_weights(self, d: int, s: int) -> np.ndarray:
        """Profil godzin lokalu z uwzględnieniem weekendu, Wigilii i Juwenaliów."""
        store = self.w.stores.iloc[s]
        table = P.WEEKEND_HOURS if self.weekday[d] >= 5 and store.store_type in P.WEEKEND_HOURS else P.HOURS
        h = np.zeros(24)
        for hour, weight in table[store.store_type].items():
            h[hour] = weight
        start, end = _open_hours(store)
        if self.w.calendar.full_date[d][5:] == "12-24":
            end = 14
        h[:start] = 0
        h[end:] = 0
        if self.juwenalia[d, s]:
            h[16:] *= 2.4
        return h

    def demand(self, d: int, s: int, rng: np.random.Generator) -> dict[str, np.ndarray]:
        """Losuje paragony jednego dnia i lokalu: godzinę, cel wizyty, klienta i produkty."""
        w, store = self.w, self.w.stores.iloc[s]
        lam = self.mu[d, s] * rng.gamma(1 / P.DAY_NOISE**2, P.DAY_NOISE**2)
        n = int(rng.poisson(lam))
        hours = np.sort(rng.choice(24, n, p=(h := self.hour_weights(d, s)) / h.sum()))
        minute = np.sort(hours * 60 + rng.integers(0, 60, n))
        part = PART_OF_HOUR[minute // 60]
        t_max = w.weather.loc[(store.city, w.calendar.full_date[d]), "temperature_2m_max"]
        member = rng.random(n) < P.MEMBER_SHARE[store.store_type] * (0.90 + 0.20 * d / self.n_days)

        cum = np.zeros((4, 2, len(P.PURPOSES)))
        for m in range(2):
            for k, name in enumerate(P.PURPOSES):
                v = np.array(P.PURPOSE_BY_PART[name]) * P.PURPOSE_BY_STORE[store.store_type].get(name, 1.0)
                if name == "ochłoda":
                    v = v * (1 + 0.10 * max(t_max - 18, 0)) * max(1 - 0.05 * max(8 - t_max, 0), 0.35)
                    v = v * (2.0 if self.juwenalia[d, s] else 1.0)
                cum[:, m, k] = v * (P.PURPOSE_MEMBER.get(name, 1.0) if m else 1.0)
        cum = np.cumsum(cum, axis=2) / cum.sum(axis=2, keepdims=True)
        purpose = (rng.random(n)[:, None] > cum[part, member.astype(int)]).sum(axis=1)

        factor = P.weather_weights(self.temperature, self.category, t_max) * w.available[d]
        factor = factor * (1 + P.PROMO_ELASTICITY * w.discount[d, s])
        rec, prod = [], []
        for k, name in enumerate(P.PURPOSES):
            idx = np.flatnonzero(purpose == k)
            for g, chance in P.SLOTS[name]:
                lift = 1.0
                if chance < 1:
                    # Promocja i pogoda zmieniają też to, jak często klient sięga po daną grupę produktów.
                    lift = float((self.group[g] * factor).sum() / (self.group[g] * w.available[d]).sum())
                    lift = 1 + 0.6 * (lift - 1)
                c = np.where(member[idx], min(chance * P.MEMBER_SLOT_BONUS, 1.0), chance) * lift
                hit = idx[rng.random(len(idx)) < c]
                rec.append(hit)
                prod.append(np.searchsorted(_cumulative(self.group[g] * factor), rng.random(len(hit))))
        extra = np.flatnonzero(rng.random(n) < P.EXTRA_ITEM)
        rec.append(extra)
        prod.append(np.searchsorted(_cumulative(self.popularity * factor), rng.random(len(extra))))
        rec_a, prod_a = np.concatenate(rec), np.concatenate(prod)
        key, qty = np.unique(rec_a * self.n_prod + prod_a, return_counts=True)
        qty = qty + (rng.random(len(key)) < P.SECOND_PIECE)
        return {"minute": minute, "purpose": purpose, "member": member, "rec": key // self.n_prod, "prod": key % self.n_prod, "qty": qty}

    # --- magazyn --------------------------------------------------------------
    def _init_stock(self, seed: int) -> None:
        ing = self.w.ingredients
        self.schedule = [parse_delivery_days(x) for x in ing.delivery_days]
        self.shelf = ing.shelf_life_days.to_numpy()
        self.pack = (ing.pack_size * SCALE).round().astype(int).to_numpy()
        self.batches = [[Batches(int(x)) for x in self.shelf] for _ in range(self.n_stores)]
        self.pending = np.ones((self.n_stores, self.n_ingr), bool)
        shape = (self.n_days, self.n_stores, self.n_ingr)
        self.stock = {k: np.zeros(shape, dtype=np.int64) for k in ("opening", "delivery", "usage", "waste", "closing")}
        self.stockout = np.full(shape, -1, dtype=np.int16)
        # Historia zużycia sprzed 2024 r.: cztery tygodnie popytu wylosowane osobnym generatorem.
        warm = np.random.default_rng(seed + 4)
        self.history = np.zeros((self.n_stores, 7, HISTORY_WEEKS, self.n_ingr))
        for s in range(self.n_stores):
            for d in range(7, 7 + 7 * HISTORY_WEEKS):
                x = self.demand(d, s, warm)
                self._remember(s, self.weekday[d], x["qty"] @ self.w.recipe[x["prod"]])
            daily = self.history[s].mean(axis=(0, 1))
            for i in range(self.n_ingr):
                if self.shelf[i] >= DURABLE_SHELF_LIFE:
                    packs = int(np.ceil(max(daily[i] * 10, 1) / self.pack[i]))
                    self.batches[s][i].deliver(packs * self.pack[i], 0)

    def _remember(self, s: int, weekday: int, usage: np.ndarray) -> None:
        self.history[s, weekday] = np.roll(self.history[s, weekday], -1, axis=0)
        self.history[s, weekday, -1] = usage

    def deliver(self, d: int, s: int) -> None:
        """Rano: przyjęcie dostaw zamówionych według średniego zużycia z czterech tygodni."""
        mean = self.history[s].mean(axis=1)
        for i in range(self.n_ingr):
            if self.weekday[d] not in self.schedule[i] and not self.pending[s, i]:
                continue
            expected = sum(mean[self.weekday[x], i] for x in cover_days(d, self.weekday, self.schedule[i]))
            b = self.batches[s][i]
            q = order_quantity(expected, b.total, self.pack[i], mean[:, i].mean(), int(self.shelf[i]))
            b.deliver(q, d)
            self.stock["delivery"][d, s, i] = q
            self.pending[s, i] = False

    def sell(self, d: int, s: int, x: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        """Realizuje popyt po kolei. Gdy brakuje surowca, klient bierze zamiennik albo rezygnuje z pozycji."""
        recipe = self.w.recipe
        avail = np.array([b.total for b in self.batches[s]])
        if (x["qty"] @ recipe[x["prod"]] <= avail).all():
            return x
        prod, qty, rec, keep = x["prod"].copy(), x["qty"], x["rec"], np.ones(len(x["prod"]), bool)
        baskets: dict[int, set[int]] = {}
        for r, p in zip(rec, prod, strict=True):
            baskets.setdefault(int(r), set()).add(int(p))
        for n in range(len(prod)):
            need = recipe[prod[n]] * qty[n]
            short = need > avail
            if short.any():
                m = x["minute"][rec[n]]
                for i in np.flatnonzero(short):
                    if self.stockout[d, s, i] < 0:
                        self.stockout[d, s, i] = m
                sub = self._substitute(d, s, int(prod[n]), int(qty[n]), avail, baskets[int(rec[n])])
                if sub is None:
                    keep[n] = False
                    continue
                prod[n] = sub
                baskets[int(rec[n])].add(sub)
                need = recipe[sub] * qty[n]
            avail = avail - need
        return {**x, "prod": prod[keep], "qty": qty[keep], "rec": rec[keep]}

    def _substitute(self, d: int, s: int, p: int, q: int, avail: np.ndarray, basket: set[int]) -> int | None:
        if self.rng.random() >= P.SUBSTITUTE_SHARE:
            return None
        ok = (self.category == self.category[p]) & self.w.available[d] & (self.w.recipe * q <= avail).all(axis=1)
        ok[list(basket)] = False
        w = self.popularity * ok
        return int(np.searchsorted(_cumulative(w), self.rng.random())) if w.sum() > 0 else None

    # --- przebieg ---------------------------------------------------------------
    def run(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Przechodzi przez wszystkie dni i zwraca paragony, pozycje oraz dzienny magazyn."""
        receipts, lines, next_id = [], [], 1
        first_of_month = [i for i, x in enumerate(self.w.calendar.full_date) if x.endswith("-01")]
        for d in range(self.n_days):
            if d in first_of_month:
                self.members.update_levels(d)
            for s in range(self.n_stores):
                for k in range(self.n_ingr):
                    self.stock["opening"][d, s, k] = self.batches[s][k].total
                usage = np.zeros(self.n_ingr, dtype=np.int64)
                if self.mu[d, s] > 0:
                    self.deliver(d, s)
                    x = self.sell(d, s, self.demand(d, s, self.rng))
                    usage = x["qty"] @ self.w.recipe[x["prod"]]
                    self._remember(s, self.weekday[d], usage)
                    r, li = self._documents(d, s, x, next_id)
                    receipts.append(r)
                    lines.append(li)
                    next_id += len(r["receipt_id"])
                    for p, q in self.events.get((d, s), []):
                        usage = usage + self._company_order(d, s, p, q, next_id, receipts, lines)
                        next_id += 1
                else:
                    self.pending[s] = True
                self._close_day(d, s, usage)
        return self._sales_frames(receipts, lines) + (self._stock_frame(),)

    def _company_order(self, d: int, s: int, p: int, q: int, rid: int, receipts: list, lines: list) -> np.ndarray:
        """Zamówienie firmowe: jedna duża pozycja, towar zamówiony wcześniej osobną dostawą."""
        need = self.w.recipe[p] * q
        for i in np.flatnonzero(need):
            self.batches[s][i].deliver(int(need[i]), d)
            self.stock["delivery"][d, s, i] += need[i]
        receipts.append({"receipt_id": np.array([rid]), "d": np.array([d]), "s": np.array([s]), "minute": np.array([10 * 60 + 5]),
                         "employee_id": self.staff[s][:1], "customer": np.array([-1]), "payment_id": np.array(["Z1"]),
                         "channel_id": np.array(["K2"]), "card_token": np.array([token("firma", rid)])})
        disc, promo = self.w.discount[d, s, p], self.w.promotion[d, s, p]
        lines.append({"receipt_id": np.array([rid]), "line_no": np.array([1]), "p": np.array([p]), "quantity": np.array([q]),
                      "unit_price": np.array([self.w.price[d, p]]), "discount": np.array([disc]), "promo": np.array([promo])})
        return need

    def _documents(self, d: int, s: int, x: dict, next_id: int) -> tuple[dict, dict]:
        """Nadaje numery paragonów i dopisuje klienta, płatność, kanał, obsługę oraz rabat."""
        rng, w = self.rng, self.w
        alive, rec = np.unique(x["rec"], return_inverse=True)
        n = len(alive)
        member_idx = np.flatnonzero(x["member"][alive])
        chosen = self.members.draw(s, d, len(member_idx), rng)
        customer = np.full(n, -1)
        customer[rng.permutation(member_idx)[:len(chosen)]] = chosen
        payment = rng.choice(list(P.PAYMENTS), n, p=list(P.PAYMENTS.values()))
        by_card = np.isin(payment, list(P.CARD_PAYMENTS))
        regular = self.regular_tokens[s][np.searchsorted(self.regular_cum[s], rng.random(n))]
        single = rng.random(n) < P.ONE_TIME_SHARE
        tokens = np.where(customer >= 0, self.members.tokens[customer], regular).astype(object)
        for k in np.flatnonzero(single & (customer < 0) & by_card):
            self.one_time += 1
            tokens[k] = token("jednorazowa", self.one_time)
        tokens[~by_card] = ""
        cum = np.cumsum([P.CHANNELS[name] for name in P.PURPOSES], axis=1)
        channel = (rng.random(n)[:, None] > cum[x["purpose"][alive]]).sum(axis=1).clip(max=3)
        shift = rng.permutation(self.staff[s])[:4]
        minute = x["minute"][alive]
        employee = shift[np.where(minute < 14 * 60, 0, 2) + rng.integers(0, 2, n)]

        p, q = x["prod"], x["qty"]
        club = np.array([lv[2] for lv in P.LEVELS])[self.members.level[customer]] * (customer >= 0)
        club_promo = np.array([len(w.promotions) - 1, len(w.promotions) - 2, -1])[self.members.level[customer]]
        disc, promo = w.discount[d, s, p], w.promotion[d, s, p]
        use_club = club[rec] > disc
        order = np.arange(len(rec)) - np.searchsorted(rec, rec) + 1
        ids = next_id + np.arange(n)
        return (
            {"receipt_id": ids, "d": np.full(n, d), "s": np.full(n, s), "minute": minute, "employee_id": employee,
             "customer": customer, "payment_id": payment, "channel_id": np.array(["K1", "K2", "K3", "K4"])[channel], "card_token": tokens},
            {"receipt_id": ids[rec], "line_no": order, "p": p, "quantity": q, "unit_price": w.price[d, p],
             "discount": np.where(use_club, club[rec], disc), "promo": np.where(use_club, club_promo[rec], promo)},
        )

    def _close_day(self, d: int, s: int, usage: np.ndarray) -> None:
        """Wieczorem: zdjęcie zużycia z partii FIFO i odpisanie przeterminowanych partii."""
        for i, b in enumerate(self.batches[s]):
            b.use(int(usage[i]))
            self.stock["waste"][d, s, i] = b.expire(d)
            self.stock["closing"][d, s, i] = b.total
        self.stock["usage"][d, s] = usage

    def _sales_frames(self, receipts: list, lines: list) -> tuple[pd.DataFrame, pd.DataFrame]:
        w = self.w
        r = pd.DataFrame({k: np.concatenate([x[k] for x in receipts]) for k in receipts[0]})
        r["sold_at"] = w.calendar.full_date.to_numpy()[r.d] + pd.Series([f" {m // 60:02d}:{m % 60:02d}" for m in r.minute])
        r["store_id"] = w.stores.store_id.to_numpy()[r.s]
        r["customer_id"] = [f"C{c + 1:05d}" if c >= 0 else "" for c in r.customer]
        li = pd.DataFrame({k: np.concatenate([x[k] for x in lines]) for k in lines[0]})
        li["product_id"] = w.products.product_id.to_numpy()[li.p]
        li["discount_amount"] = (li.unit_price * li.quantity * li.discount + 1e-9).round(2)
        li["promotion_id"] = np.append(w.promotions.promotion_id.to_numpy(), "")[li.promo.where(li.discount > 0, -1)]
        return (
            r[["receipt_id", "store_id", "sold_at", "employee_id", "customer_id", "payment_id", "channel_id", "card_token"]],
            li[["receipt_id", "line_no", "product_id", "quantity", "unit_price", "discount_amount", "promotion_id"]],
        )

    def _stock_frame(self) -> pd.DataFrame:
        d, s, i = (x.ravel() for x in np.indices(self.stockout.shape))
        out = pd.DataFrame({
            "date": self.w.calendar.full_date.to_numpy()[d],
            "store_id": self.w.stores.store_id.to_numpy()[s],
            "ingredient_id": self.w.ingredients.ingredient_id.to_numpy()[i],
        })
        for k in ("opening", "delivery", "usage", "waste", "closing"):
            out[f"{k}_qty"] = self.stock[k].ravel() / SCALE
        m = self.stockout.ravel()
        out["stockout_time"] = np.where(m >= 0, [f"{x // 60:02d}:{x % 60:02d}" for x in np.maximum(m, 0)], "")
        return out


def _events_frame(w: World) -> pd.DataFrame:
    """Lista zdarzeń z założeń, dni zamkniętych i dni najgorętszych według Open-Meteo."""
    base = w.events.copy()
    rows = []
    for c in w.calendar[w.calendar.is_closed == 1].itertuples():
        rows.append(("dzień zamknięty", c.holiday_name, "wszystkie", c.full_date, c.full_date, "Wszystkie lokale zamknięte z powodu święta"))
    hot = w.weather.reset_index().sort_values("temperature_2m_max", ascending=False).groupby("city").head(2)
    for h in hot.sort_values(["date", "city"]).itertuples():
        value = f"{h.temperature_2m_max:.1f}".replace(".", ",")
        rows.append(("upał", f"Upał, {h.city}", "wszystkie w mieście", h.date, h.date,
                     f"Temperatura maksymalna {value} stopnia według Open-Meteo, większa sprzedaż napojów zimnych"))
    extra = pd.DataFrame(rows, columns=["event_type", "event_name", "store_id", "date_from", "date_to", "description"])
    out = pd.concat([base, extra], ignore_index=True).sort_values(["date_from", "event_name"], ignore_index=True)
    out["quantity"] = out.quantity.astype("Int64")
    out.insert(0, "event_id", [f"Z{i:03d}" for i in range(1, len(out) + 1)])
    return out


def generate(scale: float = 1.0, seed: int = 2025) -> dict[str, pd.DataFrame]:
    """Tworzy komplet plików CSV w data/raw i dziennik podłożonych błędów."""
    sim = Simulation(scale, seed)
    w = sim.w
    receipts, lines, stock = sim.run()
    customers, levels = sim.members.frames(w.calendar.full_date, np.random.default_rng(seed + 5))
    clean = {
        "paragony": receipts, "pozycje_paragonow": lines, "magazyn_dzienny": stock,
        "klienci": customers, "poziomy_klientow": levels,
        "produkty": w.products.drop(columns="price_2024_01_01"), "cennik": w.price_list,
        "surowce": w.ingredients.drop(columns="unit_cost"), "koszty_surowcow": w.cost_list,
        "receptury": pd.read_csv(RAW.parent / "slowniki" / "receptury.csv"), "lokale": w.stores.drop(columns="avg_receipts_per_day"),
        "pracownicy": sim.employees, "promocje": w.promotions,
        "kanaly": pd.read_csv(RAW.parent / "slowniki" / "kanaly.csv"), "platnosci": pd.read_csv(RAW.parent / "slowniki" / "platnosci.csv"),
        "kalendarz": w.calendar, "zdarzenia": _events_frame(w),
    }  # fmt: skip
    dirty, journal = inject_errors(clean, w.price_list, np.random.default_rng(seed + 6))
    RAW.mkdir(parents=True, exist_ok=True)
    for name, df in {**dirty, "_dziennik_bledow": journal}.items():
        df.to_csv(RAW / f"{name}.csv", sep=";", index=False, encoding="utf-8", lineterminator="\n")
    results = {"skala": scale, "seed": seed, "wskazniki": measure(clean)}
    (RAW / "_kalibracja.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Generator: %d paragonów, %d pozycji, %d wierszy magazynu, %d podłożonych błędów",
             len(receipts), len(lines), len(stock), len(journal))
    return clean
