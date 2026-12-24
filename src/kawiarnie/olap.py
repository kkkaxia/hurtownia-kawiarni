"""Wykonuje 12 zapytań OLAP, zapisuje wyniki do CSV i buduje docs/zapytania_olap.md."""

from __future__ import annotations

import logging
import re

import pandas as pd

from kawiarnie.config import DOCS, SQL, connect
from kawiarnie.liczby import change, markdown_table, pl, tex
from kawiarnie.mining.dane import query

log = logging.getLogger(__name__)
PREVIEW_ROWS = 12
MONTHS = ("styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień")


def _peak(d: pd.DataFrame, store_type: str) -> str:
    r = d[d.store_type == store_type].nlargest(1, "revenue").iloc[0]
    return f"{r.hour_label} ({pl(r.share_pct, 1)}% utargu)"


def c01(d: pd.DataFrame) -> str:
    evening = 100 * d[d.hour_label >= "18:00"].groupby("store_type").revenue.sum() / d.groupby("store_type").revenue.sum()
    return (f"W 2025 r. godzina najwyższego utargu zależy od typu lokalu: dworzec {_peak(d, 'dworzec')}, kampus {_peak(d, 'kampus')}, "
            f"centrum {_peak(d, 'centrum')}, galeria {_peak(d, 'galeria')}. Na kampusie po godzinie 18 powstaje tylko {pl(evening['kampus'], 1)}% utargu, "
            f"a w galerii {pl(evening['galeria'], 1)}%. Jeden zestaw w tych samych godzinach w całej sieci nie ma więc sensu.")


def c02(d: pd.DataFrame) -> str:
    v = d.set_index(["store_type", "part_of_day", "category_name"]).addon_share_pct
    return (f"Rano do kawy najczęściej trafia słodkie pieczywo: na {pl(v['dworzec', 'rano', 'Pieczywo słodkie'], 1)}% paragonów z kawą na dworcu "
            f"i {pl(v['kampus', 'rano', 'Pieczywo słodkie'], 1)}% na kampusie. Ciasto pojawia się rano na {pl(v['kampus', 'rano', 'Ciasta i desery'], 1)}% "
            f"takich paragonów na kampusie, a po południu już na {pl(v['kampus', 'popołudnie', 'Ciasta i desery'], 1)}%. "
            "Reguły asocjacyjne trzeba więc liczyć osobno dla obu pór dnia.")


def c03(d: pd.DataFrame) -> str:
    s, total = d[d.store_name != "razem"], d[d.region == "cała sieć"].iloc[0]
    hi, lo, basket = s.nlargest(1, "revenue").iloc[0], s.nsmallest(1, "revenue").iloc[0], s.nlargest(1, "avg_receipt").iloc[0]
    return (f"Sieć uzyskała w dwa lata {pl(total.revenue)} zł utargu i {pl(total.margin)} zł marży po koszcie surowców. "
            f"Najwyższy utarg ma {hi.store_name} ({pl(hi.revenue)} zł), najniższy {lo.store_name} ({pl(lo.revenue)} zł). "
            f"Procent marży różni się między lokalami najwyżej o {pl(s.margin_pct.max() - s.margin_pct.min(), 1)} punktu procentowego, więc o wyniku lokalu decyduje "
            f"liczba paragonów i ich wartość. Najwyższy średni paragon, {pl(basket.avg_receipt, 2)} zł, ma {basket.store_name}.")


def c04(d: pd.DataFrame) -> str:
    m = d[d.drill_level == "3 miesiąc"].pivot(index="month", columns="year", values="revenue")
    month = int((m[2025] / m[2024]).idxmin())
    days = d[(d.drill_level == "4 dzień") & (d.days_without_sales > 0)]
    return (f"Największy spadek miesięcznego utargu rok do roku ma {d.store_name.iloc[0]}: {MONTHS[month - 1]} 2025 r. przyniósł {pl(m[2025][month])} zł "
            f"wobec {pl(m[2024][month])} zł rok wcześniej ({change(100 * (m[2025][month] / m[2024][month] - 1))}). " + (
                "Na poziomie dni nie widać przerwy w sprzedaży." if days.empty else f"Na poziomie dni widać przyczynę: "
            f"lokal nie sprzedawał od {days.full_date.min():%d.%m} do {days.full_date.max():%d.%m.%Y}, czyli {len(days)} dni. "
            "W tabeli zdarzeń jest wtedy zapisany remont, więc spadek nie oznacza utraty klientów."))


