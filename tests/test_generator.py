"""Powtarzalność generatora i fakty kalendarzowe."""

import pandas as pd
import pytest

from kawiarnie.generator.slowniki import in_season
from kawiarnie.kalendarz import build_calendar


@pytest.fixture(scope="module")
def calendar() -> pd.DataFrame:
    return build_calendar().set_index("full_date")


def test_same_seed_gives_identical_files(small_runs):
    first, second = ({p.name: p.read_bytes() for p in folder.iterdir()} for folder in small_runs)
    assert first.keys() == second.keys()
    assert [name for name in first if first[name] != second[name]] == []


def test_christmas_eve_is_a_holiday_since_2025(calendar):
    assert calendar.is_holiday["2024-12-24"] == 0
    assert calendar.is_holiday["2025-12-24"] == 1


def test_trading_sundays(calendar):
    trading = calendar[calendar.is_trading_sunday == 1]
    assert set(trading.day_name) == {"niedziela"}
    assert trading.groupby(trading.index.str[:4]).size().to_dict() == {"2024": 7, "2025": 8}


def test_closed_days(calendar):
    assert list(calendar.index[calendar.is_closed == 1]) == [
        "2024-01-01", "2024-03-31", "2024-12-25", "2025-01-01", "2025-04-20", "2025-12-25"]


@pytest.mark.parametrize(("day", "expected"), [
    ("2024-11-14", False), ("2024-11-15", True), ("2025-01-01", True), ("2025-02-15", True), ("2025-02-16", False)])
def test_season_crossing_new_year(day, expected):
    assert in_season(pd.Timestamp(day), "11-15", "02-15") is expected


def test_product_without_season_is_always_available():
    assert in_season(pd.Timestamp("2024-07-01"), float("nan"), float("nan"))
