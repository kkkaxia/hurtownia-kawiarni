"""Odczyt danych z hurtowni i zapis wyników analiz."""

from __future__ import annotations

import pandas as pd
import psycopg

from kawiarnie.etl.przebieg import copy_frame

COMPANY_ORDER_MIN = 30  # od tylu sztuk pozycja jest traktowana jako zamówienie firmowe


def query(conn: psycopg.Connection, sql: str, params: tuple | None = None) -> pd.DataFrame:
    """Wykonuje zapytanie i zwraca ramkę z nazwami kolumn. Liczby numeric zamienia na float."""
    cur = conn.execute(sql, params)
    df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    numeric = [c.name for c in cur.description if c.type_code == 1700]
    return df.astype({c: float for c in numeric})


def replace_table(conn: psycopg.Connection, table: str, df: pd.DataFrame) -> None:
    """Zastępuje zawartość tabeli wyników. CASCADE czyści też tabele, które z niej korzystają."""
    conn.execute(f"TRUNCATE dw.{table} CASCADE")
    copy_frame(conn, f"dw.{table}", ",".join(df.columns), df)
    conn.execute(f"ANALYZE dw.{table}")
