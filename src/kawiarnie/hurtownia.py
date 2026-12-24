"""Budowa schematu dw, ładowanie ze staging i kontrole spójności."""

from __future__ import annotations

import logging

from kawiarnie.config import SQL, connect, run_sql_file

log = logging.getLogger(__name__)


def check_integrity(conn) -> list[tuple[str, int]]:
    """Zwraca listę kontroli z liczbą naruszeń. Oczekiwane są same zera."""
    sql = (SQL / "04_dw_checks.sql").read_text(encoding="utf-8")
    return [(name, int(n)) for name, n in conn.execute(sql).fetchall()]


def run() -> None:
    """Przebudowuje hurtownię w jednej transakcji. Błąd kontroli wycofuje całość."""
    with connect() as conn:
        run_sql_file(conn, SQL / "02_dw_schema.sql")
        run_sql_file(conn, SQL / "03_dw_load.sql")
        run_sql_file(conn, SQL / "05_dm_tables.sql")
        sales, stock = conn.execute("SELECT (SELECT count(*) FROM dw.fact_sales), (SELECT count(*) FROM dw.fact_stock_daily)").fetchone()
        log.info("Hurtownia: fact_sales %d wierszy, fact_stock_daily %d wierszy", sales, stock)
        for schema_table in ("fact_sales", "fact_stock_daily", "bridge_recipe", "dim_date", "dim_product", "dim_customer", "dim_weather"):
            conn.execute(f"ANALYZE dw.{schema_table}")  # statystyki dla planera, inaczej pierwsze zapytania są wolne
        checks = check_integrity(conn)
        failed = [c for c in checks if c[1]]
        if failed:
            raise RuntimeError("Kontrole hurtowni wykryły naruszenia: " + "; ".join(f"{n}: {v}" for n, v in failed))
        log.info("Hurtownia: %d kontroli spójności, 0 naruszeń", len(checks))
