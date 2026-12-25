"""She says how many burners she uses. Only she knows how many she can use, so the agent asks for the number once more."""

import pytest

from sabor import stove
from sabor.consultant import SaborError

ASKED = "Quantas bocas do fogão você pode usar ao mesmo tempo?"
DELAS = "Sim, o forno funciona direitinho. O fogão tem 4 bocas, e eu uso 2 delas ao mesmo tempo sem problema."  # from a battery


def burners(table, said, value, asked=ASKED, quote=None):
    if asked:
        table.asks(asked)
        table.says(said)
    fact = {"fact": "bocas do fogão", "status": "yes", "value": value, "quote": quote or said}
    return table.agent.kitchen_confirm("s1", [fact])["cozinha"]


def saved(count):
    return [f"bocas do fogão: sim ({count})"]


@pytest.mark.parametrize(
    ("said", "value"),
    [
        (DELAS, 2),
        (DELAS, 4),
        ("O fogão tem quatro bocas e eu uso duas.", 2),
        ("Meu fogão tem 4, uso 2 bocas.", 2),
        ("Tem 4 bocas. Uso umas 2 nesse prato.", 2),
        ("O fogão é de 4 bocas, costumo usar 2.", 2),
        ("Eu uso 2 bocas e todas funcionam bem, o fogão está ótimo.", 2),  # from another battery
    ],
)
def test_the_burners_she_uses_are_not_the_ones_she_can_use(table, said, value):
    with pytest.raises(SaborError, match="quantas bocas usa") as refused:
        burners(table, said, value)
    assert stove.QUESTION in refused.value.payload["como_resolver"]
    assert "bocas" not in table.agent.books().state["kitchen"]


@pytest.mark.parametrize(
    ("said", "value"),
    [
        ("As 4, moça.", 4), ("4", 4), ("Todas as 4.", 4), ("As quatro acendem ao mesmo tempo.", 4), ("São 4 e todas acendem.", 4),
        ("Tem 4 e todas acendem ao mesmo tempo.", 4), ("As 4 acendem juntas, sem problema.", 4), ("Dá para acender as 4.", 4), ("Só 2.", 2),
        ("Só 3, uma queimou.", 3), ("Tem 4, mas só 2 acendem.", 2), ("Não, só 2 de cada vez.", 2), ("Tem 4 bocas, uso 2.", 2),
    ],
)  # fmt: skip
def test_the_number_she_answers_is_saved_and_the_question_does_not_come_back(table, said, value):
    with pytest.raises(SaborError):
        burners(table, DELAS, 2)
    assert burners(table, said, value, asked=stove.QUESTION) == saved(value)


@pytest.mark.parametrize("said", ["Não.", "Não sei, nunca usei todas.", "Já falei, moça.", "Sim.", "Todas."])
def test_an_answer_without_a_number_never_brings_the_question_back(table, said):
    """What she said before stands: a smaller limit hides a dish, and never sells one that does not fit."""
    with pytest.raises(SaborError):
        burners(table, DELAS, 2)
    for asked in (stove.QUESTION, ASKED):
        with pytest.raises(SaborError) as refused:
            burners(table, said, 4, asked=asked)
        assert stove.QUESTION not in refused.value.payload["como_resolver"]
    assert burners(table, said, 2, asked=None, quote=DELAS) == saved(2)


@pytest.mark.parametrize(
    "said",
    [
        "Sim", "Dá sim, moça.", "Dá sim. Uma pifou semana passada.", "Dá sim. Tirando a de trás.", "Ok. Vou testar e te falo.", "Sim. Três.",
        "Tem 4 mas uma pifou.",
    ],
)  # fmt: skip
@pytest.mark.parametrize("asked", [stove.QUESTION, "Dá para usar as 4 bocas ao mesmo tempo?"])
def test_a_yes_never_proves_a_number(table, said, asked):
    with pytest.raises(SaborError):
        burners(table, said, 4, asked=asked)


@pytest.mark.parametrize(
    "said",
    [
        "Só uso 2 bocas, o fogão tem 4.",
        "O fogão tem 4 bocas, mas uso 2 porque as outras entupiram.",
        "O fogão tem 4 bocas, uso 2 porque duas pifaram.",
        "O fogão tem 4 bocas, uso 2, uma tá com defeito.",
        "Tem 4 bocas, uso 2 porque o gás é caro.",
        "O fogão tem 4 bocas, uso 2 e nem todas funcionam.",
        "Do meu fogão de 4 bocas só funcionam 2.",
        "Uso 2 bocas do fogão.",
        "Tenho 2 bocas e uso as 2.",
        "Minha irmã tem fogão de 6 bocas. Eu uso 2 bocas do meu.",
        "Essa receita pede 5 bocas, eu uso 2.",
        "O fogão tem 4 bocas, todas funcionam.",
        "O fogão tem 4 bocas, uso todas.",
        "Tem 4 bocas e uso 2 horas de gás.",
        "O fogão tem 4 bocas e uso 2 ovos na massa.",
        "São 4 bocas. Uso 3 panelas.",
    ],
)
def test_a_limit_a_reason_or_another_number_does_not_open_the_question(said):
    assert stove.only_uses(said) is None


@pytest.mark.parametrize(
    ("said", "quote"),
    [
        (
            "Leva 50 minutos e uso 2 bocas nessa receita. O fogão tem 4 bocas, todas funcionam.",
            "O fogão tem 4 bocas, todas funcionam.",
        ),
        ("Uso 2 bocas para esse prato. Consigo usar as 4 bocas ao mesmo tempo.", "Consigo usar as 4 bocas ao mesmo tempo."),
    ],
)
def test_the_whole_stove_told_beside_the_recipe_needs_no_question(table, said, quote):
    assert burners(table, said, 4, quote=quote) == saved(4)


def test_the_time_to_cook_is_still_another_matter(table):
    with pytest.raises(SaborError):
        burners(table, "Tenho tempo sim, 4 horas.", 4)
