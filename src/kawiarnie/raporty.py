"""Tworzy pliki dokumentacji z bazy: raport jakości, liczby, tabele, wykresy i diagram modelu."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess

from kawiarnie import diagram, wykresy
from kawiarnie.config import DOCS, SQL, connect
from kawiarnie.liczby import markdown_table, pl, tex
from kawiarnie.liczby_projektu import NUMBERS
from kawiarnie.mining.dane import query
from kawiarnie.styl_wykresow import ustaw_styl

log = logging.getLogger(__name__)
LATEX = DOCS / "latex"
SLIDES = DOCS / "prezentacja"
FONTS = LATEX / "fonts"


def collect_numbers(conn) -> dict[str, dict]:
    """Wykonuje zapytanie każdej liczby. W pliku zostaje wartość, zapis i zapytanie, które ją daje."""
    cur = conn.cursor()
    out = {}
    for name, digits, suffix, sql in NUMBERS:
        row = cur.execute(sql).fetchone()
        value = row[0] if row else None
        if value is not None and not isinstance(value, str):
            value = float(value)
        text = "brak" if value is None else value if isinstance(value, str) else pl(value, digits) + suffix
        out[name] = {"wartosc": value, "zapis": text, "zapytanie": sql}
    promo = query(conn, (SQL / "olap" / "10_promocje_i_magazyn.sql").read_text(encoding="utf-8")).set_index(["ingredient_scope", "phase"])
    for name, column in (("PromoZuzycie", "usage_change_pct"), ("PromoBrakiPrzed", "stockout_pct_before"), ("PromoBrakiW", "stockout_pct"),
                         ("PromoStratyPrzed", "waste_pct_before"), ("PromoStratyW", "waste_pct")):
        value = float(promo.loc[("objęte promocją", "promocja"), column])
        out[name] = {"wartosc": value, "zapis": pl(value, 1) + "%", "zapytanie": "sql/olap/10_promocje_i_magazyn.sql"}
    # Liczba kontroli wynika z pliku SQL, a nie z tabeli.
    checks = len(cur.execute((SQL / "04_dw_checks.sql").read_text(encoding="utf-8")).fetchall())
    out["Kontrole"] = {"wartosc": checks, "zapis": str(checks), "zapytanie": "sql/04_dw_checks.sql"}
    return out


def write_numbers(numbers: dict[str, dict]) -> None:
    """Zapisuje liczby do JSON i jako makra LaTeX, np. \\nParagony."""
    (DOCS / "liczby.json").write_text(json.dumps(numbers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    lines = ["% Plik tworzy polecenie: python -m kawiarnie raporty. Nie zmieniać ręcznie."]
    lines += [rf"\newcommand\n{name}{{{tex(v['zapis'])}}}" for name, v in numbers.items()]
    for folder in (LATEX, SLIDES):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "liczby.tex").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


# nazwa pliku, zapytanie, miejsca po przecinku dla kolejnych kolumn liczbowych
TABLES: dict[str, tuple[str, dict[str, int]]] = {
    "lokale": ("""SELECT l.store_name, l.store_type, sum(f.net_amount) / 1000 AS revenue, sum(f.margin_amount) / 1000 AS margin, sum(f.net_amount) / count(DISTINCT f.receipt_id) AS receipt
                  FROM dw.fact_sales f JOIN dw.dim_location l USING (location_key) GROUP BY 1, 2 ORDER BY 3 DESC""", {"revenue": 0, "margin": 0, "receipt": 2}),
    "typy": ("SELECT store_type, mae, rmse, r2, 100 * mape AS mape FROM dw.dm_model_metrics WHERE dataset = 'test' AND is_selected ORDER BY store_type = 'wszystkie', mape",
             {"mae": 0, "rmse": 0, "r2": 2, "mape": 1}),
    "modele": ("""SELECT v.model_name, v.mae AS mae_cv, t.mae, t.rmse, t.r2, 100 * t.mape AS mape FROM dw.dm_model_metrics v JOIN dw.dm_model_metrics t USING (model_name)
                  WHERE v.dataset = 'walidacja' AND t.dataset = 'test' AND t.store_type = 'wszystkie' ORDER BY v.mae""", {"mae_cv": 0, "mae": 0, "rmse": 0, "r2": 2, "mape": 1}),
    "zestawypdf": ("SELECT set_name, part_of_day, price_regular, price_set, margin_set, lift, 100 * conversion_needed AS need FROM dw.dm_promo_sets ORDER BY set_id",
                   {"price_regular": 2, "price_set": 2, "margin_set": 2, "lift": 2, "need": 1}),
    "rekomendacjepdf": ("""SELECT s.set_name, r.store_type, replace(r.best_hours, ':00', '') AS hours, r.best_days, r.scenario_margin_per_month AS gain, r.order_advice
                           FROM dw.dm_recommendations r JOIN dw.dm_promo_sets s USING (set_id) ORDER BY r.recommendation_id""", {"gain": 2}),
    "progi": ("""SELECT CASE WHEN note_name LIKE 'rules_morning%%' THEN 'reguły rano' ELSE 'reguły po południu' END AS part,
                 max(numeric_value) FILTER (WHERE note_name LIKE '%%0.05') AS a, max(numeric_value) FILTER (WHERE note_name LIKE '%%0.03') AS b,
                 max(numeric_value) FILTER (WHERE note_name LIKE '%%0.02') AS c, max(numeric_value) FILTER (WHERE note_name LIKE '%%0.01') AS d,
                 max(numeric_value) FILTER (WHERE note_name LIKE '%%0.005') AS e
                 FROM dw.dm_analysis_notes WHERE note_name LIKE 'rules_%%' GROUP BY 1 ORDER BY 1 DESC""", {}),
    "grupy": ("""SELECT coalesce(ingredient_group, 'razem') AS ingredient_group, sum(waste_value) FILTER (WHERE policy = 'obecny sposób') AS w0, sum(waste_value) FILTER (WHERE policy <> 'obecny sposób') AS w1,
                 sum(shortage_value) FILTER (WHERE policy = 'obecny sposób') AS s0, sum(shortage_value) FILTER (WHERE policy <> 'obecny sposób') AS s1
                 FROM dw.dm_order_simulation JOIN dw.dim_ingredient USING (ingredient_key) GROUP BY ROLLUP (ingredient_group) ORDER BY GROUPING(ingredient_group), 2 DESC""",
              {"w0": 0, "w1": 0, "s0": 0, "s1": 0}),
    "dodatki": ("""WITH r AS (SELECT DISTINCT f.receipt_id, t.part_of_day, p.category_name FROM dw.fact_sales f JOIN dw.dim_time t USING (time_key) JOIN dw.dim_product p USING (product_key)),
                        c AS (SELECT receipt_id, part_of_day FROM r WHERE category_name = 'Kawa')
                   SELECT r.category_name, 100.0 * count(*) FILTER (WHERE r.part_of_day = 'rano') / (SELECT count(*) FROM c WHERE part_of_day = 'rano') AS morning,
                          100.0 * count(*) FILTER (WHERE r.part_of_day = 'popołudnie') / (SELECT count(*) FROM c WHERE part_of_day = 'popołudnie') AS afternoon
                   FROM r JOIN c USING (receipt_id, part_of_day) WHERE r.category_name <> 'Kawa' GROUP BY 1 ORDER BY 2 DESC""", {"morning": 1, "afternoon": 1}),
    "pogoda": ("""WITH d AS (SELECT f.date_key, f.location_key, l.store_type, w.temperature_group, w.temperature_sort, sum(f.net_amount) AS revenue
                            FROM dw.fact_sales f JOIN dw.dim_location l USING (location_key) JOIN dw.dim_weather w USING (weather_key) GROUP BY 1, 2, 3, 4, 5)
                  SELECT temperature_group, count(*) AS n, avg(revenue) FILTER (WHERE store_type = 'centrum') AS a, avg(revenue) FILTER (WHERE store_type = 'kampus') AS b,
                         avg(revenue) FILTER (WHERE store_type = 'galeria') AS c, avg(revenue) FILTER (WHERE store_type = 'dworzec') AS d
                  FROM d GROUP BY temperature_group, temperature_sort ORDER BY temperature_sort""", {}),
    "scdprodukt": ("SELECT product_key, unit_price, unit_cost, valid_from::text, valid_to::text, CASE WHEN is_current THEN 'tak' ELSE 'nie' END AS current FROM dw.dim_product WHERE product_name = 'Cappuccino' ORDER BY valid_from",
                   {"unit_price": 2, "unit_cost": 2}),
    "scdklient": ("""SELECT customer_key, loyalty_level, valid_from::text, valid_to::text FROM dw.dim_customer
                     WHERE customer_id = (SELECT min(customer_id) FROM (SELECT customer_id FROM dw.dim_customer WHERE customer_key > 0 GROUP BY 1
                                          HAVING count(*) = 3 AND count(DISTINCT loyalty_level) = 3) x) ORDER BY valid_from""", {}),
}

SHORT_DAYS = {"poniedziałek": "pn", "wtorek": "wt", "środa": "śr", "czwartek": "cz", "piątek": "pt", "sobota": "sb", "niedziela": "nd"}


def write_tables(conn) -> None:
    """Zapisuje wiersze tabel do LaTeX. Układ kolumn i nagłówki są w dokumentacja.tex."""
    folder = LATEX / "tabele"
    folder.mkdir(parents=True, exist_ok=True)
    for name, (sql, digits) in TABLES.items():
        df = query(conn, sql)
        if "best_days" in df:
            df["best_days"] = df.best_days.replace(SHORT_DAYS, regex=True)
        rows = []
        for r in df.itertuples(index=False):
            cells = [pl(v, digits.get(c, 0)) if isinstance(v, (int, float)) and not c.endswith("_key") else str(v) for c, v in zip(df.columns, r, strict=True)]
            rows.append("&".join(tex(c) for c in cells) + r"\\")
        (folder / f"{name}.tex").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")


def quality_report(conn) -> str:
    """Raport jakości: reguły, liczba błędów przed i po oraz zgodność liczby wierszy."""
    d = query(conn, "SELECT rule_code, rule_name, source_table, action, rows_before, rows_fixed, rows_rejected, rows_after FROM staging.etl_quality_report ORDER BY rule_code")
    total = d[["rows_before", "rows_fixed", "rows_rejected", "rows_after"]].sum()
    rejected = conn.execute("SELECT count(*) FROM staging.rejected_records").fetchone()[0]
    counts = query(conn, """SELECT 'paragony' AS tabela, (SELECT count(*) FROM staging.stg_receipts) AS staging, (SELECT count(DISTINCT receipt_id) FROM dw.fact_sales) AS hurtownia
                            UNION ALL SELECT 'pozycje paragonów', (SELECT count(*) FROM staging.stg_receipt_lines), (SELECT count(*) FROM dw.fact_sales)
                            UNION ALL SELECT 'magazyn dzienny', (SELECT count(*) FROM staging.stg_stock_daily), (SELECT count(*) FROM dw.fact_stock_daily)""")
    d.columns = ["reguła", "co sprawdza", "plik", "działanie", "błędy przed", "poprawione", "odrzucone", "błędy po"]
    counts.columns = ["tabela", "wiersze w staging", "wiersze w hurtowni"]
    return "\n".join([
        "# Raport jakości danych", "",
        "Plik tworzy polecenie `python -m kawiarnie raporty` na podstawie tabeli `staging.etl_quality_report`.", "",
        f"Reguły wykryły {pl(total.rows_before)} błędów. ETL poprawił {pl(total.rows_fixed)}, a {pl(total.rows_rejected)} usunął z danych. Odrzucone wiersze trafiły do tabeli "
        f"`staging.rejected_records` razem z powodem. Liczba wierszy w tej tabeli to {pl(rejected)}, bo z błędnym paragonem usuwa się też jego pozycje. Po czyszczeniu te same reguły sprawdzono ponownie: liczba błędów wynosi {pl(total.rows_after)}.", "",
        "![Błędy w danych przed czyszczeniem i po nim](wykresy/quality_before_after.png)", "",
        "## Reguły", "", markdown_table(d), "",
        "## Zgodność liczby wierszy", "", markdown_table(counts), "",
        "## Nietypowe wartości, które nie są błędami", "",
        "Zamówienia firmowe na kilkadziesiąt sztuk, dni Juwenaliów, upały i remont lokalu w Gdańsku mają zapis w tabeli `staging.stg_events`. "
        "Takie wiersze zostają w hurtowni, bo opisują prawdziwą sprzedaż. Z koszyków do reguł asocjacyjnych usuwa się tylko zamówienia firmowe, "
        "ponieważ nie są wyborem pojedynczego klienta.", "",
    ])


def save_charts(conn) -> None:
    """Zapisuje wykresy w PDF i PNG dla dokumentacji oraz w kolorach slajdów dla prezentacji."""
    for folder in (DOCS / "wykresy", SLIDES / "rysunki"):
        folder.mkdir(parents=True, exist_ok=True)
    logging.getLogger("fontTools").setLevel(logging.WARNING)
    ustaw_styl(FONTS)
    for name, chart in wykresy.DOC_CHARTS.items():
        fig = chart(conn)
        fig.savefig(DOCS / "wykresy" / f"{name}.pdf", metadata={"CreationDate": None})
        fig.savefig(DOCS / "wykresy" / f"{name}.png", dpi=150)
        wykresy.plt.close(fig)
    with wykresy.look(wykresy.SLIDE):
        for name, chart in wykresy.SLIDE_CHARTS.items():
            fig = chart(conn)
            fig.savefig(SLIDES / "rysunki" / f"{name}.pdf", bbox_inches=None, metadata={"CreationDate": None})
            wykresy.plt.close(fig)


def save_diagram() -> None:
    """Zapisuje opis diagramu i rysuje go, jeśli w systemie jest Graphviz. Bez Graphviz zostają gotowe pliki z repozytorium."""
    source = DOCS / "model_wymiarowy.dot"
    source.write_text(diagram.build(), encoding="utf-8", newline="\n")
    if not shutil.which("neato"):
        log.info("Diagram: brak programu Graphviz, pliki docs/model_wymiarowy.* zostają bez zmian")
        return
    for fmt, extra in (("png", ["-Gdpi=300"]), ("svg", []), ("pdf", [])):
        subprocess.run(["neato", "-n2", f"-T{fmt}", *extra, str(source), "-o", str(source.with_suffix(f".{fmt}"))], check=True)


def run() -> None:
    """Tworzy wszystkie pliki. Kolejność nie ma znaczenia, bo każdy czyta bazę."""
    DOCS.mkdir(exist_ok=True)
    with connect() as conn:
        numbers = collect_numbers(conn)
        write_numbers(numbers)
        write_tables(conn)
        save_charts(conn)
        (DOCS / "raport_jakosci.md").write_text(quality_report(conn), encoding="utf-8", newline="\n")
    save_diagram()
    missing = [k for k, v in numbers.items() if v["wartosc"] is None]
    if missing:
        log.warning("Liczby bez wartości: %s", ", ".join(missing))
    log.info("Raporty: %d liczb, %d wykresów w docs/wykresy", len(numbers), len(wykresy.DOC_CHARTS))
