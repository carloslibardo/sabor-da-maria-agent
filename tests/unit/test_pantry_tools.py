import pytest

from sabor.consultant import SaborError

CHOCOLATE = [{"name": "cobertura de chocolate", "quantity": 200, "unit": "g"}]


def test_view_shows_stock_unit_cost_and_sheet_warnings(table):
    view = table.agent.pantry_view()
    assert len(view["itens"]) == 37
    assert {"item": "Peito de frango", "sobra": "2 kg", "custo": "R$ 14,00 por kg"} in view["itens"]
    assert "Cobertura de chocolate" in view["avisos_da_planilha"][0]


def test_unknown_pack_size_is_asked_and_then_used(table):
    result = table.escondidinho(ingredients=CHOCOLATE)
    assert "Quanto vem na embalagem de cobertura de chocolate?" in [b["pergunta"] for b in result["pendencias"]]
    table.says("o pote da cobertura é de 1 kg")
    table.agent.pantry_update("s1", "Cobertura de chocolate", "kg", "cobertura é de 1 kg", pack_quantity=1)
    result = table.agent.dish_check("s1", "escondidinho-de-frango")
    assert result["ingredientes"][0]["custo_no_prato"] == "R$ 15,98"


def test_stock_correction(table):
    table.says("o leite acabou ontem")
    result = table.agent.pantry_update("s1", "leite integral", "L", "o leite acabou", stock_quantity=0)
    assert result["item"]["sobra"] == "0 ml"


def test_corrections_need_her_words_and_one_change_at_a_time(table):
    with pytest.raises(SaborError, match="não encontrei"):
        table.agent.pantry_update("s1", "leite integral", "L", "acabou", stock_quantity=0)
    table.says("acabou o leite")
    with pytest.raises(SaborError, match="um de cada vez"):
        table.agent.pantry_update("s1", "leite integral", "L", "acabou o leite")
    with pytest.raises(SaborError, match="já diz o tamanho"):
        table.agent.pantry_update("s1", "leite integral", "L", "acabou o leite", pack_quantity=1)
