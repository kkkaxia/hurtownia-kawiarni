"""Wykresy do notebooków, dokumentacji i slajdów. Każda funkcja pobiera dane z hurtowni i zwraca rysunek."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure

from kawiarnie import styl_wykresow as styl
from kawiarnie.liczby import pl
from kawiarnie.mining.dane import query

TYPES = ("centrum", "kampus", "galeria", "dworzec")
SHORT_MONTHS = ("sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru")


@dataclass(frozen=True)
class Look:
    """Kolory i rozmiar rysunków: osobno dla dokumentacji i dla slajdów."""

    main: str = styl.NIEBIESKI
    accent: str = styl.BURSZTYN
    neutral: str = styl.NEUTRALNY
    bad: str = styl.STRATA
    text: str = styl.TEKST
    cmap: LinearSegmentedColormap = field(default_factory=lambda: styl.SKALA)
    titles: bool = True
    size: tuple[float, float] | None = None
    font: float = 9.5


SLIDE = Look(main="#1C2F7A", accent="#E8A317", neutral="#A6A6A6", bad="#8A2B0E", text="#2A2A2A", titles=False, size=(8.6, 7.3), font=16.5,
             cmap=LinearSegmentedColormap.from_list("slajd", ["#EDEFF7", "#B9C1DF", "#7F8CC0", "#4A5AA0", "#1C2F7A"]))
_look = Look()


@contextmanager
def look(new: Look):
    """Na czas bloku zmienia wygląd wszystkich wykresów."""
    global _look
    old, _look = _look, new
    try:
        size = new.font - 1
        with plt.rc_context({"font.size": new.font, "axes.labelsize": size, "xtick.labelsize": size, "ytick.labelsize": size,
                             "legend.fontsize": size, "axes.titlesize": new.font + 1}):
            yield
    finally:
        _look = old


def _axes(size: tuple[float, float], rows: int = 1, cols: int = 1, **kw):
    if _look.size and cols > 1 and kw.pop("stack_on_slide", False):
        rows, cols = cols, rows
        kw.pop("sharey", None)
    kw.pop("stack_on_slide", None)
    fig, ax = plt.subplots(rows, cols, figsize=_look.size or size, layout="constrained", **kw)
    return fig, ax


def _title(fig: Figure, text: str) -> None:
    if _look.titles:
        fig.suptitle(text, x=0.01, ha="left", fontsize=_look.font + 1.5, fontweight="semibold", color=styl.GRANAT)


def _bar_labels(ax: plt.Axes, y, values, texts, bold=None) -> None:
    span = ax.get_xlim()[1] - ax.get_xlim()[0]
    for i, (yy, v, t) in enumerate(zip(y, values, texts, strict=True)):
        ax.text(v + span * 0.01, yy, t, va="center", ha="left", color=_look.text, fontsize=_look.font - 1, fontweight="bold" if bold and bold[i] else None)


def _horizontal(ax: plt.Axes) -> None:
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.invert_yaxis()


def quality_before_after(conn) -> Figure:
    """Błędy wykryte przed czyszczeniem według reguł, z podziałem na poprawione i odrzucone."""
    d = query(conn, "SELECT rule_code, rule_name, rows_before, rows_fixed, rows_rejected, rows_after FROM staging.etl_quality_report ORDER BY rule_code")
    fig, ax = _axes((7.2, 3.7))
    y = range(len(d))
    rejected = d.rows_rejected > 0
    ax.barh(d.index[~rejected], d.rows_before[~rejected], color=_look.main, height=0.68, label="poprawione")
    ax.barh(d.index[rejected], d.rows_before[rejected], color=_look.accent, height=0.68, label="odrzucone")
    names = d.rule_name
    if _look.size:  # na slajdzie jest mniej miejsca
        names = names.replace({"Powtórzona pozycja paragonu": "Powtórzona pozycja", "Cena z przecinkiem lub dopiskiem zł": "Cena jako tekst", "Cena bez przecinka, np. 1490": "Cena bez przecinka",
                               "Brak płatności lub sprzedawcy": "Brak płatności", "Różne zapisy nazwy miasta": "Różne zapisy miasta", "Brak lub niemożliwy rok urodzenia": "Zły rok urodzenia",
                               "Stan końcowy niezgodny z bilansem": "Zły stan końcowy", "Brakujący dzień w magazynie": "Brakujący dzień"})
    ax.set_yticks(list(y), d.rule_code + "  " + names)
    ax.set_xlim(0, d.rows_before.max() * 1.22)
    _bar_labels(ax, y, d.rows_before, [f"{pl(b)}, po: {pl(a)}" for b, a in zip(d.rows_before, d.rows_after, strict=True)])
    ax.xaxis.set_major_formatter(styl.format_liczby())
    ax.set_xlabel("liczba błędów przed czyszczeniem")
    ax.legend(loc="lower right")
    _horizontal(ax)
    _title(fig, "Błędy w danych przed czyszczeniem i po nim")
    return fig


def monthly_revenue(conn) -> Figure:
    """Miesięczny utarg sieci w dwóch latach."""
    d = query(conn, "SELECT d.year, d.month, sum(f.net_amount) / 1000 AS revenue FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key) GROUP BY 1, 2 ORDER BY 1, 2")
    fig, ax = _axes((7.2, 2.2))
    for year, color in ((2024, _look.neutral), (2025, _look.main)):
        s = d[d.year == year]
        ax.plot(s.month, s.revenue, color=color, marker="o", markersize=5)
        ax.text(12.2, s.revenue.iloc[-1], str(year), va="center", color=_look.text, fontweight="bold")
    ax.set_xticks(range(1, 13), SHORT_MONTHS)
    ax.set_ylim(0, d.revenue.max() * 1.12)
    ax.set_xlim(0.6, 12.9)
    ax.yaxis.set_major_formatter(styl.format_liczby())
    ax.set_ylabel("utarg, tys. zł")
    _title(fig, "Miesięczny utarg sieci w 2024 i 2025 roku")
    return fig


def hours_by_type(conn) -> Figure:
    """Udział godzin w utargu dla czterech typów lokali."""
    d = query(conn, """SELECT l.store_type, t.hour, sum(f.net_amount) AS revenue FROM dw.fact_sales f JOIN dw.dim_location l USING (location_key)
                       JOIN dw.dim_time t USING (time_key) GROUP BY 1, 2""")
    m = d.pivot(index="store_type", columns="hour", values="revenue").reindex(TYPES)
    m = 100 * m.div(m.sum(axis=1), axis=0)
    fig, ax = _axes((7.2, 2.5))
    values = m.T if _look.size else m
    im = ax.pcolormesh(values.to_numpy(), cmap=_look.cmap, edgecolor="white", linewidth=1.5, vmin=0)
    for (i, j), v in pd.DataFrame(values.to_numpy()).stack().dropna().items():
        dark = v > 0.55 * im.norm.vmax
        ax.text(j + 0.5, i + 0.5, pl(v, 0) if not _look.size else pl(v, 1), ha="center", va="center", color="white" if dark else _look.text, fontsize=_look.font - 1.5)
    ax.set_xticks([x + 0.5 for x in range(values.shape[1])], [str(c) for c in values.columns])
    ax.set_yticks([x + 0.5 for x in range(values.shape[0])], [str(i) for i in values.index])
    ax.invert_yaxis()
    ax.grid(visible=False)
    ax.set_xlabel("" if _look.size else "godzina")
    if _look.size:
        ax.set_ylabel("godzina")
        ax.xaxis.tick_top()
    _title(fig, "Udział godziny w utargu typu lokalu, %")
    return fig


def weekday_by_type(conn) -> Figure:
    """Średni dzienny utarg lokalu według dnia tygodnia."""
    d = query(conn, """SELECT store_type, day_of_week, avg(revenue) AS revenue FROM (
                         SELECT l.store_type, l.location_key, d.date_key, d.day_of_week, sum(f.net_amount) AS revenue
                         FROM dw.fact_sales f JOIN dw.dim_location l USING (location_key) JOIN dw.dim_date d USING (date_key) GROUP BY 1, 2, 3, 4) x
                       GROUP BY 1, 2""")
    fig, axes = _axes((7.2, 2.6), 1, 4, sharey=True)
    for ax, t in zip(axes, TYPES, strict=True):
        s = d[d.store_type == t].set_index("day_of_week").revenue.reindex(range(1, 8))
        ax.bar(s.index, s, color=[_look.accent if v == s.max() else _look.main for v in s], width=0.72)
        ax.text(s.idxmax(), s.max() * 1.02, pl(s.max()), ha="center", va="bottom", fontsize=_look.font - 1.5, color=_look.text)
        ax.set_xticks(range(1, 8), ("pn", "wt", "śr", "cz", "pt", "sb", "nd"), fontsize=_look.font - 2)
        ax.set_title(t)
        ax.yaxis.set_major_formatter(styl.format_liczby())
    axes[0].set_ylabel("utarg dzienny, zł")
    _title(fig, "Średni dzienny utarg lokalu według dnia tygodnia")
    return fig


UNUSUAL_SQL = """
WITH daily AS (
    SELECT d.full_date, d.day_of_week, l.store_id, l.store_name, sum(f.net_amount) AS revenue, max(f.quantity) AS largest_line
    FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key) JOIN dw.dim_location l USING (location_key) GROUP BY 1, 2, 3, 4
),
typical AS (
    SELECT store_id, day_of_week, date_trunc('quarter', full_date) AS quarter, percentile_cont(0.5) WITHIN GROUP (ORDER BY revenue) AS median
    FROM daily GROUP BY 1, 2, 3
)
SELECT a.full_date, a.store_name, a.revenue, a.revenue / t.median AS ratio, a.largest_line, e.event_type, e.description,
       c.is_holiday OR c.is_day_before_holiday AS near_holiday, c.is_trading_sunday
