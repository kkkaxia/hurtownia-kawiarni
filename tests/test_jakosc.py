"""Reguły jakości: małe ramki z ręcznie wpisanym błędem, małe dane z generatora i porównanie dziennika z bazą."""

import pandas as pd
import pytest
from conftest import read_csv

from kawiarnie.etl import przebieg
from kawiarnie.etl import reguly as R
from kawiarnie.generator.bledy import CITY_VARIANTS

QTY = R.QTY
def frame(columns: str, *rows: str) -> pd.DataFrame:
    """Buduje ramkę tekstową z zapisu takiego jak w pliku CSV."""
    return pd.DataFrame([r.split(";") for r in rows], columns=columns.split(";"), dtype=str)


@pytest.fixture
def t() -> R.Tables:
    """Poprawne dane: dwa paragony po cappuccino i trzy dni stanu kawy ziarnistej w jednym lokalu."""
    return {
        "lokale": frame("store_id;city", "L01;Lublin"),
        "produkty": frame("product_id", "P005"),
        "cennik": frame("product_id;valid_from;unit_price", "P005;2024-01-01;14.9", "P005;2025-03-01;16.2"),
        "receptury": frame("product_id;ingredient_id;quantity", "P005;S01;0.018"),
        "surowce": frame("ingredient_id;unit", "S01;kg"),
        "kalendarz": frame("full_date", "2025-02-28", "2025-03-01", "2025-03-02"),
        "paragony": frame("receipt_id;store_id;sold_at;customer_id;employee_id;payment_id",
                          "1;L01;2025-02-28 08:15;C1;E001;Z1", "2;L01;2025-03-01 09:30;C2;E001;Z2"),
        "pozycje_paragonow": frame("receipt_id;line_no;product_id;quantity;unit_price", "1;1;P005;1;14.90", "2;1;P005;2;16.20"),
        "klienci": frame("customer_id;email;birth_year;city", "C1;anna.nowak1@example.com;1999;Lublin", "C2;jan.lis2@example.com;1980;Lublin"),
        "poziomy_klientow": frame("customer_id;valid_from;loyalty_level", "C1;2024-01-01;złoty", "C2;2024-01-01;brązowy"),
        "magazyn_dzienny": frame(
            "date;store_id;ingredient_id;opening_qty;delivery_qty;usage_qty;waste_qty;closing_qty;stockout_time",
            "2025-02-28;L01;S01;2.0000;0.0000;0.0180;0.0000;1.9820;",
            "2025-03-01;L01;S01;1.9820;1.0000;0.0360;0.0000;2.9460;",
            "2025-03-02;L01;S01;2.9460;0.0000;0.0000;0.0000;2.9460;"),
    }


def repair(t: R.Tables, code: str) -> int:
    """Uruchamia jedną regułę, sprawdza brak błędów po naprawie i zwraca ich liczbę przed naprawą."""
    rule = next(r for r in R.RULES if r.code == code)
    found = rule.detect(t)
    rule.repair(t, found, [])
    assert R.count(rule.detect(t)) == 0
    return R.count(found)


def test_correct_data_raise_no_alarm(t):
    assert {r.code: R.count(r.detect(t)) for r in R.RULES} == {r.code: 0 for r in R.RULES}


@pytest.mark.parametrize("raw", ["14,90", "14.90 zł", "14,90 zł"])
def test_r02_price_format(t, raw):
    t["pozycje_paragonow"].loc[0, "unit_price"] = raw
    assert repair(t, "R02") == 1
    assert list(t["pozycje_paragonow"].unit_price) == ["14.90", "16.20"]


def test_r03_price_uses_list_price_from_sale_date(t):
    t["pozycje_paragonow"]["unit_price"] = ["1490", "1620"]
    assert repair(t, "R03") == 2
    assert list(t["pozycje_paragonow"].unit_price) == ["14.90", "16.20"]


