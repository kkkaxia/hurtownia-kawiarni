"""Partie FIFO, terminy ważności i obecny sposób zamawiania."""

import numpy as np
import pytest

from kawiarnie.magazyn import Batches, cover_days, order_quantity, parse_delivery_days

WEEK = np.arange(14) % 7


def test_oldest_batch_is_used_first():
    b = Batches(shelf_life=2)
    b.deliver(10, day=0)
    b.deliver(5, day=1)
    b.use(12)
    assert b.total == 3
    assert b.expire(1) == 0, "pierwsza partia została zużyta, druga jest jeszcze ważna"
    assert b.expire(2) == 3
    assert b.total == 0


def test_batch_expires_in_the_evening_of_its_last_day():
    b = Batches(shelf_life=3)
    b.deliver(7, day=0)
    assert [b.expire(d) for d in range(4)] == [0, 0, 7, 0]


def test_cannot_use_more_than_stock():
    b = Batches(shelf_life=5)
    b.deliver(4, day=0)
    with pytest.raises(ValueError, match="większe niż zapas"):
        b.use(5)
    assert b.total == 4


def test_parse_delivery_days():
    assert parse_delivery_days("pon,śr,pt") == {0, 2, 4}
    assert parse_delivery_days("codziennie") == set(range(7))


@pytest.mark.parametrize(("day", "schedule", "expected"), [
    (0, "pon", [0, 1, 2, 3, 4, 5, 6]),
    (4, "pon,śr,pt", [4, 5, 6]),
    (3, "codziennie", [3]),
    (12, "pon", [12, 13]),  # koniec kalendarza
])
def test_cover_days(day, schedule, expected):
    assert cover_days(day, WEEK, parse_delivery_days(schedule)) == expected


@pytest.mark.parametrize(("expected", "stock", "shelf_life", "result"), [
    (100, 0, 2, 120),    # 100 plus 12% zapasu, w górę do opakowań po 30
    (100, 113, 2, 0),    # stan wystarcza
    (0, 0, 2, 30),       # zawsze co najmniej jedno opakowanie
    (100, 0, 30, 210),   # surowiec trwały: dodatkowo 7 dni po 10
])
def test_order_quantity(expected, stock, shelf_life, result):
    assert order_quantity(expected, stock, pack=30, daily_mean=10, shelf_life=shelf_life) == result


def test_order_quantity_without_margin():
    assert order_quantity(90, 0, pack=30, daily_mean=10, shelf_life=2, margin=0) == 90
