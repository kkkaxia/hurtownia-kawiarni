"""Kalendarz 2024-2025: święta, niedziele handlowe i okresy roku akademickiego."""

from __future__ import annotations

from datetime import date, timedelta

import holidays
import pandas as pd

from kawiarnie.config import DATE_FROM, DATE_TO

# Źródło: wykazy niedziel handlowych na lata 2024 i 2025 (infor.pl, forsal.pl).
TRADING_SUNDAYS = {
    date(2024, 1, 28), date(2024, 3, 24), date(2024, 4, 28), date(2024, 6, 30),
    date(2024, 8, 25), date(2024, 12, 15), date(2024, 12, 22),
    date(2025, 1, 26), date(2025, 4, 13), date(2025, 4, 27), date(2025, 6, 29),
    date(2025, 8, 31), date(2025, 12, 7), date(2025, 12, 14), date(2025, 12, 21),
}  # fmt: skip

# Źródło: pisma okólne UMCS o organizacji lat akademickich 2023/2024, 2024/2025 i 2025/2026.
# Ten sam kalendarz przyjęto dla kampusu w Lublinie i w Krakowie.
ACADEMIC_PERIODS = [
    (date(2024, 1, 1), date(2024, 1, 7), "ferie świąteczne"),
    (date(2024, 2, 5), date(2024, 2, 18), "sesja"),
    (date(2024, 2, 19), date(2024, 2, 25), "przerwa semestralna"),
    (date(2024, 3, 28), date(2024, 4, 3), "ferie świąteczne"),
    (date(2024, 6, 24), date(2024, 7, 14), "sesja"),
    (date(2024, 7, 15), date(2024, 9, 30), "wakacje letnie"),
    (date(2024, 12, 23), date(2025, 1, 6), "ferie świąteczne"),
    (date(2025, 2, 4), date(2025, 2, 17), "sesja"),
    (date(2025, 2, 18), date(2025, 2, 24), "przerwa semestralna"),
    (date(2025, 4, 17), date(2025, 4, 23), "ferie świąteczne"),
    (date(2025, 6, 23), date(2025, 7, 13), "sesja"),
    (date(2025, 7, 14), date(2025, 9, 30), "wakacje letnie"),
    (date(2025, 12, 22), date(2025, 12, 31), "ferie świąteczne"),
]

MONTHS = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień",
          "wrzesień", "październik", "listopad", "grudzień"]  # fmt: skip
DAYS = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]


def academic_period(d: date) -> str:
    """Zwraca okres roku akademickiego. Poza sesją, przerwami i wakacjami trwają zajęcia."""
    return next((name for a, b, name in ACADEMIC_PERIODS if a <= d <= b), "zajęcia")


def is_closed_day(d: date, holiday_name: str) -> bool:
    """W Nowy Rok, Wielkanoc i 25 grudnia wszystkie lokale są zamknięte."""
    return (d.month, d.day) in {(1, 1), (12, 25)} or holiday_name.startswith("Niedziela Wielkanocna")


def build_calendar() -> pd.DataFrame:
    """Buduje jeden wiersz na dzień. Święta pochodzą z pakietu holidays (od 2025 r. także 24 grudnia)."""
    pl = holidays.country_holidays("PL", years=[2024, 2025, 2026], language="pl")
    rows = []
    for i in range((DATE_TO - DATE_FROM).days + 1):
        d = DATE_FROM + timedelta(days=i)
        name = pl.get(d, "")
        rows.append({
            "full_date": d.isoformat(),
            "month_name": MONTHS[d.month - 1],
            "day_name": DAYS[d.weekday()],
            "is_holiday": int(d in pl),
            "holiday_name": name,
            "is_trading_sunday": int(d in TRADING_SUNDAYS),
            "is_day_before_holiday": int(d + timedelta(days=1) in pl),
            "is_closed": int(is_closed_day(d, name)),
            "academic_period": academic_period(d),
        })
    return pd.DataFrame(rows)