def test_r08_date_format(t):
    t["paragony"].loc[1, "sold_at"] = "01.03.2025 09:30"
    assert repair(t, "R08") == 1
    assert t["paragony"].sold_at[1] == "2025-03-01 09:30"


@pytest.mark.parametrize(("city", "raw"), [(c, v) for c, variants in CITY_VARIANTS.items() for v in variants])
def test_r10_city(t, city, raw):
    t["lokale"] = pd.DataFrame({"store_id": ["L01", "L03", "L05", "L07"], "city": ["Lublin", "Warszawa", "Kraków", "Gdańsk"]})
    t["klienci"].loc[0, "city"] = raw
    assert repair(t, "R10") == 1
    assert t["klienci"].city[0] == city


def test_r11_duplicate_customer_is_merged_with_receipts(t):
    t["klienci"].loc[1, "email"] = "ANNA.NOWAK1@EXAMPLE.COM"
    assert repair(t, "R11") == 1
    assert list(t["klienci"].customer_id) == ["C1"]
    assert list(t["paragony"].customer_id) == ["C1", "C1"]
    assert list(t["poziomy_klientow"].customer_id) == ["C1"]


@pytest.mark.parametrize("year", ["", "19", "1024", "1923", "2012", "2031"])
def test_r12_impossible_birth_year(t, year):
    t["klienci"].loc[0, "birth_year"] = year
    assert repair(t, "R12") == 1
    assert list(t["klienci"].birth_year) == [R.NO_DATA, "1980"]


@pytest.mark.parametrize("year", ["1924", "2011"])
def test_r12_keeps_boundary_years(t, year):
    t["klienci"].loc[0, "birth_year"] = year
    assert repair(t, "R12") == 0


def test_r13_grams_become_kilograms(t):
    s = t["magazyn_dzienny"]
    before = s.copy()
    s.loc[1, QTY] = ["1982.0000", "1000.0000", "36.0000", "0.0000", "2946.0000"]
    assert repair(t, "R13") == 1
    pd.testing.assert_frame_equal(s, before)


def test_r13_ignores_delivery_on_missing_day(t):
    s = t["magazyn_dzienny"]
    s.loc[0, ["usage_qty", "closing_qty"]] = ["2.0000", "0.0000"]
    s.loc[2, "opening_qty"] = s.loc[2, "closing_qty"] = "0.5000"
    t["magazyn_dzienny"] = s.drop(index=1)
    assert repair(t, "R13") == 0


def test_r14_closing_is_recalculated(t):
    t["magazyn_dzienny"].loc[1, "closing_qty"] = "5.0000"
    assert repair(t, "R14") == 1
    assert t["magazyn_dzienny"].closing_qty[1] == "2.9460"


@pytest.mark.parametrize(("next_opening", "delivery", "waste"), [("2.9460", "1.0000", "0.0000"), ("1.5000", "0.0000", "0.4460")])
def test_r15_missing_day_from_neighbours_and_sales(t, next_opening, delivery, waste):
    s = t["magazyn_dzienny"].drop(index=1)
    s.loc[2, "opening_qty"] = next_opening
    t["magazyn_dzienny"] = s
    assert repair(t, "R15") == 1
    row = t["magazyn_dzienny"].query("date == '2025-03-01'").iloc[0]
    assert list(row[QTY]) == ["1.9820", delivery, "0.0360", waste, next_opening]
    assert row.is_reconstructed == "1"


def test_all_rules_on_generated_data(small_runs, monkeypatch):
    """Cała ścieżka bez bazy: reguły znajdują dokładnie to, co zapisano w dzienniku."""
    monkeypatch.setattr(przebieg, "RAW", small_runs[0])
    tables = przebieg.read_raw()
    results, _ = R.apply_rules(tables)
    planted = read_csv(small_runs[0], "_dziennik_bledow").error_code.value_counts().to_dict()
    assert {r.rule.code: r.before for r in results} == planted
    assert sum(R.count(r.rule.detect(tables)) for r in results) == 0


