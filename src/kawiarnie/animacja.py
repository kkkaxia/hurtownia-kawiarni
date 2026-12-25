"""Animacja symulatora zamówień: straty i braki dzień po dniu przy dwóch sposobach zamawiania.

    python -m kawiarnie.animacja            rysuje docs/symulacja.gif z pliku docs/symulacja_dzienna.csv
    python -m kawiarnie.animacja --z-bazy   najpierw zapisuje ten plik od nowa z tabeli dw.dm_order_simulation

Plik CSV pochodzi z tego samego uruchomienia co raport Power BI i docs/liczby.json. Każda klatka to jeden dzień
symulacji, wartości między dniami nie są dorabiane.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

from kawiarnie import styl_animacji as styl
from kawiarnie.config import DOCS
from kawiarnie.liczby import change, pl

DANE, GIF = DOCS / "symulacja_dzienna.csv", DOCS / "symulacja.gif"
MIARY = {"straty": ("waste", styl.NIEBIESKI), "braki": ("shortage", styl.POMARANCZOWY)}
WIDTH, HEIGHT, DPI = 900, 520, 100
PIERWSZA, DZIEN, ZMIANA, OSTATNIA = 1500, 60, 1200, 3000  # czas klatek w milisekundach
MIESIACE = {10: "października", 11: "listopada", 12: "grudnia"}

DAILY_SQL = """
SELECT d.full_date,
       sum(m.waste_value) FILTER (WHERE m.policy = 'obecny sposób') AS waste_current,
       sum(m.waste_value) FILTER (WHERE m.policy = 'według prognozy') AS waste_forecast,
       sum(m.shortage_value) FILTER (WHERE m.policy = 'obecny sposób') AS shortage_current,
       sum(m.shortage_value) FILTER (WHERE m.policy = 'według prognozy') AS shortage_forecast
