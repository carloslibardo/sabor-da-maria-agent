"""User story 4: what is missing and whether it fits R$ 80.00."""

import pytest

from sabor.consultant import SaborError


def chicken(table, name, grams):
    return table.escondidinho(name=name, ingredients=[{"name": "peito de frango", "quantity": grams, "unit": "g"}])


def line(result, name):
    return next(i for i in result["ingredientes"] if i["item"] == name)


def test_second_dish_sees_only_what_is_left(table):
    table.kitchen_is_ready()
    chicken(table, "Frango um", 1500)
    table.accepts("frango-um")
    chicken(table, "Frango dois", 800)
    table.kitchen_is_ready()
    second = table.agent.dish_check("s1", "Frango dois")
    assert line(second, "peito de frango") | {"custo_no_prato": ""} == {
        "item": "peito de frango",
        "precisa": "800 g",
        "da_despensa": "500 g",
        "falta": "300 g",
        "custo_no_prato": "",
    }


def test_withdrawing_gives_stock_and_budget_back(accepted):
    accepted.says("desisti do escondidinho")
    accepted.agent.dish_decide("s1", "escondidinho-de-frango", "withdraw", "desisti do escondidinho")
    assert accepted.agent.menu_summary()["orcamento"]["livre"] == "R$ 80,00"
    assert accepted.agent.pantry_view(search="frango")["itens"][0]["sobra"] == "2 kg"


def test_budget_counts_whole_packs(table):
    table.kitchen_is_ready()
    table.escondidinho(batches=2)
    result = table.cream_costs("45,00")
    assert result["falta_por_prato"]["escondidinho-de-frango"] == [
        "Quer trocar um ingrediente, fazer menos, ou escolher outro prato?"
    ]
    with pytest.raises(SaborError) as error:
        table.accepts()
    assert error.value.payload["pendencias"][0]["detalhe"] == "as compras somam R$ 90,00 e sobram R$ 80,00"


def test_exactly_the_budget_is_allowed(table):
    table.kitchen_is_ready()
    table.escondidinho()
    table.cream_costs("80,00")
    assert table.accepts()["orcamento"]["livre"] == "R$ 0,00"


def test_budget_is_shared_between_dishes(table):
    table.kitchen_is_ready()
    table.escondidinho()
    table.cream_costs("50,00")
    table.accepts()
    second = table.escondidinho(name="Outro escondidinho")
    assert "passa_do_orcamento" in [b["tipo"] for b in second["pendencias"]]


def test_a_guess_needs_her_confirmation(table):
    table.kitchen_is_ready()
    table.escondidinho()
    offer = {"ingredient": "creme de leite", "pack_quantity": 200, "pack_unit": "g", "price": 4.5}
    table.agent.purchase_quote("s1", [{**offer, "source": "estimate"}])
    with pytest.raises(SaborError) as error:
        table.accepts()
    assert error.value.payload["pendencias"][0]["tipo"] == "price_estimated"


def test_web_price_must_be_on_the_opened_page(table):
    table.escondidinho()
    offer = {
        "ingredient": "creme de leite",
        "pack_quantity": 200,
        "pack_unit": "g",
        "source": "web",
        "url": "https://www.receitas.com.br/escondidinho",
    }
    with pytest.raises(SaborError, match="não aparece na página"):
        table.agent.purchase_quote("s1", [{**offer, "price": 3.99}])
    assert table.agent.purchase_quote("s1", [{**offer, "price": 4.50}])["ok"]


def test_price_increase_after_acceptance_raises_an_alert(accepted):
    result = accepted.cream_costs("90,00")
    assert result["alertas"] == ["As compras somam R$ 90,00 e passam do orçamento de R$ 80,00."]


def test_price_for_something_no_dish_uses_is_reported(table):
    table.says("palmito custa 20 reais o vidro de 300 g")
    result = table.agent.purchase_quote(
        "s1",
        [
            {
                "ingredient": "palmito",
                "pack_quantity": 300,
                "pack_unit": "g",
                "price": 20,
                "source": "maria",
                "quote": "palmito custa 20 reais",
            }
        ],
    )
    assert result["nao_usados_em_nenhum_prato"] == ["palmito"]


