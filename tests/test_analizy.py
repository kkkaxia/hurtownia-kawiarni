"""Testy analiz na małych danych, bez bazy: lift, próg opłacalności i wybór godzin."""

from types import SimpleNamespace

import pandas as pd
import pytest

from kawiarnie.mining.przekroj import best_hours
from kawiarnie.mining.reguly import rule_lift, set_economics


def test_lift_counts_pairs_against_chance():
    """Kawa jest na 2 z 4 paragonów, ciasto na 2 z 4, razem na 2. Przypadek dałby 1, więc lift wynosi 2."""
    basket = pd.DataFrame({"kawa": [True, True, False, False], "ciasto": [True, True, False, False]})
    assert rule_lift(basket, frozenset({"kawa"}), frozenset({"ciasto"})) == pytest.approx(2)


def test_break_even_covers_lost_discount():
    """Przy wyliczonej liczbie dodatkowych zestawów zysk jest równy rabatowi oddanemu stałym klientom."""
    coffee, addon = SimpleNamespace(unit_price=10.0, unit_cost=2.0), SimpleNamespace(unit_price=20.0, unit_cost=5.0)
    s = set_economics(pairs=12, coffee_only=100, coffee=coffee, addon=addon)
    assert s["price_set"] == 27.0
    assert s["extra_sets_needed"] * (s["margin_set"] - s["margin_coffee_only"]) == pytest.approx(12 * 3)
    assert s["conversion_needed"] == pytest.approx(0.03)


def test_best_hours_are_the_busiest_adjacent_pair():
    """Pojedyncza najlepsza godzina to 6, ale najwięcej paragonów mają razem godziny 8 i 9."""
    h = pd.DataFrame({"hour": [6, 7, 8, 9], "receipts": [10, 1, 8, 9]})
    assert best_hours(h) == (8, 9)
