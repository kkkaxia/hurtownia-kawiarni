"""Wiersz poleceń: python -m kawiarnie <krok>."""

from __future__ import annotations

import argparse
import logging
import sys
import time

from kawiarnie.config import DEFAULT_SEED, ensure_database

log = logging.getLogger("kawiarnie")

STEPS = {
    "pogoda": "zapisuje pogodę z Open-Meteo do data/raw",
    "generuj": "tworzy syntetyczne dane sprzedaży i magazynu w data/raw",
    "etl": "czyści dane regułami R01-R15 i ładuje schemat staging",
    "hurtownia": "buduje schemat dw, ładuje go ze staging i sprawdza spójność",
    "analizy": "liczy reguły asocjacyjne, prognozę utargu i analizę przekrojową",
    "olap": "wykonuje 12 zapytań OLAP i zapisuje wyniki w docs/olap",
    "raporty": "zapisuje raport jakości, liczby, wykresy i diagram w docs",
}


def run_step(name: str, scale: float, seed: int, refresh_weather: bool) -> None:
    """Uruchamia jeden krok. Moduły ładują się dopiero wtedy, gdy są potrzebne."""
    if name == "pogoda":
        from kawiarnie import pogoda

        pogoda.run(refresh_weather)
    elif name == "generuj":
        from kawiarnie.generator import generate

        generate(scale, seed)
    elif name == "etl":
        from kawiarnie.etl import run_etl

        run_etl()
    elif name == "hurtownia":
        from kawiarnie import hurtownia

        hurtownia.run()
    elif name == "analizy":
        from kawiarnie.mining import run_all

        run_all()
    elif name == "olap":
        from kawiarnie import olap

        olap.run()
    elif name == "raporty":
        from kawiarnie import raporty

        raporty.run()


def build_parser() -> argparse.ArgumentParser:
    """Buduje opis poleceń widoczny po --help."""
    steps = "\n".join(f"  {k:<10} {v}" for k, v in STEPS.items())
    p = argparse.ArgumentParser(
        prog="python -m kawiarnie", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Hurtownia danych sieci kawiarni: od plików CSV do wyników analiz.",
        epilog=f"kroki:\n{steps}\n  {'wszystko':<10} wykonuje wszystkie kroki po kolei",
    )
    p.add_argument("krok", choices=[*STEPS, "wszystko"], metavar="krok", help="nazwa kroku z listy poniżej")
    p.add_argument("--skala", type=float, default=1.0, help="ułamek liczby paragonów, np. 0.05 do szybkiej próby")
    p.add_argument("--seed", type=int, default=DEFAULT_SEED, help="ziarno generatora liczb losowych")
    p.add_argument("--odswiez-pogode", action="store_true", help="pobierz pogodę z sieci zamiast z zapisanej kopii")
    return p


def main(argv: list[str] | None = None) -> int:
    """Uruchamia wybrany krok i zwraca kod wyjścia."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if not 0.01 <= args.skala <= 1:
        print("Parametr --skala musi mieścić się między 0.01 a 1.", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    steps = list(STEPS) if args.krok == "wszystko" else [args.krok]
    try:
        if set(steps) - {"pogoda", "generuj"} and ensure_database():
            log.info("Utworzono bazę danych projektu")
        for name in steps:
            t = time.perf_counter()
            run_step(name, args.skala, args.seed, args.odswiez_pogode)
            log.info("Krok %s zakończony, %.1f s", name, time.perf_counter() - t)
    except RuntimeError as e:  # brak bazy albo nieudana kontrola danych
        print(f"\nBŁĄD: {e}", file=sys.stderr)
        return 1
    except FileNotFoundError as e:
        print(f"\nBŁĄD: brakuje pliku {e.filename}. Uruchom wcześniejsze kroki albo krok wszystko.", file=sys.stderr)
        return 1
    return 0
