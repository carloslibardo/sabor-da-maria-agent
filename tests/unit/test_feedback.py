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