FROM dw.dm_order_simulation m JOIN dw.dim_date d USING (date_key)
GROUP BY d.full_date ORDER BY d.full_date
"""


def running_totals(daily: pd.DataFrame) -> pd.DataFrame:
    """Sumy od pierwszego dnia oraz różnice: według prognozy minus obecny sposób."""
    out = daily.set_index("full_date").cumsum().round(2)
    for name, _ in MIARY.values():
        out[f"{name}_diff"] = (out[f"{name}_forecast"] - out[f"{name}_current"]).round(2)
    return out


def more_shortages_from(totals: pd.DataFrame) -> int:
    """Numer dnia, od którego suma braków według prognozy jest już stale większa niż przy obecnym sposobie."""
    not_more = np.flatnonzero(totals.shortage_diff.to_numpy() <= 0)
    first = int(not_more[-1]) + 1 if len(not_more) else 0
    if first == len(totals) or totals.waste_diff.iloc[-1] >= 0:
        raise ValueError("Te dane nie pasują do tytułu animacji: prognoza ma dać mniej strat i więcej braków niż obecny sposób.")
    return first


def day_name(date: pd.Timestamp) -> str:
    """Data zapisana słownie, np. 5 grudnia."""
    return f"{date.day} {MIESIACE[date.month]}"


def shown_at_the_end(totals: pd.DataFrame) -> dict[str, str]:
    """Liczby z ostatniej klatki. Trafiają też do komentarza w pliku GIF."""
    last, out = totals.iloc[-1], {}
    for label, (name, _) in MIARY.items():
        now, forecast = last[f"{name}_current"], last[f"{name}_forecast"]
        out |= {f"{label} obecnie": pl(now), f"{label} według prognozy": pl(forecast), f"{label} zmiana": change(100 * (forecast / now - 1))}
    return out | {"więcej braków od": day_name(totals.index[more_shortages_from(totals)])}


def _difference(ax: plt.Axes, totals: pd.DataFrame, day: int) -> None:
    """Różnica między sposobami od 1 października do wybranego dnia."""
    x = np.arange(day + 1)
    ends = {}
    for label, (name, color) in MIARY.items():
        values = totals[f"{name}_diff"].to_numpy()[: day + 1]
        ax.plot(x, values, color=color, linewidth=2.6)
        ax.plot(day, values[-1], "o", color=color, markeredgecolor=styl.PAPIER, markeredgewidth=1.5, markersize=9, zorder=4)
        ends[label] = float(values[-1])
    # Napisy przy końcach linii nie mogą na siebie nachodzić, gdy różnice są podobne.
    low, high = sorted(ends, key=ends.get)
    middle, gap = (ends[low] + ends[high]) / 2, max(ends[high] - ends[low], 170)
    for label, y in ((low, middle - gap / 2), (high, middle + gap / 2)):
        ax.text(day + 1.6, y, f"{label} {'+' if ends[label] > 0 else ''}{pl(ends[label])} zł", color=MIARY[label][1], fontsize=13,
                fontweight="semibold", va="center_baseline", zorder=3,
                bbox={"boxstyle": "square,pad=0.1", "facecolor": styl.PAPIER, "edgecolor": "none"})
    change_day = more_shortages_from(totals)
    if day >= change_day:
        ax.plot([change_day] * 2, [0, 270], color=styl.ATRAMENT, linewidth=1)
        ax.text(change_day, 300, f"od {day_name(totals.index[change_day])} braków jest więcej", fontsize=11.5, ha="right")
    ax.axhline(0, color=styl.ATRAMENT, linewidth=1, zorder=1)
    ax.set(xlim=(-1, len(totals) + 19), ylim=(-1300, 650))
    ax.set_yticks([-1000, -500, 0, 500], ["-1 000 zł", "-500 zł", "0 zł", "+500 zł"])
    marked = [i for i, d in enumerate(totals.index) if d.day in (1, 15) or i == len(totals) - 1]
    ax.set_xticks(marked, [f"{totals.index[i]:%d.%m}" for i in marked])
    ax.grid(axis="y", color=styl.SIATKA, linewidth=0.8)
    ax.spines[:].set_visible(False)


def _sums(fig: plt.Figure, left: float, label: str, totals: pd.DataFrame, day: int) -> None:
    """Suma strat albo braków przy obu sposobach i zmiana w procentach."""
    name, color = MIARY[label]
    now, forecast = totals[f"{name}_current"].iloc[day], totals[f"{name}_forecast"].iloc[day]
    fig.text(left + 0.004, 0.205, f" {label} razem ", fontfamily=styl.MONO, fontsize=11,
             bbox={"boxstyle": "square,pad=0.25", "facecolor": styl.ZOLTY, "edgecolor": "none"})
    ax = fig.add_axes((left + 0.095, 0.03, 0.225, 0.14))
    ax.barh([1, 0], [now, forecast], color=[styl.NEUTRALNY, color], height=0.72)
    ax.set(xlim=(0, totals.filter(regex="current|forecast").to_numpy().max() * 1.4), ylim=(-0.5, 1.5))
    for y, value, text in ((1, now, "obecnie"), (0, forecast, "prognoza")):
        ax.text(value, y, f" {pl(value)} zł", fontsize=11.5, va="center_baseline")
        ax.annotate(text, (0, y), xytext=(-6, 0), textcoords="offset points", fontsize=11, color=styl.TEKST2, ha="right", va="center_baseline")
    ax.set_axis_off()
    fig.text(left + 0.45, 0.085, change(100 * (forecast / now - 1)), fontsize=22, fontweight="semibold", color=color, ha="right")


def frame(totals: pd.DataFrame, day: int) -> Image.Image:
    """Jedna klatka: stan na koniec wybranego dnia."""
    fig = plt.figure(figsize=(WIDTH / DPI, HEIGHT / DPI), dpi=DPI)
    fig.text(0.02, 0.925, "Zamawianie według prognozy: mniej strat, ale w grudniu więcej braków", fontsize=17, fontweight="semibold")
    fig.text(0.02, 0.875, "Suma różnic wobec obecnego sposobu od 1 października 2025. Symulacja na danych z generatora, sieć 8 kawiarni jest fikcyjna.",
             fontsize=11, color=styl.TEKST2)
    ax = fig.add_axes((0.085, 0.315, 0.9, 0.53))
    _difference(ax, totals, day)
    fig.text(0.085, 0.335, day_name(totals.index[day]), fontsize=20, fontweight="semibold")
    for left, label in zip((0.02, 0.52), MIARY, strict=True):
        _sums(fig, left, label, totals, day)
    fig.canvas.draw()
    picture = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())).convert("RGB")
    plt.close(fig)
    return picture


def draw(totals: pd.DataFrame, path: Path = GIF) -> list[int]:
    """Zapisuje animację i zwraca czasy klatek w milisekundach."""
    pictures = [frame(totals, day) for day in range(len(totals))]
    times = [ZMIANA if day == more_shortages_from(totals) else DZIEN for day in range(len(totals))]
    # Pierwsza klatka pokazuje wynik, bo część programów wyświetla tylko ją.
    pictures, times = [pictures[-1], *pictures], [PIERWSZA, *times[:-1], OSTATNIA]
    palette = pictures[0].quantize(64, dither=Image.Dither.NONE)
    frames = [p.quantize(palette=palette, dither=Image.Dither.NONE) for p in pictures]
    comment = json.dumps(shown_at_the_end(totals), ensure_ascii=True)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=times, loop=0, comment=comment)
    return times


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m kawiarnie.animacja", description="Rysuje docs/symulacja.gif.")
    parser.add_argument("--z-bazy", action="store_true", help="najpierw zapisz docs/symulacja_dzienna.csv z bazy")
    if parser.parse_args().z_bazy:
        from kawiarnie.config import connect
        from kawiarnie.mining.dane import query

        with connect() as conn:
            query(conn, DAILY_SQL).to_csv(DANE, index=False, float_format="%.2f", lineterminator="\n")
    plt.switch_backend("agg")
    styl.ustaw_styl()
    times = draw(running_totals(pd.read_csv(DANE, parse_dates=["full_date"])))
    print(f"{GIF.name}: {len(times)} klatek, {sum(times) / 1000:.1f} s, {GIF.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
