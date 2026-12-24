"""Wspólne elementy testów: połączenie tylko do odczytu i małe dane z generatora."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from kawiarnie import pogoda
from kawiarnie.config import RAW, SLOWNIKI, DatabaseError, connect
from kawiarnie.generator import przebieg, slowniki


def read_csv(folder: Path, name: str) -> pd.DataFrame:
    """Czyta plik z data/raw jako tekst, tak samo jak ETL."""
    return pd.read_csv(folder / f"{name}.csv", sep=";", dtype=str, keep_default_na=False, encoding="utf-8")


@pytest.fixture(scope="session")
def db():
    """Połączenie tylko do odczytu. Testy są pomijane, gdy bazy nie ma albo jest pusta."""
    try:
        # Bez jednej długiej transakcji, żeby testy nie blokowały równoległego przeładowania.
        with connect(autocommit=True) as conn:
            conn.execute("SET default_transaction_read_only = on")
            for table in ("staging.etl_quality_report", "dw.fact_sales", "dw.fact_stock_daily"):
                exists = conn.execute("SELECT to_regclass(%s)", (table,)).fetchone()[0]
                if not exists or not conn.execute(f"SELECT EXISTS (SELECT 1 FROM {table})").fetchone()[0]:
                    pytest.skip(f"tabela {table} nie istnieje albo jest pusta, najpierw trzeba uruchomić: python -m kawiarnie wszystko")
            yield conn
    except DatabaseError as e:
        pytest.skip(str(e).splitlines()[0])


@pytest.fixture(scope="session")
def journal() -> pd.DataFrame:
    """Dziennik podłożonych błędów z pełnego uruchomienia."""
    if not (RAW / "_dziennik_bledow.csv").exists():
        pytest.skip("brak pliku data/raw/_dziennik_bledow.csv, najpierw trzeba uruchomić: python -m kawiarnie generuj")
    return read_csv(RAW, "_dziennik_bledow")


@pytest.fixture(scope="session")
def small_runs(tmp_path_factory) -> list[Path]:
    """Dwa uruchomienia generatora z tym samym ziarnem, w folderach tymczasowych zamiast data/raw."""
    folders = []
    for name in ("pierwsze", "drugie"):
        data = tmp_path_factory.mktemp(name)
        (data / "slowniki").mkdir()
        for file in ("receptury", "kanaly", "platnosci"):
            (data / "slowniki" / f"{file}.csv").write_bytes((SLOWNIKI / f"{file}.csv").read_bytes())
        with pytest.MonkeyPatch.context() as m:
            for module in (pogoda, slowniki, przebieg):
                m.setattr(module, "RAW", data / "raw")
            pogoda.run()
            przebieg.generate(scale=0.02, seed=7)
        folders.append(data / "raw")
    return folders
