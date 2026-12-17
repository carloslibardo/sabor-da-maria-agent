import random
from decimal import Decimal

import pytest

from sabor.pricing import breakdown, ending_90, min_price, portion_cost, scenarios

D = Decimal


def test_portion_cost_rounds_up():
    assert portion_cost(D("11.4"), 7) == D("1.63")
    assert portion_cost(D("10"), 4) == D("2.50")


def test_minimum_price_follows_the_challenge_formula():
    assert min_price(D("9.00")) == D("10.00")
    assert min_price(D("5.00")) == D("5.56")


def test_breakdown():
    b = breakdown(D("24.90"), D("7.41"))
    assert (b.fee, b.net, b.profit) == (D("2.49"), D("22.41"), D("15.00"))


@pytest.mark.parametrize("raw, expected", [("15.55", "15.90"), ("15.90", "15.90"), ("15.91", "16.90"), ("0.10", "0.90")])
def test_ending_90(raw, expected):
    assert ending_90(D(raw)) == D(expected)


def test_default_scenarios():
    options = scenarios(D("5.13"))
    assert [o.price for o in options] == [D("12.90"), D("15.90"), D("18.90")]
    assert [o.target for o in options] == [D("0.40"), D("0.33"), D("0.28")]
    assert all(o.profit == o.net - D("5.13") for o in options)


def test_cheap_dish_still_gets_distinct_prices():
    assert [o.price for o in scenarios(D("0.30"))] == [D("0.90"), D("1.90"), D("2.90")]


def test_no_hidden_loss_at_the_minimum_price():
    rng = random.Random(7)
    for _ in range(5000):
        cost = D(rng.randint(1, 20000)) / 100
        lowest = breakdown(min_price(cost), cost)
        assert lowest.profit >= 0
        assert lowest.fee + lowest.net == lowest.price
        assert (min_price(cost) - D("0.01")) * D("0.90") < cost
        assert all(o.price >= min_price(cost) for o in scenarios(cost))
