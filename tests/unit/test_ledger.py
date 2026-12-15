from decimal import Decimal

import pytest

from sabor.ledger import Ledger, Need, Offer
from sabor.pantry import load_pantry

from .helpers import REAL_SHEET

D = Decimal


def need(name, quantity, unit="g", **extra):
    key = {"frango": "peito de frango"}.get(name, name)
    return Need(key=key, name=name, quantity=None if quantity is None else D(quantity), unit=unit, **extra)


@pytest.fixture
def ledger():
    offers = {
        "creme de leite": Offer("creme de leite", D(200), "g", D("4.50"), "maria"),
        "peito de frango": Offer("peito de frango", D(1000), "g", D("18.00"), "maria"),
    }
    return Ledger(load_pantry(REAL_SHEET), offers)


def test_cost_uses_amount_used_times_unit_cost(ledger):
    plan = ledger.plan([need("frango", 600), need("cebola", 150), need("ovos", 3, "un")])
    assert [line.cost for line in plan.lines] == [D("8.400"), D("0.600"), D("2.4")]
    assert plan.cost == D("11.4")
    assert plan.purchase_total == 0


def test_missing_item_buys_whole_packs_and_costs_only_what_is_used(ledger):
    plan = ledger.plan([need("creme de leite", 300)])
    line = plan.lines[0]
    assert (line.from_stock, line.to_buy, line.packs, line.purchase_total) == (0, 300, 2, D("9.00"))
    assert line.cost == D("6.75")


def test_leftover_of_a_pack_serves_the_next_dish(ledger):
    ledger.commit([need("creme de leite", 300)])
    plan = ledger.plan([need("creme de leite", 100)])
    assert plan.purchase_total == 0
    assert plan.cost == D("2.25")
    assert ledger.spent == D("9.00")


def test_accepted_dish_reduces_stock(ledger):
    ledger.commit([need("frango", 1500)])
    plan = ledger.plan([need("frango", 800)])
    line = plan.lines[0]
    assert (line.from_stock, line.to_buy, line.packs) == (500, 300, 1)
    assert line.cost == D(500) * D("0.014") + D(300) * D("0.018")


def test_planning_does_not_change_the_ledger(ledger):
    ledger.plan([need("frango", 1500)])
    assert ledger.available("peito de frango") == 2000


def test_the_same_item_twice_in_a_recipe_shares_the_stock(ledger):
    plan = ledger.plan([need("ovos", 20, "un"), need("ovos", 15, "un")])
    assert plan.lines[1].from_stock == 10
    assert [p.kind for p in plan.problems] == ["price_missing"]


def test_problems(ledger):
    plan = ledger.plan(
        [
            need("leite condensado", 395),
            need("sal", None, to_taste=True),
            need("cobertura de chocolate", None, problem="pack_size"),
            need("creme de leite", 100, "ml"),
        ]
    )
    assert [(p.kind, p.name) for p in plan.problems] == [
        ("price_missing", "leite condensado"),
        ("pack_size", "cobertura de chocolate"),
        ("unit", "creme de leite"),
    ]


def test_to_taste_item_that_is_not_in_the_pantry_must_be_bought(ledger):
    plan = ledger.plan([need("pimenta do reino", None, to_taste=True)])
    assert [p.kind for p in plan.problems] == ["price_missing"]


def test_estimated_price_is_a_problem_until_confirmed():
    offers = {"creme de leite": Offer("creme de leite", D(200), "g", D("4.50"), "estimate")}
    plan = Ledger(load_pantry(REAL_SHEET), offers).plan([need("creme de leite", 100)])
    assert [p.kind for p in plan.problems] == ["price_estimated"]
    assert plan.purchase_total == D("4.50")
