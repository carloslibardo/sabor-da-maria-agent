"""She says how many burners she uses. Only she knows how many she can use, so the agent asks for the number once more."""

import contextlib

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
        ("As 4, moça.", 4), ("4", 4), ("Todas as 4.", 4), ("As quatro acendem, moça.", 4), ("São 4 e todas acendem.", 4),
        ("Tem 4 e todas acendem bem.", 4), ("As 4 acendem juntas, sem problema.", 4), ("Dá para acender as 4.", 4), ("Só 2.", 2),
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


@pytest.mark.parametrize(
    "said", ["Uso todas ao mesmo tempo.", "Consigo todas ao mesmo tempo.", "Não dá para usar todas ao mesmo tempo."]
)
@pytest.mark.parametrize("status", ["yes", "no"])
@pytest.mark.parametrize("fact", ["forno", "gás", "energia"])
def test_the_answer_about_the_burners_says_nothing_of_the_oven(table, said, status, fact):
    table.asks("Você tem forno que funcione bem? O gás e a energia aguentam? " + ASKED)
    table.says(said)
    with pytest.raises(SaborError):
        table.agent.kitchen_confirm("s1", [{"fact": fact, "status": status, "quote": said}])


@pytest.mark.parametrize(
    "asked",
    [
        ASKED,
        "Quantas bocas do fogão você pode usar ao mesmo tempo? E o forno funciona?",
        "Quantas porções você quer fazer? O forno funciona?",
        "Quantas bocas do seu fogão ficam acesas ao mesmo tempo?",
        stove.QUESTION,
    ],
)
def test_the_question_comes_once_whatever_the_agent_had_asked(table, asked):
    said = "O fogão tem 4 bocas, e eu uso 2 delas."
    with pytest.raises(SaborError, match="quantas bocas usa"):
        burners(table, said, 2, asked=asked)
    with pytest.raises(SaborError, match="quantas bocas usa"):  # sending the same message again is not a new answer
        burners(table, said, 2, asked=None)
    assert burners(table, said, 2, asked=asked) == saved(2)


def test_another_conversation_asks_again(table):
    said = "O fogão tem 4 bocas, e eu uso 2 delas."
    with pytest.raises(SaborError, match="quantas bocas usa"):
        burners(table, said, 2)
    state = table.agent.store.read()
    assert state["stove_asked"]["session"] == "s1"
    with table.agent.store.change("test", {}) as state:
        state["stove_asked"]["session"] = "s0"
    burners_said = "Tem 4 bocas, uso 2 delas."
    with pytest.raises(SaborError, match="quantas bocas usa"):
        burners(table, burners_said, 2)


@pytest.mark.parametrize(
    "reason",
    ["só", "somente", "apenas", "no máximo", "nem todas", "não mais", "mas", "por segurança", "porque prefiro", "pois prefiro", "já que prefiro",
     "senão acaba", "menos a grande", "tirando a grande", "exceto a grande", "para economizar", "quebrou", "entupiu", "enferrujou", "estragou",
     "queimou", "queimada", "queima", "parou", "pararam", "pifou", "com defeito", "falha", "vazando", "fraca", "fraco", "ruim", "ruins", "outra",
     "outras", "o resto", "pede", "precisa", "minha irmã", "a vizinha", "minha mãe", "minha filha", "minha sogra"],
)  # fmt: skip
def test_each_word_that_explains_the_smaller_number(reason):
    assert stove.only_uses("O fogão tem 4 bocas, uso 2 delas.") == 2
    assert stove.only_uses(f"O fogão tem 4 bocas, uso 2 delas, {reason}.") is None


@pytest.mark.parametrize(
    "ending", ["bocas", "delas", "nesse prato", "nesta receita", "ao mesmo tempo", "juntas", "sem problema", ""]
)
@pytest.mark.parametrize("uses", ["uso", "costumo usar", "vou usar", "uso sempre", "uso umas"])
def test_each_way_to_say_how_many_she_uses(uses, ending):
    assert stove.only_uses(f"O fogão tem 4 bocas, {uses} 2 {ending}".strip()) == 2


def test_only_what_is_about_the_stove_explains_it_and_the_smallest_counts():
    assert stove.only_uses("Não tenho batedeira. O fogão tem 4 bocas, uso 2 delas.") == 2
    assert stove.only_uses("O fogão tem 4 bocas. Uso 3 bocas no almoço. Uso 2 bocas na janta.") == 2


@pytest.mark.parametrize(
    "end",
    ["sem problemas", "sem problema", "sem dúvida", "nunca falhou", "não falham", "sem dificuldade", "não tem problema não"],
)
def test_a_reassurance_is_not_a_denial(table, end):
    assert burners(table, f"As 4 acendem juntas, {end}.", 4, asked=stove.QUESTION) == saved(4)


@pytest.mark.parametrize(
    "said",
    [
        "As 4 acendem juntas o fogão é quase novo.",
        "As 4 acendem juntas. Não tenho.",
        "Tem 4 bocas e todas acendem juntas. Batedeira não.",
    ],
)
def test_a_denial_of_another_matter_is_not_of_the_burners(table, said):
    assert burners(table, said, 4, asked="Você tem batedeira? " + stove.QUESTION) == saved(4)


