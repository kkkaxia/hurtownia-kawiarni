"""Pobieranie rzeczywistej pogody z Open-Meteo dla czterech miast."""

from __future__ import annotations

import logging

import pandas as pd
import requests

from kawiarnie.config import DATE_FROM, DATE_TO, RAW, SLOWNIKI

log = logging.getLogger(__name__)
URL = "https://archive-api.open-meteo.com/v1/archive"
SAVED_COPY = SLOWNIKI / "pogoda_open_meteo_2024_2025.csv"
CITIES = {
    "Lublin": (51.2465, 22.5684),
    "Warszawa": (52.2297, 21.0122),
    "Kraków": (50.0647, 19.945),
    "Gdańsk": (54.352, 18.6466),
}
DAILY = [
    "weather_code", "temperature_2m_mean", "temperature_2m_max", "temperature_2m_min",
    "precipitation_sum", "rain_sum", "snowfall_sum", "precipitation_hours",
    "sunshine_duration", "wind_speed_10m_max",
]  # fmt: skip


def download() -> pd.DataFrame:
    """Pobiera dane dzienne dla wszystkich miast. Serwis nie wymaga klucza."""
    frames = []
    for city, (lat, lon) in CITIES.items():
        r = requests.get(URL, timeout=30, params={
            "latitude": lat, "longitude": lon, "start_date": DATE_FROM, "end_date": DATE_TO,
            "daily": ",".join(DAILY), "timezone": "Europe/Warsaw",
        })
        r.raise_for_status()
        df = pd.DataFrame(r.json()["daily"]).rename(columns={"time": "date"})
        df.insert(0, "city", city)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def run(refresh: bool = False) -> pd.DataFrame:
    """Zapisuje pogodę do data/raw. Domyślnie bierze zapisaną kopię, żeby wynik był powtarzalny."""
    df = None
    if refresh or not SAVED_COPY.exists():
        try:
            df = download()
            log.info("Pogoda: pobrano %d wierszy z Open-Meteo", len(df))
        except requests.RequestException as e:
            log.warning("Pogoda: brak połączenia z Open-Meteo (%s), użyto zapisanej kopii", type(e).__name__)
    if df is None:
        df = pd.read_csv(SAVED_COPY)
        log.info("Pogoda: wczytano %d wierszy z zapisanej kopii Open-Meteo", len(df))
    RAW.mkdir(parents=True, exist_ok=True)
    df.to_csv(RAW / "pogoda.csv", sep=";", index=False, encoding="utf-8", lineterminator="\n")
    return df
