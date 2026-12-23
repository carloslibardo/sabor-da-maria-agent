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


def left(table, name="frango"):
    return table.agent.pantry_view(search=name)["itens"][0]["sobra"]


def test_stock_counted_before_cooking_still_reserves_the_accepted_dish(accepted):
    accepted.says("pesei o frango e tem 1,4 kg")
    result = accepted.agent.pantry_update("s1", "peito de frango", "kg", "tem 1,4 kg", stock_quantity=1.4)
    assert (result["estoque_informado"], result["reservado_para_pratos_aceitos"]) == ("1,4 kg", "600 g")
    assert left(accepted) == "800 g"


def test_stock_counted_after_cooking_is_what_is_left(accepted):
    accepted.says("fiz o escondidinho ontem e sobrou 1,4 kg de frango")
    accepted.agent.pantry_update(
        "s1", "peito de frango", "kg", "sobrou 1,4 kg de frango", stock_quantity=1.4, cooked_dishes=["Escondidinho de frango"]
    )
    assert left(accepted) == "1,4 kg"
    assert accepted.agent.dish_check("s1", "escondidinho-de-frango")["custo_ingredientes"] == "R$ 20,04"
    accepted.says("hoje só tem 500 g de frango")
    result = accepted.agent.pantry_update("s1", "peito de frango", "g", "só tem 500 g de frango", stock_quantity=500)
    assert left(accepted) == "500 g" and result["alertas"] == []


def test_feedback_says_that_the_dish_was_cooked(accepted):
    accepted.says("fiz ontem, rendeu 6. Sobrou 1 kg de frango")
    accepted.agent.dish_feedback("s1", "escondidinho-de-frango", "rendeu 6", portions=6)
    accepted.agent.pantry_update("s1", "peito de frango", "kg", "Sobrou 1 kg de frango", stock_quantity=1)
    assert left(accepted) == "1 kg"


def test_only_an_accepted_dish_can_have_been_cooked(ready):
    ready.says("sobrou 1 kg de frango")
    with pytest.raises(SaborError, match="prato aceito"):
        ready.agent.pantry_update(
            "s1", "peito de frango", "kg", "sobrou 1 kg", stock_quantity=1, cooked_dishes=["escondidinho-de-frango"]
        )


def test_stock_must_be_the_number_she_said(table):
    table.says("sobrou meio quilo de frango")
    table.agent.pantry_update("s1", "peito de frango", "g", "sobrou meio quilo", stock_quantity=500)
    assert left(table) == "500 g"
    with pytest.raises(SaborError, match="não disse"):
        table.agent.pantry_update("s1", "peito de frango", "kg", "sobrou meio quilo", stock_quantity=3)


def test_pack_size_after_a_stock_correction_converts_the_stock(table):
    table.says("tenho 2 potes de cobertura, cada um de 1 kg")
    table.agent.pantry_update("s1", "Cobertura de chocolate", "un", "tenho 2 potes de cobertura", stock_quantity=2)
    table.agent.pantry_update("s1", "Cobertura de chocolate", "kg", "cada um de 1 kg", pack_quantity=1)
    assert left(table, "Cobertura de chocolate") == "2 kg"


PEPPER = [
    {"name": "ovo", "quantity": 2, "unit": ""},
    {"name": "pimenta-do-reino", "to_taste": True},
    {"name": "orégano", "quantity": 1, "unit": "colher de chá"},
]


def test_seasoning_she_has_at_home_costs_nothing(ready):
    result = ready.escondidinho(ingredients=PEPPER)
    assert [b["pergunta"] for b in result["pendencias"]] == [
        f"Você tem {name} em casa? Se não tiver, quanto custa e em que tamanho?" for name in ("pimenta-do-reino", "orégano")
    ]
    ready.says("tenho pimenta sim, e orégano também tenho")
    ready.agent.pantry_update("s1", "pimenta-do-reino", quote="tenho pimenta sim", has_at_home=True)
    ready.agent.pantry_update("s1", "orégano", quote="orégano também tenho", has_at_home=True)
    check = ready.agent.dish_check("s1", "escondidinho-de-frango")
    assert check["pendencias"] == [] and check["compras_deste_prato"] == "R$ 0,00"


def test_only_seasoning_can_be_free(ready):
    ready.says("tenho camarão em casa, e não tenho pimenta")
    with pytest.raises(SaborError, match="não está na despensa"):
        ready.agent.pantry_update("s1", "camarão", quote="tenho camarão em casa", has_at_home=True)
    with pytest.raises(SaborError, match="disse que não"):
        ready.agent.pantry_update("s1", "pimenta", quote="tenho pimenta", has_at_home=True)


def test_a_wrong_pack_size_can_be_corrected(table):
    table.says("tenho 2 potes de cobertura, cada um de 500 g")
    table.agent.pantry_update("s1", "Cobertura de chocolate", "un", "tenho 2 potes de cobertura", stock_quantity=2)
    table.agent.pantry_update("s1", "Cobertura de chocolate", "g", "cada um de 500 g", pack_quantity=500)
    table.says("ih, errei, o pote de cobertura é de 1 kg")
    table.agent.pantry_update("s1", "Cobertura de chocolate", "kg", "é de 1 kg", pack_quantity=1)
    assert left(table, "Cobertura de chocolate") == "2 kg"


def test_a_seasoning_she_had_can_run_out(ready):
    ready.says("orégano eu tenho")
    ready.agent.pantry_update("s1", "orégano", quote="orégano eu tenho", has_at_home=True)
    ready.says("ih, acabou o orégano, não tenho mais")
    ready.agent.pantry_update("s1", "orégano", "g", "acabou o orégano", stock_quantity=0)
    result = ready.escondidinho(ingredients=[{"name": "orégano", "quantity": 1, "unit": "colher de chá"}])
    assert result["pendencias"]


def test_leftover_of_a_bought_item_can_be_counted(table):
    table.kitchen_is_ready()
    table.escondidinho(name="Moqueca", ingredients=[{"name": "camarão", "quantity": 200, "unit": "g"}])
    said = "camarão de 1 kg custa 60 reais"
    table.says(said)
    offer = {"ingredient": "camarão", "pack_quantity": 1, "pack_unit": "kg", "price": 60, "source": "maria", "quote": said}
    table.agent.purchase_quote("s1", [offer])
    table.accepts("moqueca")
    table.says("fiz a moqueca, o resto do camarão estragou, sobrou 0 g de camarão")
    result = table.agent.pantry_update("s1", "camarão", "g", "sobrou 0 g de camarão", stock_quantity=0, cooked_dishes=["Moqueca"])
    assert result["item"]["sobra"] == "0 g"
