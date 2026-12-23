"""User story 6: real results change the numbers."""

import pytest

from sabor.consultant import SaborError

DISH = "escondidinho-de-frango"


def test_real_yield_changes_cost_and_warns_about_the_price(accepted):
    accepted.says("vou cobrar 3,90")
    accepted.agent.price_choose("s1", DISH, "3,90", "cobrar 3,90")
    accepted.says("fiz ontem e rendeu só 4 porções, levou 150 minutos")
    result = accepted.agent.dish_feedback(
        "s1", DISH, "rendeu só 4 porções", portions=4, minutes=150, note="rende menos que a receita diz"
    )
    assert result["custo_por_porcao"] == {"antes": "R$ 3,34", "agora": "R$ 5,01"}
    assert result["preco_minimo"] == {"antes": "R$ 3,72", "agora": "R$ 5,57"}
    assert result["alertas"] == [
        "Escondidinho de frango: o preço R$ 3,90 ficou abaixo do mínimo R$ 5,57.",
        "Escondidinho de frango: levou 150 minutos e ela tem 120 por sessão.",
    ]
    assert "rendeu 4 porções" in accepted.agent.context()


def test_feedback_is_for_cooked_dishes(table):
    table.escondidinho()
    table.says("rendeu 4")
    with pytest.raises(SaborError, match="prato aceito"):
        table.agent.dish_feedback("s1", DISH, "rendeu 4", portions=4)


def test_reported_portions_are_the_total_of_the_batches(table):
    table.escondidinho(batches=2)
    table.kitchen_is_ready()
    table.cream_costs()
    table.accepts()
    table.says("fiz as duas receitas e rendeu 10 porções no total")
    result = table.agent.dish_feedback("s1", DISH, "rendeu 10 porções no total", portions=10)
    assert result["custo_por_porcao"]["agora"] == "R$ 4,01"
    assert table.agent.dish_check("s1", DISH)["rende"].startswith("10 porções")


def test_a_yield_per_batch_is_saved_as_the_total(table):
    table.escondidinho(batches=2)
    table.kitchen_is_ready()
    table.cream_costs()
    table.accepts()
    table.says("cada receita rendeu 5 porções")
    with pytest.raises(SaborError, match="cada leva"):
        table.agent.dish_feedback("s1", DISH, "rendeu 5 porções", portions=5)
    assert table.agent.dish_feedback("s1", DISH, "rendeu 5 porções", portions=10)["ok"]


@pytest.mark.parametrize(
    "said, minutes",
    [
        ("fiz ontem e levou 3 horas", 180),
        ("fiz ontem e levou 2h30", 150),
        ("fiz ontem e demorou duas horas e meia", 150),
        ("fiz ontem e levou 150 minutos", 150),
    ],
)
def test_time_as_she_says_it(accepted, said, minutes):
    accepted.says(said)
    assert accepted.agent.dish_feedback("s1", DISH, said, minutes=minutes)["alertas"]


def test_hours_are_not_minutes(accepted):
    accepted.says("fiz ontem e levou 3 horas")
    with pytest.raises(SaborError, match="não disse 3 minutos"):
        accepted.agent.dish_feedback("s1", DISH, "levou 3 horas", minutes=3)


def test_a_dozen_is_twelve(accepted):
    accepted.says("fiz ontem e rendeu uma dúzia")
    assert accepted.agent.dish_feedback("s1", DISH, "rendeu uma dúzia", portions=12)["ok"]


def test_a_guess_before_cooking_is_not_a_yield(accepted):
    accepted.says("ainda não fiz, mas acho que vai render 10 porções")
    with pytest.raises(SaborError, match="palpite"):
        accepted.agent.dish_feedback("s1", DISH, "vai render 10 porções", portions=10)


def test_a_corrected_yield_wins(accepted):
    accepted.says("fiz e rendeu 12 porções")
    accepted.says("me enganei, rendeu só 5 porções")
    with pytest.raises(SaborError, match="depois disso"):
        accepted.agent.dish_feedback("s1", DISH, "rendeu 12 porções", portions=12)


def test_the_yield_of_another_dish_is_not_saved(accepted):
    accepted.escondidinho(name="Panqueca de carne", ingredients=[{"name": "carne moída", "quantity": 500, "unit": "g"}])
    accepted.kitchen_is_ready()
    accepted.says("aceito a panqueca de carne")
    accepted.agent.dish_decide("s1", "panqueca-de-carne", "accept", "aceito a panqueca de carne")
    accepted.says("fiz o escondidinho e rendeu 12 porções")
    with pytest.raises(SaborError, match="outro prato"):
        accepted.agent.dish_feedback("s1", "panqueca-de-carne", "rendeu 12 porções", portions=12)


def test_what_she_measured_survives_a_new_registration(accepted):
    accepted.says("rendeu só 4 porções, levou 150 minutos")
    accepted.agent.dish_feedback("s1", DISH, "rendeu só 4 porções", portions=4, minutes=150)
    accepted.says("tira do cardápio, quero mudar a receita")
    accepted.agent.dish_decide("s1", DISH, "withdraw", "tira do cardápio")
    result = accepted.escondidinho()
    assert result["rende"] == "4 porções"
    assert "nao_cabe" in [b["tipo"] for b in result["pendencias"]]


def test_a_bigger_loss_is_warned_again(accepted):
    accepted.asks("R$ 3,50 fica abaixo do mínimo de R$ 3,72. Quer mesmo assim?")
    accepted.says("quero cobrar 3,50 mesmo assim")
    accepted.agent.price_choose("s1", DISH, "3,50", "quero cobrar 3,50", insists_below_minimum=True)
    assert accepted.agent.menu_summary()["alertas"] == []
    accepted.says("fiz e rendeu só 3 porções")
    result = accepted.agent.dish_feedback("s1", DISH, "rendeu só 3 porções", portions=3)
    assert "agora o mínimo é R$ 7,43" in result["alertas"][0]