FROM daily a JOIN dw.dim_date c USING (full_date) JOIN typical t ON t.store_id = a.store_id AND t.day_of_week = a.day_of_week AND t.quarter = date_trunc('quarter', a.full_date)
LEFT JOIN staging.stg_events e ON e.store_id = a.store_id AND a.full_date BETWEEN e.date_from AND e.date_to
ORDER BY a.full_date, a.store_name
"""


def unusual_days(conn) -> Figure:
    """Dzienny utarg lokalu podzielony przez medianę podobnych dni: ten sam lokal, dzień tygodnia i kwartał."""
    d = query(conn, UNUSUAL_SQL)
    event = d.event_type.notna()
    sunday = d.is_trading_sunday & ~event
    holiday = d.near_holiday & ~event & ~sunday
    fig, ax = _axes((7.2, 2.35))
    plain = ~(event | sunday | holiday)
    ax.scatter(d.full_date[plain], d.ratio[plain], s=6, color=_look.neutral, alpha=0.5, linewidth=0, label="zwykły dzień")
    for mask, color, label in ((holiday, _look.main, "święto lub dzień przed nim"), (sunday, styl.MORSKI, "niedziela handlowa"), (event, _look.accent, "zapis w zdarzeniach")):
        ax.scatter(d.full_date[mask], d.ratio[mask], s=24, color=color, edgecolor="white", linewidth=0.7, label=label)
    ax.axhline(1, color=_look.text, linewidth=0.8)
    ax.set_ylabel("utarg / mediana podobnych dni")
    ax.yaxis.set_major_formatter(styl.format_liczby(1))
    ax.legend(loc="upper left", ncols=4, columnspacing=1.0, handletextpad=0.2)
    ax.set_ylim(0, d.ratio.max() * 1.2)
    _title(fig, "Nietypowe dni: utarg lokalu na tle podobnych dni")
    return fig


def cold_drinks(conn) -> Figure:
    """Udział zimnych napojów w utargu według grupy temperatury."""
    d = query(conn, """SELECT w.temperature_group, w.temperature_sort, 100 * sum(f.net_amount) FILTER (WHERE p.temperature = 'zimny') / sum(f.net_amount) AS share
                       FROM dw.fact_sales f JOIN dw.dim_weather w USING (weather_key) JOIN dw.dim_product p USING (product_key) GROUP BY 1, 2 ORDER BY 2""")
    fig, ax = _axes((7.2, 2.3))
    ax.barh(d.temperature_group, d["share"], color=_look.main, height=0.62)
    ax.set_xlim(0, d["share"].max() * 1.12)
    _bar_labels(ax, range(len(d)), d["share"], [pl(v, 1) + "%" for v in d["share"]])
    ax.set_xlabel("udział zimnych napojów w utargu, %")
    _horizontal(ax)
    _title(fig, "Zimne napoje a temperatura maksymalna dnia (stopnie Celsjusza)")
    return fig


def loyalty(conn) -> Figure:
    """Średni paragon i liczba wizyt członków programu oraz klientów rozpoznanych po karcie."""
    from kawiarnie.config import SQL

    d = query(conn, (SQL / "olap" / "08_czlonkowie_i_anonimowi.sql").read_text(encoding="utf-8")).set_index("customer_type")
    fig, axes = _axes((7.2, 1.9), 1, 2)
    for ax, col, label, digits, unit in ((axes[0], "avg_receipt", "średni paragon, zł", 2, " zł"), (axes[1], "visits_per_active_month", "wizyty w aktywnym miesiącu", 2, "")):
        ax.barh(d.index, d[col], color=[_look.main, _look.neutral], height=0.55)
        ax.set_xlim(0, d[col].max() * 1.28)
        _bar_labels(ax, range(len(d)), d[col], [pl(v, digits) + unit for v in d[col]])
        ax.set_xlabel(label)
        _horizontal(ax)
    axes[1].set_yticklabels([])
    _title(fig, "Członkowie programu i klienci anonimowi")
    return fig


def top_rules(conn, per_part: int = 7) -> Figure:
    """Reguły jeden do jednego o najwyższym lift, osobno rano i po południu."""
    d = query(conn, "SELECT * FROM dw.dm_association_rules WHERE antecedent NOT LIKE '%%,%%' AND consequent NOT LIKE '%%,%%' ORDER BY lift DESC, confidence DESC")
    d["pair"] = [frozenset(p) for p in zip(d.antecedent, d.consequent, strict=True)]
    d = d.drop_duplicates(["part_of_day", "pair"])
    n = 4 if _look.size else per_part
    fig, axes = _axes((7.2, 3.9), 2, 1, sharex=True)
    for ax, part, color in ((axes[0], "rano", _look.accent), (axes[1], "popołudnie", _look.main)):
        s = d[d.part_of_day == part].head(n)
        ax.barh(range(len(s)), s.lift, color=color, height=0.66)
        ax.set_yticks(range(len(s)), s.antecedent + (" +\n" if _look.size else " + ") + s.consequent)
        ax.set_xlim(0, d.lift.max() * 1.1)
        _bar_labels(ax, range(len(s)), s.lift, [pl(v, 2) for v in s.lift])
        ax.axvline(1, color=_look.text, linewidth=1, linestyle=(0, (4, 3)))
        ax.set_title("Rano (6-10)" if part == "rano" else "Popołudnie (14-17)")
        _horizontal(ax)
    axes[1].set_xlabel("lift (linia: 1, czyli brak związku)")
    _title(fig, "Pary produktów o najwyższym lift")
    return fig


def set_breakeven(conn) -> Figure:
    """Jaka część klientów z samą kawą musi dobrać dodatek, żeby rabat się zwrócił."""
    d = query(conn, "SELECT set_name, part_of_day, 100 * conversion_needed AS need FROM dw.dm_promo_sets ORDER BY conversion_needed")
    p = query(conn, "SELECT text_value AS set_name, 100 * numeric_value AS need FROM dw.dm_analysis_notes WHERE note_name = 'popular_pair_conversion'")
    p["part_of_day"] = "najczęstsza para"
    d = pd.concat([d, p], ignore_index=True)
    colors = d.part_of_day.map({"rano": _look.accent, "popołudnie": _look.main, "najczęstsza para": _look.neutral})
    fig, ax = _axes((7.2, 2.5))
    ax.barh(range(len(d)), d.need, color=colors, height=0.64)
    ax.set_yticks(range(len(d)), d.set_name.str.replace(" + ", " +\n") if _look.size else d.set_name)
    ax.set_xlim(0, d.need.max() * 1.12)
    _bar_labels(ax, range(len(d)), d.need, [pl(v, 1) + "%" for v in d.need])
    for part, color in (("rano", _look.accent), ("popołudnie", _look.main), ("najczęstsza para, nie wybrano", _look.neutral)):
        ax.barh([0], [0], color=color, label=part)
    ax.legend(loc="center right")
    ax.set_xlabel("klienci z samą kawą, którzy muszą dobrać dodatek, %")
    _horizontal(ax)
    _title(fig, "Próg opłacalności zestawów z rabatem 10%")
    return fig


def model_comparison(conn) -> Figure:
    """Średni błąd czterech sposobów prognozowania na zbiorze testowym."""
    d = query(conn, "SELECT model_name, mae, mape, is_selected FROM dw.dm_model_metrics WHERE dataset = 'test' AND store_type = 'wszystkie' ORDER BY mae")
    fig, ax = _axes((7.2, 2.0))
    ax.barh(d.model_name, d.mae, color=[_look.main if s else _look.neutral for s in d.is_selected], height=0.62)
    ax.set_xlim(0, d.mae.max() * 1.2)
    _bar_labels(ax, range(len(d)), d.mae, [f"{pl(m)} zł ({pl(100 * p, 1)}%)" for m, p in zip(d.mae, d.mape, strict=True)], list(d.is_selected))
    ax.set_xlabel("MAE na teście, zł na dzień i lokal")
    _horizontal(ax)
    _title(fig, "Średni błąd prognozy w okresie testowym")
    return fig


def forecast_vs_actual(conn) -> Figure:
    """Dzienny utarg sieci i prognoza od 1 października do 31 grudnia 2025 r."""
    d = query(conn, """SELECT d.full_date, sum(actual_revenue) / 1000 AS actual, sum(forecast_revenue) / 1000 AS forecast
                       FROM dw.dm_revenue_forecast JOIN dw.dim_date d USING (date_key) GROUP BY 1 ORDER BY 1""")
    fig, ax = _axes((7.2, 2.5))
    ax.plot(d.full_date, d.actual, color=_look.neutral, linewidth=2.2, label="utarg rzeczywisty")
    ax.plot(d.full_date, d.forecast, color=_look.main, linewidth=1.8, label="prognoza")
    ax.set_ylim(0, max(d.actual.max(), d.forecast.max()) * 1.18)
    ax.set_ylabel("utarg sieci, tys. zł")
    ticks = pd.date_range("2025-10-01", "2025-12-31", freq="MS" if _look.size else "SMS")
    ax.set_xticks(ticks, [f"{t:%d.%m}" for t in ticks])
    ax.legend(loc="upper left", ncols=2)
    _title(fig, "Prognoza i rzeczywisty utarg w okresie testowym")
    return fig


def feature_importance(conn, n: int = 15) -> Figure:
    """Wzrost błędu po wymieszaniu wartości jednej cechy."""
    d = query(conn, "SELECT feature_label, importance, importance_std FROM dw.dm_feature_importance ORDER BY importance DESC LIMIT %s", (n,))
    fig, ax = _axes((7.2, 3.5))
    ax.barh(range(len(d)), d.importance, color=_look.main, height=0.64)
    ax.set_yticks(range(len(d)), d.feature_label)
    ax.set_xlim(0, d.importance.max() * 1.1)
    _bar_labels(ax, range(len(d)), d.importance, [pl(v, 1) for v in d.importance])
    ax.set_xlabel("wzrost MAE po wymieszaniu cechy, zł")
    _horizontal(ax)
    _title(fig, "Ważność cech w wybranym modelu")
    return fig


def promotion_effect(conn) -> Figure:
    """Zużycie, braki i straty surowców objętych promocją na tle pozostałych."""
    from kawiarnie.mining.przekroj import promotions_vs_stock

    d = promotions_vs_stock(conn).set_index(["ingredient_scope", "phase"])
    scopes = (("objęte promocją", _look.accent), ("pozostałe", _look.neutral))
    fig, axes = _axes((7.2, 2.7), 1, 3, stack_on_slide=True)
    panels = (("usage_change_pct", None, "Zużycie, zmiana w %"), ("stockout_pct", "stockout_pct_before", "Dni z brakiem, %"), ("waste_pct", "waste_pct_before", "Straty, % dostaw"))
    for ax, (col, before, title) in zip(axes, panels, strict=True):
        x = [0, 1, 2]
        for scope, color in scopes:
            y = [0.0 if before is None else d.loc[(scope, "promocja"), before], d.loc[(scope, "promocja"), col], d.loc[(scope, "7 dni po"), col]]
            ax.plot(x, y, color=color, marker="o", markersize=6, label=scope)
            if scope == "objęte promocją":
                for i, v in enumerate(y):
                    above = i == 1 or col != "stockout_pct"  # obok punktu surowców pozostałych podpis idzie pod linię
                    ax.annotate(pl(v, 1), (i, v), xytext=(0, 7 if above else -7), textcoords="offset points", ha="center", va="bottom" if above else "top", fontsize=_look.font - 1, color=_look.text, fontweight="bold")
        ax.set_xticks(x, ("przed", "promocja", "7 dni po"))
        ax.set_xlim(-0.35, 2.35)
        ax.set_ylim(min(0, ax.get_ylim()[0]), ax.get_ylim()[1] * 1.18)
        ax.set_title(title)
        ax.yaxis.set_major_formatter(styl.format_liczby())
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=2)
    _title(fig, "Surowce w czasie promocji i po niej")
    return fig


def order_tradeoff(conn) -> Figure:
    """Straty i braki dla dwóch sposobów zamawiania przy różnym zapasie bezpieczeństwa."""
    d = query(conn, "SELECT policy, margin, 100 * waste_share AS waste, 100 * shortage_share AS shortage FROM dw.dm_order_tradeoff ORDER BY policy, margin")
    fig, ax = _axes((7.2, 2.8))
    for policy, color in (("obecny sposób", _look.neutral), ("według prognozy", _look.main)):
        s = d[d.policy == policy]
        ax.plot(s.waste, s.shortage, color=color, marker="o", markersize=7, markeredgecolor="white", label=policy)
        for r in s.itertuples():
            right = policy == "obecny sposób"
            ax.annotate(f"{pl(100 * r.margin)}%", (r.waste, r.shortage), xytext=(7, 5) if right else (-7, -5), textcoords="offset points",
                        ha="left" if right else "right", va="bottom" if right else "top", fontsize=_look.font - 1.5, color=_look.text)
    now = d[(d.policy == "obecny sposób") & (d.margin.round(2) == 0.12)].iloc[0]
    ax.scatter([now.waste], [now.shortage], s=170, facecolor="none", edgecolor=_look.accent, linewidth=2.4, label="zapas stosowany dziś (12%)")
    ax.set_xlabel("straty, % wartości dostaw")
    ax.set_ylabel("braki, % popytu")
    ax.xaxis.set_major_formatter(styl.format_liczby(0))
    ax.yaxis.set_major_formatter(styl.format_liczby(0))
    ax.set_ylim(0, d.shortage.max() * 1.12)
    ax.set_xlim(d.waste.min() - 0.4, d.waste.max() + 0.35)
    ax.grid(axis="x", visible=True)
    ax.legend(loc="upper right")
    _title(fig, "Straty i braki przy różnym zapasie bezpieczeństwa")
    return fig


DOC_CHARTS = {f.__name__: f for f in (
    quality_before_after, monthly_revenue, hours_by_type, weekday_by_type, unusual_days, cold_drinks, loyalty, top_rules, set_breakeven,
    model_comparison, forecast_vs_actual, feature_importance, promotion_effect, order_tradeoff)}
SLIDE_CHARTS = {f.__name__: f for f in (
    quality_before_after, hours_by_type, top_rules, set_breakeven, model_comparison, forecast_vs_actual, promotion_effect, order_tradeoff)}