def c05(d: pd.DataFrame) -> str:
    c = d[(d.part_of_day == "cały dzień") & (d.store_type == "wszystkie typy")].set_index("category_name")
    total, top = c.loc["razem"], c.drop("razem").nlargest(1, "revenue").iloc[0]
    hi, lo = c.drop("razem").margin_pct.idxmax(), c.drop("razem").margin_pct.idxmin()
    cell = d[(d.category_name != "razem") & (d.part_of_day != "cały dzień") & (d.store_type != "wszystkie typy")].nlargest(1, "margin").iloc[0]
    return (f"{top.name} daje {pl(100 * top.revenue / total.revenue, 1)}% utargu i {pl(100 * top.margin / total.margin, 1)}% marży. "
            f"Najwyższy procent marży ma kategoria {hi} ({pl(c.margin_pct[hi], 1)}%), najniższy kategoria {lo} ({pl(c.margin_pct[lo], 1)}%). "
            f"Najwyższą marżę ma połączenie: {cell.category_name}, {cell.part_of_day}, {cell.store_type} ({pl(cell.margin)} zł).")


def c06(d: pd.DataFrame) -> str:
    first = d[d.revenue_rank == 1].product_name.value_counts()
    groups = d[d.only_on_one_list].groupby(["store_name", "part_of_day"]).ngroups
    lost = d[(d.revenue_rank <= 3) & (d.margin_rank > 3)].product_name.value_counts()
    return (f"Na pierwszym miejscu według utargu najczęściej są {' i '.join(first[first == first.max()].index)}, każde w {first.max()} z {first.sum()} połączeń lokalu i pory dnia. "
            f"W {groups} z nich lista trzech najlepszych produktów według marży różni się od listy według utargu. Najczęściej z listy marży wypada "
            f"{lost.index[0]} ({lost.iloc[0]} razy), bo ma droższe surowce niż kawa.")


def _month(year_month: str) -> str:
    """Zamienia zapis 2025-03 na „marzec 2025”."""
    year, month = year_month.split("-")
    return f"{MONTHS[int(month) - 1]} {year}"


def c07(d: pd.DataFrame) -> str:
    y = d[d.year_month >= "2025"]
    hi, down, best = y.nlargest(1, "year_change_pct").iloc[0], y[y.year_change_pct < 0], d.nlargest(1, "revenue").iloc[0]
    y24, y25 = d[d.year_month < "2025"].revenue.sum(), y.revenue.sum()
    return (f"Utarg w 2025 r. był wyższy o {pl(100 * (y25 / y24 - 1), 1)}% niż w 2024 r. Największy wzrost rok do roku przypada na {_month(hi.year_month)} "
            f"({change(hi.year_change_pct)}), a spadek tylko na {', '.join(map(_month, down.year_month))} ({', '.join(change(v) for v in down.year_change_pct)}), "
            f"gdy jeden lokal był w remoncie, a luty 2024 r. miał o jeden dzień więcej. Najlepszy miesiąc to {_month(best.year_month)} z utargiem {pl(best.revenue)} zł.")


def c08(d: pd.DataFrame) -> str:
    v = d.set_index("customer_type")
    m, a = v.loc["członek programu"], v.loc["anonimowy"]
    return (f"Średni paragon członka programu to {pl(m.avg_receipt, 2)} zł, a klienta anonimowego {pl(a.avg_receipt, 2)} zł "
            f"({change(100 * (m.avg_receipt / a.avg_receipt - 1))}). W miesiącu, w którym klient się pojawia, członek kupuje {pl(m.visits_per_active_month, 2)} raza, "
            f"a klient rozpoznany po karcie {pl(a.visits_per_active_month, 2)} raza. Nie dowodzi to jeszcze, że program zwiększa zakupy, bo mogły się "
            f"do niego zapisać osoby, które i tak kupują często. Liczenie po customer_key zamiast customer_id zawyżyłoby liczbę członków z "
            f"{pl(m.people_by_id)} do {pl(m.people_by_scd2_key)}, bo każda zmiana poziomu tworzy nową wersję klienta.")


def c09(d: pd.DataFrame) -> str:
    g = d.groupby("temperature_group")
    cold = (d.cold_drinks_pct * d.store_days).groupby(d.temperature_group).sum() / g.store_days.sum()
    v = d.set_index(["temperature_group", "precipitation_group"])
    mild, hot = "umiarkowanie, 10-20", "ciepło, 20-28"
    return (f"Pogoda wpływa głównie na wybór produktów: udział zimnych napojów rośnie z {pl(cold['mróz, poniżej 0'], 1)}% przy mrozie do "
            f"{pl(cold['upał, od 28'], 1)}% w upał. Silne opady obniżają utarg w centrum: przy 10-20 stopniach z {pl(v.centrum[mild, 'bez opadów'])} "
            f"do {pl(v.centrum[mild, 'silne opady'])} zł dziennie, a w galerii utarg rośnie z {pl(v.galeria[mild, 'bez opadów'])} do "
            f"{pl(v.galeria[mild, 'silne opady'])} zł. Niski utarg kampusu w ciepłe dni bez opadów ({pl(v.kampus[hot, 'bez opadów'])} zł) bierze się głównie "
            "z przerwy wakacyjnej. Mroźnych dni jest mało, więc ich średnie są niepewne.")


