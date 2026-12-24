"""Ścieżki projektu, zakres dat i ustawienia bazy z pliku .env."""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
SLOWNIKI = ROOT / "data" / "slowniki"
RAW = ROOT / "data" / "raw"
SQL = ROOT / "sql"
DOCS = ROOT / "docs"

DATE_FROM = date(2024, 1, 1)
DATE_TO = date(2025, 12, 31)
TEST_FROM = date(2025, 10, 1)
DEFAULT_SEED = 2025

load_dotenv(ROOT / ".env")


class DatabaseError(RuntimeError):
    """Problem z bazą opisany po polsku, bez śladu stosu dla użytkownika."""


def db_settings(dbname: str | None = None) -> dict[str, str]:
    """Zwraca parametry połączenia. Hasło pochodzi tylko ze środowiska lub z pliku .env."""
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": os.getenv("DB_PORT", "5432"),
        "dbname": dbname or os.getenv("DB_NAME", "kawiarnie"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", ""),
    }


@contextmanager
def connect(dbname: str | None = None, autocommit: bool = False):
    """Otwiera połączenie. Transakcja kończy się zatwierdzeniem albo wycofaniem w całości."""
    s = db_settings(dbname)
    try:
        conn = psycopg.connect(**s, connect_timeout=5, autocommit=autocommit)
    except psycopg.OperationalError as e:
        raise DatabaseError(
            f"Baza nie odpowiada: {s['host']}:{s['port']}, baza {s['dbname']}, użytkownik {s['user']}.\n"
            "Sprawdź, czy PostgreSQL działa (Docker: docker compose up -d) i czy plik .env ma dobre hasło.\n"
            f"Szczegóły: {e}"
        ) from e
    with conn:
        yield conn


def ensure_database() -> bool:
    """Tworzy bazę projektu, jeśli jej nie ma. Zwraca True, gdy baza powstała teraz."""
    name = db_settings()["dbname"]
    with connect("postgres", autocommit=True) as conn:
        if conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            return False
        conn.execute(psycopg.sql.SQL("CREATE DATABASE {}").format(psycopg.sql.Identifier(name)))
        return True


def run_sql_file(conn: psycopg.Connection, path: Path) -> None:
    """Wykonuje cały plik SQL w bieżącej transakcji."""
    conn.execute(path.read_text(encoding="utf-8"))
