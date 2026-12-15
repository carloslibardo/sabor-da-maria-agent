"""User story 3: recipes come from pages the agent opened."""

import pytest

from sabor.consultant import SaborError


def test_a_link_that_was_never_opened_is_refused(table):
    with pytest.raises(SaborError, match="não foi aberta"):
        table.escondidinho(source_url="https://www.receitas.com.br/inventada")


def test_lines_that_do_not_match_the_page_are_marked(table):
    ingredients = [
        {"name": "peito de frango", "quantity": 900, "unit": "g", "source_text": "600 g de peito de frango"},
        {"name": "bacon", "quantity": 100, "unit": "g", "source_text": "100 g de bacon"},
        {"name": "batata", "quantity": 1, "unit": "kg", "source_text": "1 kg de batata"},
    ]
    lines = table.escondidinho(ingredients=ingredients)["ingredientes_registrados"]
    assert [line.get("conferir") for line in lines] == [
        "a página diz “600 g de peito de frango”",
        "não achei esta linha na página",
        None,
    ]


def test_words_outside_the_preparation_do_not_create_requirements(table):
    table.opens("https://a.com/x", "Batedeira em promoção! Ingredientes: 1 ovo. Modo de preparo: frite o ovo.")
    result = table.escondidinho(
        name="Ovo",
        source_url="https://a.com/x",
        steps="Frite o ovo",
        ingredients=[{"name": "ovo", "quantity": 1, "unit": "un", "source_text": "1 ovo"}],
    )
    assert "batedeira" not in {r["o_que"] for r in result["requisitos"]}


def test_her_own_recipe_needs_her_words(table):
    changes = {"source_url": "", "own_recipe_quote": "receita da minha mãe"}
    table.says("tenho uma receita da minha mãe de frango com batata")
    assert table.escondidinho(**changes)["fonte"] == "receita dela"
    table.new_session()
    table.says("oi")
    with pytest.raises(SaborError):
        table.escondidinho(**changes)


def test_source_is_required_and_unique(table):
    with pytest.raises(SaborError, match="de onde veio"):
        table.escondidinho(source_url="")


def test_ambiguous_ingredient_returns_candidates_and_is_not_matched(table):
    result = table.escondidinho(ingredients=[{"name": "leite condensado", "quantity": 395, "unit": "g"}])
    assert result["ingredientes_registrados"][0]["parecidos_na_despensa"][0] == "Leite integral"
    assert "leite condensado: sem preço" in {b["detalhe"] for b in result["pendencias"]}


def test_explicit_choice_is_reported_as_a_substitution(table):
    result = table.escondidinho(
        ingredients=[{"name": "carne seca", "quantity": 500, "unit": "g", "pantry_item": "Carne de panela (acém)"}]
    )
    assert result["ingredientes_registrados"][0]["usando_da_despensa"] == "Carne de panela (acém)"


def test_pantry_item_must_exist(table):
    with pytest.raises(SaborError, match="não é um item"):
        table.escondidinho(ingredients=[{"name": "x", "quantity": 1, "unit": "g", "pantry_item": "Picanha"}])


def test_only_seasoning_can_skip_the_quantity(table):
    with pytest.raises(SaborError, match="precisa de quantidade"):
        table.escondidinho(ingredients=[{"name": "peito de frango", "to_taste": True}])


def test_water_is_free(table):
    result = table.escondidinho(
        ingredients=[{"name": "água", "quantity": 1, "unit": "L"}, {"name": "ovo", "quantity": 2, "unit": ""}]
    )
    assert [i["item"] for i in result["ingredientes"]] == ["ovo"]


@pytest.mark.parametrize(
    "changes", [{"portions": 0}, {"portions": 2.5}, {"minutes": "muito"}, {"ingredients": []}, {"steps": " "}]
)
def test_invalid_recipes_are_refused(table, changes):
    with pytest.raises(SaborError):
        table.escondidinho(**changes)