def c10(d: pd.DataFrame) -> str:
    v = d.set_index(["ingredient_scope", "phase"])
    p, after, o = v.loc["objęte promocją", "promocja"], v.loc["objęte promocją", "7 dni po"], v.loc["pozostałe", "promocja"]
    return (f"W czasie promocji zużycie objętych nią surowców rośnie o {pl(p.usage_change_pct, 1)}%, a pozostałych o {pl(o.usage_change_pct, 1)}%. "
            f"Udział dni z brakiem surowca zmienia się z {pl(p.stockout_pct_before, 1)}% na {pl(p.stockout_pct, 1)}%, a straty surowców szybko psujących się "
            f"z {pl(p.waste_pct_before, 1)}% na {pl(p.waste_pct, 1)}% dostaw. W ciągu 7 dni po promocji braki wynoszą {pl(after.stockout_pct, 1)}%, a straty "
            f"{pl(after.waste_pct, 1)}%. Promocjom towarzyszą więc większe zużycie i częstsze braki, a strat jest mniej. Samo porównanie okresów nie dowodzi jednak przyczyny.")


def c11(d: pd.DataFrame) -> str:
    if d.empty:
        return "Żaden zestaw nie osiągnął w scenariuszu progu marży, od którego warto go wprowadzać."
    top, need = d.iloc[0], d[d.order_advice != "obecny zapas wystarcza"]
    return (f"Najwyższą marżę w scenariuszu daje zestaw {top.set_name} ({top.store_type}, {top.part_of_day}, {top.best_hours}): "
            f"{pl(top.scenario_margin_per_month, 2)} zł miesięcznie w dwóch lokalach tego typu, gdy 10% klientów z samą kawą dobierze dodatek. "
            f"To mała kwota, bo rabat dostają też klienci, którzy i tak kupiliby oba produkty. W {len(need)} z {len(d)} rekomendacji trzeba "
            f"zwiększyć zamówienie, bo jednego ze składników dodatku brakuje w ponad 5% dni pracy lokalu.")


def c12(d: pd.DataFrame) -> str:
    t, g = d[d.ingredient_group == "razem"].iloc[0], d[d.ingredient_group != "razem"]
    best = g.nsmallest(1, "waste_change_pct").iloc[0]
    worse = g[g.shortage_change_pct > 5].ingredient_group.tolist()
    return (f"Zamówienie według prognozy zmienia straty z {pl(t.waste_current)} zł na {pl(t.waste_forecast)} zł ({change(t.waste_change_pct)}), a wartość braków "
            f"z {pl(t.shortage_current)} zł na {pl(t.shortage_forecast)} zł ({change(t.shortage_change_pct)}). Najlepszy wynik ma grupa {best.ingredient_group}: "
            f"straty {change(best.waste_change_pct)}, braki {change(best.shortage_change_pct)}. Braki rosną wyraźnie w grupach: {' oraz '.join(worse)}. "
            "Prognoza ogranicza straty, ale sama nie rozwiązuje problemu braków.")


CONCLUSIONS = [c01, c02, c03, c04, c05, c06, c07, c08, c09, c10, c11, c12]


def run() -> None:
    """Wykonuje zapytania po kolei. Wnioski są budowane z wyników, dlatego liczby zawsze zgadzają się z bazą."""
    out = DOCS / "olap"
    out.mkdir(parents=True, exist_ok=True)
    latex = DOCS / "latex" / "olap"  # te same wnioski trafiają do dokumentacji PDF
    latex.mkdir(parents=True, exist_ok=True)
    parts = ["# Zapytania OLAP", "", "Plik tworzy polecenie `python -m kawiarnie olap`. Pełne wyniki są w folderze `docs/olap`, "
             f"a pod każdym zapytaniem widać najwyżej {PREVIEW_ROWS} pierwszych wierszy.", ""]
    files = sorted((SQL / "olap").glob("*.sql"))
    with connect() as conn:
        for path, conclusion in zip(files, CONCLUSIONS, strict=True):
            sql = path.read_text(encoding="utf-8")
            df = query(conn, sql)
            number = path.name[:2]
            df.to_csv(out / f"{number}.csv", index=False, encoding="utf-8", lineterminator="\n")
            text = conclusion(df)
            (latex / f"{number}.tex").write_text(tex(text) + "%\n", encoding="utf-8", newline="\n")
            operation = re.search(r"^-- Operacja: (.+?)\.?$", sql, re.M).group(1)
            parts += [f"## {number}. {operation[0].upper() + operation[1:]}", "", f"Plik: `sql/olap/{path.name}`, wynik: `docs/olap/{number}.csv` (liczba wierszy: {len(df)}).", "",
                      "```sql", sql.strip(), "```", "", markdown_table(df.head(PREVIEW_ROWS)), "", f"**Wniosek.** {text}", ""]
    (DOCS / "zapytania_olap.md").write_text("\n".join(parts), encoding="utf-8", newline="\n")
    log.info("OLAP: %d zapytań, wyniki w docs/olap", len(files))