@pytest.mark.parametrize(
    "said",
    ["Só 2, todas juntas não dá.", "Só 2 acendem, não acendem todas juntas.", "Só 2 funcionam. Todas juntas não.", "Só 2 bocas juntas, todas não.",
     "Me enganei: só 2 acendem, não acendem todas juntas."],
)  # fmt: skip
def test_the_smaller_number_replaces_an_older_four(table, said):
    assert burners(table, "As 4.", 4, asked=stove.QUESTION) == saved(4)
    assert burners(table, said, 2, asked=stove.QUESTION) == saved(2)


@pytest.mark.parametrize(
    "said", ["Não. Tem erro as 4 juntas.", "Não, dá erro as 4 ao mesmo tempo.", "Não! Dá erro usar as 4 juntas."]
)
def test_a_no_does_not_join_the_next_sentence(table, said):
    with pytest.raises(SaborError):
        burners(table, said, 4)


@pytest.mark.parametrize(
    "said",
    [
        "Uso as 4 bocas do fogão, todas funcionam. Consigo cozinhar por 2 horas de cada vez, ou seja, 120 minutos.",  # from two batteries
        "Uso as 4 bocas todas juntas.",
    ],
)
def test_using_all_of_them_needs_no_question(table, said):
    assert burners(table, said, 4) == saved(4)


@pytest.mark.parametrize(
    ("fact", "status", "quote"), [("forno", "yes", "Sim, o forno funciona direitinho."), ("bocas", "no", DELAS)]
)
def test_the_question_is_only_for_a_number_of_burners(table, fact, status, quote):
    table.asks("O forno funciona? " + ASKED)
    table.says(DELAS)
    with contextlib.suppress(SaborError):
        table.agent.kitchen_confirm("s1", [{"fact": fact, "status": status, "quote": quote}])
    assert "stove_asked" not in table.agent.store.read()


def test_a_stove_that_does_not_work_is_still_a_no(table):
    table.asks(ASKED)
    table.says("Nenhuma boca funciona, moça.")
    told = {"fact": "bocas", "status": "no", "quote": "Nenhuma boca funciona, moça."}
    assert table.agent.kitchen_confirm("s1", [told])["cozinha"] == ["bocas do fogão: não"]


@pytest.mark.parametrize(
    "said",
    ["Uso 4 bocas, todas funcionam.", "Uso 4 bocas ao mesmo tempo, todas acendem.", "O fogão tem 4 bocas e todas funcionam. Uso 4.",
     "Tem 2 bocas e todas funcionam. Uso 2.", "O fogão tem 4 bocas. Uso 2. As outras não acendem.", "Tem 4 bocas. Uso 2 delas. As de trás queimaram.",
     "Tem 4 bocas. Uso 2 delas. Duas pifaram.", "Tem 4 bocas. Uso 2 delas. Porque prefiro.", "O fogão tem 4 bocas. Uso 2, não gosto de encher.", "O fogão tem 4 bocas. Uso 2 delas, não gosto de encher."],
)  # fmt: skip
def test_nothing_to_find_out(said):
    assert stove.only_uses(said) is None


@pytest.mark.parametrize(
    ("said", "value"),
    [
        ("As 4 de uma vez.", 4), ("As 4 acendem de uma vez.", 4), ("As quatro acendem de uma vez, moça.", 4), ("Todas as 4 de uma vez.", 4),
        ("Só 2 de uma vez.", 2), ("Duas de uma vez.", 2),
    ],
)  # fmt: skip
def test_her_answer_may_repeat_the_words_of_the_question(table, said, value):
    assert "de uma vez" in stove.QUESTION
    with pytest.raises(SaborError):
        burners(table, DELAS, 2)
    assert burners(table, said, value, asked=stove.QUESTION) == saved(value)


@pytest.mark.parametrize("said", ["As 4 acendem, mas de uma vez só 2.", "As 4, mas não de uma vez."])
def test_four_that_do_not_light_at_once_are_not_four(table, said):
    with pytest.raises(SaborError):
        burners(table, said, 4, asked=stove.QUESTION)


def test_three_of_four_still_get_the_question():
    assert stove.only_uses("O fogão tem 4 bocas, uso 3.") == 3


@pytest.mark.parametrize("start", ["As outras", "Uma", "Duas", "Três", "Porque elas", "Pois elas"])
def test_a_next_sentence_that_goes_on_about_the_stove(start):
    assert stove.only_uses(f"Tem 4 bocas. Uso 1 delas. {start} não acendem.") is None


def test_another_subject_is_not_a_reason():
    assert stove.only_uses("Tem 4 bocas. Uso 2 delas. Já fiz as contas e não gostei.") == 2


@pytest.mark.parametrize("owns", ["Tem 2", "Tenho 2", "São 2", "O fogão de 2", "O fogão é de 2"])
def test_all_she_has_needs_no_question(owns):
    assert stove.only_uses(f"{owns} bocas e todas funcionam. Uso 2.") is None


def test_a_shortened_history_does_not_bring_the_question_back(table):
    with pytest.raises(SaborError, match="quantas bocas usa"):
        burners(table, "O fogão tem 4 bocas, e eu uso 2 delas.", 2)
    with table.agent.store.change("test", {}) as state:  # the next message lands on the index of the first one
        state["stove_asked"]["index"] = len([m for m in table.history if m["role"] == "user"])
    said = "Tem 4 bocas, uso 2 delas."
    assert burners(table, said, 2) == saved(2)
