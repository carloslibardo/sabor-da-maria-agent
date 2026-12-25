"""She says how many burners she uses. Only she knows how many she can use, so the agent asks once."""

import pytest

from sabor import stove
from sabor.consultant import SaborError

ASKED = "Quantas bocas do fogão você pode usar ao mesmo tempo?"
ALL_FOUR = "Dá para usar as 4 bocas ao mesmo tempo?"
HOW_MANY = "Quantas bocas o seu fogão tem, e todas acendem ao mesmo tempo?"


def burners(table, said, value, asked=ASKED):
    table.asks(asked)
    table.says(said)
    return table.agent.kitchen_confirm("s1", [{"fact": "bocas do fogão", "status": "yes", "value": value, "quote": said}])[
        "cozinha"
    ]


DELAS = "Sim, o forno funciona direitinho. O fogão tem 4 bocas, e eu uso 2 delas ao mesmo tempo sem problema."  # from a battery


@pytest.mark.parametrize(
    ("said", "value"),
    [
        (DELAS, 2),
        (DELAS, 4),
        ("O fogão tem quatro bocas e eu uso duas.", 2),
        ("O fogão tem quatro bocas e eu uso duas.", 4),
        ("Meu fogão tem 4, uso 2 bocas.", 2),
        ("Tem 4 bocas. Uso umas 2 nesse prato.", 2),
        ("O fogão é de 4 bocas, costumo usar 2.", 2),
    ],
)
def test_the_burners_she_uses_are_not_the_ones_she_can_use(table, said, value):
    with pytest.raises(SaborError, match="quantas bocas usa") as refused:
        burners(table, said, value)
    assert ALL_FOUR in refused.value.payload["como_resolver"]
    assert "bocas" not in table.agent.books().state["kitchen"]


def test_without_the_total_the_agent_asks_for_it(table):
    with pytest.raises(SaborError) as refused:
        burners(table, "Eu uso 2 bocas e todas funcionam bem, o fogão está ótimo.", 2)
    assert HOW_MANY in refused.value.payload["como_resolver"]


@pytest.mark.parametrize(
    ("said", "value"),
    [
        ("Dá sim, moça.", 4), ("Sim", 4), ("Dá para usar as 4 sim.", 4), ("Dá, todas funcionam.", 4), ("Consigo sim, sem problema!", 4),
        ("Dá sim. Eu cozinho 2 horas de cada vez.", 4), ("As 4, moça.", 4), ("Não, só 2 de cada vez.", 2), ("Só 2.", 2),
        ("Tem 4 bocas, mas eu uso 2.", 2),
    ],
)  # fmt: skip
def test_what_she_answers_is_saved_and_the_question_never_comes_twice(table, said, value):
    with pytest.raises(SaborError):
        burners(table, "O fogão tem 4 bocas, e eu uso 2 delas.", 2)
    assert burners(table, said, value, asked=ALL_FOUR) == [f"bocas do fogão: sim ({value})"]


@pytest.mark.parametrize(
    "said",
    [
        "Só uso 2 bocas, o fogão tem 4.",
        "O fogão tem 4 bocas, mas uso 2 porque as outras entupiram.",
        "Do meu fogão de 4 bocas só funcionam 2.",
        "Uso 2 bocas do fogão.",
        "Tenho 2 bocas e uso as 2.",
        "O fogão tem 4 bocas, mas uso no máximo 2 por causa do gás.",
        "O fogão tem 4 bocas, uso 2 e nem todas funcionam.",
    ],
)
def test_a_limit_or_a_defect_is_already_the_answer(said):
    assert not stove.ask_about_all(said, ASKED, 2, True)


@pytest.mark.parametrize(
    "said",
    [
        "O fogão tem 4 bocas, todas funcionam.",
        "Tem 4 bocas e uso 2 horas de gás.",
        "São 4 bocas. Uso 3 panelas.",
        "O fogão tem 4 bocas, uso todas.",
    ],
)
def test_other_numbers_do_not_open_the_question(said):
    assert not stove.ask_about_all(said, ASKED, 2, True)


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, mas uma é fraca.", "Dá sim. Só que uma falha.", "Sim, tenho geladeira.", "Acho que dá.", "Dá para usar 3.", "Dá sim, as 3.",
        "Não dá.", "Dá sim? Não sei.", "Dá sim. As outras entupiram.", "Sim. Depende do dia.", "Obrigada, moça!",
    ],
)  # fmt: skip
def test_a_yes_with_anything_against_it_never_saves_the_whole_stove(table, said):
    with pytest.raises(SaborError):
        burners(table, said, 4, asked=ALL_FOUR)


@pytest.mark.parametrize("value", [2, 3, 5])
def test_a_yes_to_four_is_not_a_yes_to_another_number(table, value):
    with pytest.raises(SaborError):
        burners(table, "Sim", value, asked=ALL_FOUR)


@pytest.mark.parametrize("asked", [ASKED, "Dá para usar o forno?", "Seu fogão tem 4 bocas?"])
def test_a_yes_to_another_question_proves_no_number(table, asked):
    with pytest.raises(SaborError):
        burners(table, "Sim", 4, asked=asked)


@pytest.mark.parametrize(
    "said",
    ["São 4 e dá para usar todas.", "Tem 4 bocas, todas acendem.", "4, e todas acendem sim.", "São 4, moça. Acendem todas."],
)
def test_the_total_and_the_whole_stove_in_one_answer(table, said):
    assert burners(table, said, 4, asked=HOW_MANY) == ["bocas do fogão: sim (4)"]


@pytest.mark.parametrize(
    "said",
    [
        "Leva 50 minutos e uso 2 bocas nessa receita. O fogão tem 4 bocas, todas funcionam.",
        "Uso 2 bocas para esse prato. Consigo usar as 4 bocas ao mesmo tempo.",
    ],
)
def test_the_whole_stove_told_beside_the_recipe_needs_no_question(table, said):
    table.asks(ASKED)
    table.says(said)
    quote = said.split(". ")[1]
    done = table.agent.kitchen_confirm("s1", [{"fact": "bocas do fogão", "status": "yes", "value": 4, "quote": quote}])
    assert done["cozinha"] == ["bocas do fogão: sim (4)"]