def test_rows_without_errors_stay_unchanged(small_runs, monkeypatch):
    """Pozycje paragonów spoza dziennika błędów mają po czyszczeniu te same wartości."""
    monkeypatch.setattr(przebieg, "RAW", small_runs[0])
    key = ["receipt_id", "line_no"]
    before = przebieg.read_raw()["pozycje_paragonow"]
    tables = przebieg.read_raw()
    R.apply_rules(tables)
    after = tables["pozycje_paragonow"]
    changed = set(read_csv(small_runs[0], "_dziennik_bledow").query("table_name == 'pozycje_paragonow'").record_key)
    clean = before[~(before.receipt_id + "/" + before.line_no).isin(changed)]
    both = clean.merge(after, on=key, suffixes=("", "_after"))
    assert len(both) > 1000
    for c in before.columns.difference(key):
        assert (both[c] == both[f"{c}_after"]).all(), c


# --- Porównanie dziennika z bazą -------------------------------------------------
def test_report_matches_journal(db, journal):
    report = db.execute("SELECT rule_code, rows_before, rows_fixed + rows_rejected, rows_after FROM staging.etl_quality_report").fetchall()
    assert {r[0]: r[1] for r in report} == journal.error_code.value_counts().to_dict()
    assert all(before == handled and after == 0 for _, before, handled, after in report)


@pytest.mark.parametrize(("code", "query"), [
    ("R02", "SELECT receipt_id || '/' || line_no, unit_price::text FROM staging.stg_receipt_lines"),
    ("R03", "SELECT receipt_id || '/' || line_no, unit_price::text FROM staging.stg_receipt_lines"),
    ("R08", "SELECT receipt_id::text, to_char(sold_at, 'YYYY-MM-DD HH24:MI') FROM staging.stg_receipts"),
    ("R10", "SELECT customer_id, city FROM staging.stg_customers"),
    ("R13", "SELECT date || '/' || store_id || '/' || ingredient_id, opening_qty::text FROM staging.stg_stock_daily"),
    ("R14", "SELECT date || '/' || store_id || '/' || ingredient_id, closing_qty::text FROM staging.stg_stock_daily"),
])
def test_true_value_restored(db, journal, code, query):
    expected = journal[journal.error_code == code].set_index("record_key").true_value.to_dict()
    rows = db.execute(f"SELECT * FROM ({query}) AS q (record_key, value) WHERE record_key = ANY(%s)", (list(expected),)).fetchall()
    assert dict(rows) == expected


def test_r11_receipts_moved_to_original_customer(db, journal):
    j = journal[journal.error_code == "R11"]
    count = "SELECT count(*) FROM staging.stg_customers WHERE customer_id = ANY(%s)"
    assert db.execute(count, (list(j.true_value),)).fetchone()[0] == len(j)
    assert db.execute(count, (list(j.injected_value),)).fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM staging.stg_receipts WHERE customer_id = ANY(%s)", (list(j.injected_value),)).fetchone()[0] == 0


def test_r15_missing_days_restored(db, journal):
    """Stan początkowy, zużycie i stan końcowy wracają dokładnie, a dostawa i strata tylko jako różnica."""
    j = journal[journal.error_code == "R15"].set_index("record_key").true_value
    true = j.str.split("/", expand=True).astype(float).set_axis(QTY, axis=1)
    rows = db.execute(f"SELECT date || '/' || store_id || '/' || ingredient_id, {', '.join(QTY)} FROM staging.stg_stock_daily WHERE is_reconstructed").fetchall()
    restored = pd.DataFrame(rows, columns=["record_key", *QTY]).set_index("record_key").astype(float).loc[true.index]
    assert len(rows) == len(true)
    for df in (true, restored):
        df["net_delivery"] = df.delivery_qty - df.waste_qty
    columns = ["opening_qty", "usage_qty", "closing_qty", "net_delivery"]
    pd.testing.assert_frame_equal(restored[columns], true[columns], check_exact=False, atol=0.00005, rtol=0)