def test_a_cooked_dish_off_the_menu_stays_eaten_and_paid(accepted):
    accepted.says("fiz ontem, rendeu 6 porções")
    accepted.agent.dish_feedback("s1", "escondidinho-de-frango", "rendeu 6 porções", portions=6)
    accepted.says("não quero mais vender o escondidinho")
    accepted.agent.dish_decide("s1", "escondidinho-de-frango", "withdraw", "não quero mais vender o escondidinho")
    summary = accepted.agent.menu_summary()
    assert summary["aceitos"] == [] and summary["orcamento"]["livre"] == "R$ 75,50"
    assert accepted.agent.pantry_view(search="frango")["itens"][0]["sobra"] == "1,4 kg"


def quote(table, name, price):
    said = f"{name} de 1 kg custa {price} reais"
    table.says(said)
    offer = {"ingredient": name, "pack_quantity": 1, "pack_unit": "kg", "price": price, "source": "maria", "quote": said}
    return table.agent.purchase_quote("s1", [offer])


def test_a_new_quote_does_not_rewrite_what_a_cooked_dish_paid(table):
    table.kitchen_is_ready()
    shrimp = [{"name": "camarão", "quantity": 1, "unit": "kg"}]
    table.escondidinho(name="Moqueca", ingredients=shrimp)
    quote(table, "camarão", 50)
    table.accepts("moqueca")
    table.says("comprei e fiz ontem, rendeu 6")
    table.agent.dish_feedback("s1", "moqueca", "rendeu 6", portions=6)
    table.escondidinho(name="Bobo", ingredients=shrimp)
    result = quote(table, "camarão", 35)
    assert result["orcamento"]["comprometido"] == "R$ 50,00"
    table.kitchen_is_ready()
    with pytest.raises(SaborError) as error:
        table.accepts("bobo")
    assert "passa_do_orcamento" in [b["tipo"] for b in error.value.payload["pendencias"]]


def test_what_she_finds_at_home_was_not_bought(table):
    table.kitchen_is_ready()
    table.escondidinho(ingredients=[{"name": "peito de frango", "quantity": 5, "unit": "kg"}])
    quote(table, "peito de frango", 20)
    table.accepts()
    table.says("achei mais frango no freezer, são 5 kg de frango")
    table.agent.pantry_update("s1", "peito de frango", "kg", "são 5 kg de frango", stock_quantity=5)
    assert table.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 0,00"


def test_the_agent_asks_when_nobody_knows_if_it_was_bought(table):
    table.kitchen_is_ready()
    table.escondidinho(ingredients=[{"name": "peito de frango", "quantity": 5, "unit": "kg"}])
    quote(table, "peito de frango", 20)
    table.accepts()
    said = "são 5 kg de frango"
    table.says(said)
    first = table.agent.pantry_update("s1", "peito de frango", "kg", said, stock_quantity=5)
    assert "pergunte se já comprou" in first["conferir"]
    assert table.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 60,00"
    table.says("ainda não")
    table.agent.pantry_update("s1", "peito de frango", "kg", said, stock_quantity=5)
    assert table.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 0,00"


def test_counting_after_shopping_does_not_give_the_money_back(table):
    table.kitchen_is_ready()
    table.escondidinho(ingredients=[{"name": "peito de frango", "quantity": 5, "unit": "kg"}])
    quote(table, "peito de frango", 20)
    assert table.accepts()["orcamento"]["comprometido"] == "R$ 60,00"
    for said in ("comprei o frango, agora tenho 5 kg de frango", "conferi, são 5 kg de frango"):
        table.says(said)
        table.agent.pantry_update("s1", "peito de frango", "kg", said, stock_quantity=5)
        assert table.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 60,00"
    assert table.agent.dish_check("s1", "escondidinho-de-frango")["custo_ingredientes"] == "R$ 88,00"
