"""Prices of what she must buy: a better source is never replaced by a worse one."""

import pytest

from sabor.consultant import SaborError

DISH = "escondidinho-de-frango"
CREAM = {"ingredient": "creme de leite", "pack_quantity": 200, "pack_unit": "g"}


def quote(table, price, source, **origin):
    return table.agent.purchase_quote("s1", [{**CREAM, "price": price, "source": source, **origin}])


def test_a_guess_does_not_replace_her_price(ready):
    with pytest.raises(SaborError, match=r"já tenho o preço de creme de leite: R\$ 4,50"):
        quote(ready, "0,01", "estimate")


def test_her_price_replaces_a_guess(table):
    table.escondidinho()
    quote(table, 6, "estimate")
    assert table.cream_costs("4,50")["precos_guardados"][0]["preco"] == "R$ 4,50"


def test_an_accepted_dish_keeps_the_price_it_was_accepted_with(table):
    table.escondidinho()
    table.kitchen_is_ready()
    quote(table, "4,50", "web", url="https://www.receitas.com.br/escondidinho")
    table.accepts()
    table.opens("https://mercado.com/creme", "Creme de leite R$ 3,99")
    with pytest.raises(SaborError, match="já tenho o preço"):
        quote(table, "3,99", "web", url="https://mercado.com/creme")
    assert table.cream_costs("5,10")["precos_guardados"][0]["preco"] == "R$ 5,10"


def test_her_price_must_be_the_number_she_said(ready):
    ready.says("o creme de leite subiu, tá 5,20")
    with pytest.raises(SaborError, match=r"não disse R\$ 2,50"):
        quote(ready, "2,50", "maria", quote="o creme de leite subiu")


def test_no_new_dish_while_the_accepted_ones_are_over_the_budget(accepted):
    accepted.cream_costs("85,00")
    accepted.escondidinho(name="Ovo", ingredients=[{"name": "ovo", "quantity": 2, "unit": ""}])
    with pytest.raises(SaborError, match="pratos já aceitos"):
        accepted.accepts("ovo")


def test_no_price_while_the_cost_is_incomplete(accepted):
    accepted.says("olha, acabou a batata")
    accepted.agent.pantry_update("s1", "batata", "kg", "acabou a batata", stock_quantity=0)
    with pytest.raises(SaborError, match="custo deste prato está incompleto"):
        accepted.agent.price_scenarios("s1", DISH)
    accepted.says("vou de 10,90")
    with pytest.raises(SaborError, match="custo deste prato está incompleto"):
        accepted.agent.price_choose("s1", DISH, "10,90", "vou de 10,90")
