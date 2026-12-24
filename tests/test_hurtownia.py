"""Hurtownia w bazie: spójność, schemat i wybór wersji SCD2. Testy tylko czytają dane."""

import pytest
from psycopg import sql

from kawiarnie.hurtownia import check_integrity

DIMENSIONS = ["channel", "customer", "date", "employee", "ingredient", "location", "payment", "product", "promotion", "time", "weather"]


def test_integrity_checks_find_no_violations(db):
    checks = check_integrity(db)
    assert checks
    assert [c for c in checks if c[1]] == []


def test_two_facts_and_eleven_dimensions(db):
    tables = {r[0] for r in db.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'dw'").fetchall()}
    assert {t for t in tables if t.startswith("fact_")} == {"fact_sales", "fact_stock_daily"}
    assert {t for t in tables if t.startswith("dim_")} == {f"dim_{d}" for d in DIMENSIONS}


@pytest.mark.parametrize("name", DIMENSIONS)
def test_dimension_has_row_with_key_zero(db, name):
    query = sql.SQL("SELECT count(*) FROM {} WHERE {} = 0").format(sql.Identifier("dw", f"dim_{name}"), sql.Identifier(f"{name}_key"))
    assert db.execute(query).fetchone()[0] == 1


@pytest.mark.parametrize("name", ["product", "customer"])
def test_scd2_version_matches_sale_date(db, name):
    query = sql.SQL("""
        SELECT count(*) FILTER (WHERE d.full_date NOT BETWEEN v.valid_from AND v.valid_to), count(*) FILTER (WHERE NOT v.is_current)
        FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key) JOIN {} v USING ({})
    """).format(sql.Identifier("dw", f"dim_{name}"), sql.Identifier(f"{name}_key"))
    outside, historical = db.execute(query).fetchone()
    assert outside == 0
    assert historical > 0, "sprzedaż musi korzystać także z dawnych wersji, a nie tylko z bieżącej"


def test_price_change_creates_new_product_version(db):
    # Cappuccino podrożało 1.03.2025, ceny pochodzą z cennika w staging.
    rows = db.execute("""
        SELECT l.valid_from, l.unit_price, p.unit_price
        FROM staging.stg_price_list l JOIN dw.dim_product p ON p.product_id = l.product_id AND l.valid_from BETWEEN p.valid_from AND p.valid_to
        WHERE l.product_id = 'P005' ORDER BY 1""").fetchall()
    assert [str(r[0]) for r in rows] == ["2024-01-01", "2025-03-01"]
    assert all(source == version for _, source, version in rows)
    assert rows[0][2] < rows[1][2]
