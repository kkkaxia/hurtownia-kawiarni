"""Wskaźniki czystych danych muszą mieścić się w celach kalibracji."""

import json

import pytest

from kawiarnie.config import RAW
from kawiarnie.generator.kalibracja import TARGETS


@pytest.fixture(scope="module")
def indicators() -> dict[str, float]:
    path = RAW / "_kalibracja.json"
    if not path.exists():
        pytest.skip("brak pliku data/raw/_kalibracja.json, najpierw trzeba uruchomić: python -m kawiarnie generuj")
    result = json.loads(path.read_text(encoding="utf-8"))
    if result["skala"] != 1:
        pytest.skip(f"cele dotyczą pełnej skali, a dane powstały ze skalą {result['skala']}")
    return result["wskazniki"]


@pytest.mark.parametrize("name", TARGETS)
def test_indicator_in_target_range(indicators, name):
    low, high = TARGETS[name]
    assert low <= indicators[name] <= high
