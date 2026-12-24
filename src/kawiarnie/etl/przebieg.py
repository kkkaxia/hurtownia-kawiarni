"""Przebieg ETL: odczyt CSV jako tekst, reguły jakości, COPY do staging i ponowny pomiar błędów."""

from __future__ import annotations

import io
import json
import logging

import pandas as pd
import psycopg

from kawiarnie.config import RAW, SQL, connect, run_sql_file
from kawiarnie.etl.reguly import NO_DATA, Rejected, Result, Tables, apply_rules, count

log = logging.getLogger(__name__)

# Plik źródłowy -> (tabela staging, kolumny w kolejności ładowania)
TARGETS: dict[str, tuple[str, str]] = {
    "lokale": ("stg_stores", "store_id,store_name,city,region,district,store_type,open_from,open_to"),
    "produkty": ("stg_products", "product_id,product_name,category_name,temperature,season_from,season_to"),
    "cennik": ("stg_price_list", "product_id,valid_from,unit_price"),
    "surowce": ("stg_ingredients", "ingredient_id,ingredient_name,ingredient_group,unit,shelf_life_days,delivery_days,pack_size"),
    "koszty_surowcow": ("stg_ingredient_costs", "ingredient_id,valid_from,unit_cost"),
    "receptury": ("stg_recipes", "product_id,ingredient_id,quantity"),
    "pracownicy": ("stg_employees", "employee_id,first_name,last_name,position,store_id,hired_at"),
    "platnosci": ("stg_payments", "payment_id,payment_name"),
    "kanaly": ("stg_channels", "channel_id,channel_name"),
    "promocje": ("stg_promotions", "promotion_id,promotion_name,promotion_type,valid_from,valid_to,discount,scope_products,scope_stores"),
    "klienci": ("stg_customers", "customer_id,first_name,last_name,email,birth_year,birth_year_status,city,registered_at"),
    "poziomy_klientow": ("stg_customer_levels", "customer_id,valid_from,loyalty_level"),
    "pogoda": ("stg_weather", "city,date,weather_code,temperature_2m_mean,temperature_2m_max,temperature_2m_min,precipitation_sum,"
                              "rain_sum,snowfall_sum,precipitation_hours,sunshine_duration,wind_speed_10m_max"),
    "kalendarz": ("stg_calendar", "full_date,month_name,day_name,is_holiday,holiday_name,is_trading_sunday,is_day_before_holiday,"
                                  "is_closed,academic_period"),
    "zdarzenia": ("stg_events", "event_id,event_type,event_name,store_id,date_from,date_to,product_id,quantity,description"),
    "paragony": ("stg_receipts", "receipt_id,store_id,sold_at,employee_id,customer_id,payment_id,channel_id,card_token"),
    "pozycje_paragonow": ("stg_receipt_lines", "receipt_id,line_no,product_id,quantity,unit_price,discount_amount,promotion_id"),
    "magazyn_dzienny": ("stg_stock_daily", "date,store_id,ingredient_id,opening_qty,delivery_qty,usage_qty,waste_qty,closing_qty,"
                                           "stockout_time,is_reconstructed"),
}


def read_raw() -> Tables:
    """Czyta wszystkie pliki jako tekst. Typy nadaje dopiero baza, więc nic nie jest zgadywane."""
    return {name: pd.read_csv(RAW / f"{name}.csv", sep=";", dtype=str, keep_default_na=False, encoding="utf-8") for name in TARGETS}


def copy_frame(conn: psycopg.Connection, table: str, columns: str, df: pd.DataFrame) -> int:
    """Ładuje ramkę poleceniem COPY. Pusty tekst staje się wartością NULL."""
    buffer = io.StringIO()
    df[columns.split(",")].to_csv(buffer, index=False, header=False, lineterminator="\n")
    with conn.cursor().copy(f"COPY {table} ({columns}) FROM STDIN (FORMAT csv, NULL '')") as copy:
        copy.write(buffer.getvalue())
    return len(df)


def _prepare_for_load(t: Tables) -> Tables:
    """Dodaje kolumny pomocnicze, których nie ma w plikach źródłowych."""
    k = t["klienci"]
    unknown = k.birth_year == NO_DATA
    k = k.assign(birth_year_status=unknown.map({True: NO_DATA, False: "podany"}), birth_year=k.birth_year.mask(unknown, ""))
    return {**t, "klienci": k}


def read_staging(conn: psycopg.Connection) -> Tables:
    """Odczytuje staging z powrotem w układzie plików CSV, żeby te same reguły policzyły błędy po czyszczeniu."""
    out = {}
    for name, (table, columns) in TARGETS.items():
        select = columns.replace("sold_at", "to_char(sold_at, 'YYYY-MM-DD HH24:MI') AS sold_at")
        if name == "klienci":
            select = columns.replace("birth_year,", "coalesce(birth_year::text, birth_year_status) AS birth_year,")
        buffer = io.BytesIO()
        with conn.cursor().copy(f"COPY (SELECT {select} FROM staging.{table}) TO STDOUT (FORMAT csv, HEADER)") as copy:
            for chunk in copy:
                buffer.write(chunk)
        buffer.seek(0)
        out[name] = pd.read_csv(buffer, dtype=str, keep_default_na=False, encoding="utf-8")
    return out


def _save_rejected(conn: psycopg.Connection, batch: int, rejected: list[Rejected]) -> None:
    rows = [(batch, r.rule, r.table, json.dumps(row, ensure_ascii=False), r.reason) for r in rejected for row in r.rows.to_dict("records")]
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO staging.rejected_records (batch_id, rule_code, source_table, source_row, reason) VALUES (%s, %s, %s, %s, %s)", rows)


def _save_report(conn: psycopg.Connection, batch: int, results: list[Result]) -> None:
    rows = [(batch, r.rule.code, r.rule.table, r.rule.name, r.rule.action, r.before, r.fixed, r.rejected, r.after) for r in results]
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO staging.etl_quality_report VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)", rows)


def run_etl() -> list[Result]:
    """Wykonuje pełne przeładowanie staging w jednej transakcji."""
    t = read_raw()
    log.info("ETL: wczytano %d plików CSV", len(t))
    raw_counts = {name: len(df) for name, df in t.items()}
    results, rejected = apply_rules(t)
    log.info("ETL: reguły znalazły %d błędów, odrzucono %d wierszy", sum(r.before for r in results), sum(len(r.rows) for r in rejected))
    with connect() as conn:
        run_sql_file(conn, SQL / "01_staging.sql")
        batch = conn.execute("SELECT coalesce(max(batch_id), 0) + 1 FROM staging.etl_log").fetchone()[0]
        add_log = "INSERT INTO staging.etl_log (batch_id, step_name, row_count) VALUES (%s, %s, %s)"
        for name, n in raw_counts.items():
            conn.execute(add_log, (batch, f"odczyt {name}", n))
        for name, df in _prepare_for_load(t).items():
            table, columns = TARGETS[name]
            conn.execute(add_log, (batch, f"zapis {table}", copy_frame(conn, f"staging.{table}", columns, df)))
        after = read_staging(conn)
        for r in results:
            r.after = count(r.rule.detect(after))
        _save_rejected(conn, batch, rejected)
        _save_report(conn, batch, results)
        conn.execute(add_log, (batch, "raport jakości", len(results)))
    left = sum(r.after for r in results)
    log.info("ETL: staging załadowany, błędów po czyszczeniu: %d", left)
    if left:
        raise RuntimeError(f"Po czyszczeniu zostało {left} błędów, szczegóły w staging.etl_quality_report")
    return results
