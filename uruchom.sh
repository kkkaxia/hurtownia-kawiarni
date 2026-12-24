#!/usr/bin/env bash
# Przygotowuje środowisko i uruchamia cały projekt.
# Dodatkowe argumenty trafiają do programu, np. ./uruchom.sh --skala 0.05
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONUTF8=1

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Utworzono plik .env. Wpisz w nim hasło do PostgreSQL (DB_PASSWORD) i uruchom skrypt jeszcze raz."
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  python=""
  for candidate in python3.13 python3.12 python3.11 python3.14 python3 python; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; then
      python="$candidate"
      break
    fi
  done
  if [ -z "$python" ]; then
    echo "Nie znaleziono Pythona 3.11 lub nowszego. Można go pobrać ze strony https://www.python.org/downloads/"
    exit 1
  fi
  echo "Tworzenie środowiska .venv"
  "$python" -m venv .venv || { rm -rf .venv; echo "Nie udało się utworzyć .venv. W Debianie i Ubuntu potrzebny jest pakiet python3-venv."; exit 1; }
fi

echo "Instalacja pakietów, za pierwszym razem trwa to kilka minut"
.venv/bin/python -m pip install --quiet --disable-pip-version-check -e .

# Program najpierw łączy się z bazą. Gdy baza nie odpowiada, wypisuje przyczynę i kończy pracę.
# Zapis ${1+"$@"} działa też w bash 3.2 z macOS, gdy nie podano argumentów.
exec .venv/bin/python -m kawiarnie wszystko ${1+"$@"}
