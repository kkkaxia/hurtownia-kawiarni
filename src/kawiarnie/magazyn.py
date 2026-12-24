"""Magazyn lokalu: partie FIFO z terminem ważności i obecny sposób zamawiania.

Tego samego kodu używa generator danych i symulacja zamówień w analizie przekrojowej.
Ilości są liczbami całkowitymi w jednostkach 0,0001 (np. 0,1 g), dzięki czemu bilans zgadza się co do grama.
"""

from __future__ import annotations

from collections import deque

import numpy as np

SCALE = 10_000
SAFETY_MARGIN = 0.12
DURABLE_SHELF_LIFE = 30
DURABLE_RESERVE_DAYS = 7
HISTORY_WEEKS = 4
WEEKDAYS = {"pon": 0, "wt": 1, "śr": 2, "czw": 3, "pt": 4, "sob": 5, "ndz": 6}


def parse_delivery_days(text: str) -> frozenset[int]:
    """Zamienia zapis „pon,śr,pt” na numery dni tygodnia. „codziennie” to wszystkie dni."""
    if text == "codziennie":
        return frozenset(range(7))
    return frozenset(WEEKDAYS[d.strip()] for d in text.split(","))


def cover_days(day: int, weekdays: np.ndarray, schedule: frozenset[int]) -> list[int]:
    """Zwraca dni, na które musi wystarczyć dostawa: od dziś do dnia przed następną dostawą."""
    days = [day]
    d = day + 1
    while d < len(weekdays) and int(weekdays[d]) not in schedule:
        days.append(d)
        d += 1
    return days


class Batches:
    """Zapas jednego surowca w jednym lokalu, ułożony od najstarszej partii."""

    def __init__(self, shelf_life: int):
        self.shelf_life = shelf_life
        self.items: deque[list[int]] = deque()
        self.total = 0

    def deliver(self, qty: int, day: int) -> None:
        """Dodaje partię, która po shelf_life dniach (licząc dzień dostawy) trafi do strat."""
        if qty > 0:
            self.items.append([qty, day + self.shelf_life - 1])
            self.total += qty

    def use(self, qty: int) -> None:
        """Zużywa surowiec, zaczynając od najstarszej partii."""
        if qty > self.total:
            raise ValueError("zużycie większe niż zapas")
        self.total -= qty
        while qty:
            batch = self.items[0]
            taken = min(qty, batch[0])
            batch[0] -= taken
            qty -= taken
            if not batch[0]:
                self.items.popleft()

    def expire(self, day: int) -> int:
        """Odpisuje partie, których ostatni dzień ważności minął wieczorem. Zwraca stratę."""
        waste = 0
        while self.items and self.items[0][1] <= day:
            waste += self.items.popleft()[0]
        self.total -= waste
        return waste


def weekday_mean(history: list[tuple[int, int]], weekday: int) -> float:
    """Średnie zużycie w tym samym dniu tygodnia z ostatnich czterech otwartych dni."""
    values = [q for w, q in reversed(history) if w == weekday][:HISTORY_WEEKS]
    return float(np.mean(values)) if values else 0.0


def order_quantity(expected: float, stock: int, pack: int, daily_mean: float, shelf_life: int,
                   margin: float = SAFETY_MARGIN) -> int:
    """Liczy zamówienie: oczekiwane zużycie z zapasem minus stan, w górę do pełnych opakowań.

    Surowce trwałe mają dodatkowy zapas minimalny na tydzień, bo dostawa przychodzi raz w tygodniu.
    Zawsze utrzymywane jest co najmniej jedno opakowanie, żeby produkt sezonowy mógł wystartować.
    """
    target = expected * (1 + margin)
    if shelf_life >= DURABLE_SHELF_LIFE:
        target += daily_mean * DURABLE_RESERVE_DAYS
    missing = max(target, pack) - stock
    return int(np.ceil(missing / pack)) * pack if missing > 0 else 0
