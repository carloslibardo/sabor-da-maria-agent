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


@pytest.mark.parametrize("asked", [stove.QUESTION, ASKED, "Dá para usar as 4 bocas ao mesmo tempo?"])
@pytest.mark.parametrize("together", ["juntas", "ao mesmo tempo", "de uma vez", "de uma vez só"])
@pytest.mark.parametrize(
    "said",
    [
        "As 4, só não {}.", "As 4 acendem, só não {}.", "As 4 funcionam, {} não.", "As 4. {} não.", "As 4. Não {}.", "As 4, nunca {}.",
        "As 4 acendem. {} nunca usei.", "As 4, quase nunca {}.", "As 4, raramente {}.", "As 4, evito usar {}.", "As 4, sem ser {}.",
        "As 4, {} é difícil.", "As 4, mas não {}.", "As 4 {}? Nunca.", "As 4, nem sempre {}.", "As 4 {}, às vezes.",
        "Tem 4 bocas e todas funcionam, só não {}.",
    ],
)  # fmt: skip
def test_having_four_is_not_lighting_the_four_together(table, said, together, asked):
    said = said.format(together)
    with pytest.raises(SaborError):
        burners(table, said, 4, asked=asked)
    assert "bocas" not in table.agent.books().state["kitchen"]


@pytest.mark.parametrize(
    "word",
    ["não", "nunca", "nem", "jamais", "quase", "raro", "rara", "raramente", "evito", "sem ser", "dificilmente", "complicado", "pouco",
     "às vezes", "de vez em quando"],
)  # fmt: skip
def test_each_word_that_denies_it(word):
    assert stove.not_together(f"As 4 acendem, {word} juntas.", 4)


@pytest.mark.parametrize(
    ("said", "value"),
    [
        ("As 4 juntas, não dá problema.", 4), ("Não dá problema acender as 4 juntas.", 4), ("Não, as 4 acendem juntas.", 4),
        ("O forno não funciona, mas as 4 acendem juntas.", 4), ("O forno não funciona e as 4 acendem juntas.", 4),
        ("As 4 acendem juntas. Não tenho forno.", 4), ("Tem 4, não uso as 4 juntas, uso 3.", 3), ("Só 2, não dá para usar mais juntas.", 2),
        ("Duas. As outras não acendem juntas.", 2), ("As 4, sem problema nenhum, juntas.", 4), ("As 4 acendem.", 4),
    ],
)  # fmt: skip
def test_what_is_not_a_denial_of_her_number(said, value):
    assert not stove.not_together(said, value)


@pytest.mark.parametrize("asked", [stove.QUESTION, ASKED])
@pytest.mark.parametrize(
    "said",
    [
        "As quatro acendem ao mesmo tempo.", "As 4 ao mesmo tempo.", "As 4 juntas.", "Dá para acender as 4 juntas.", "As 4 de uma vez só.",
        "Consigo usar as 4 ao mesmo tempo, moça.", "Tenho 4 bocas e uso todas ao mesmo tempo.", "As 4 juntas, sem problema.",
    ],
)  # fmt: skip
def test_a_plain_answer_with_her_number_is_saved(table, said, asked):
    assert burners(table, said, 4, asked=asked) == saved(4)


@pytest.mark.parametrize(
    "said",
    [
        "Tenho 4 horas ao mesmo tempo.", "O arroz e as 4 panelas ao mesmo tempo.", "Tem 4 bocas, uso 2 ao mesmo tempo.", "Se der, as 4 juntas.",
        "As 4 ao mesmo tempo, menos a de trás.", "As 4 juntas é perigoso.", "As 4 juntas. Quem me dera.", "As 4 juntas?",
    ],
)  # fmt: skip
def test_other_words_beside_it_are_left_to_the_proof(said):
    assert stove.without_together(said) == said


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
@pytest.mark.parametrize("uses", ["uso", "costumo usar", "vou usar", "uso sempre", "uso umas", "uso as"])
def test_each_way_to_say_how_many_she_uses(uses, ending):
    assert stove.only_uses(f"O fogão tem 4 bocas, {uses} 2 {ending}".strip()) == 2


def test_only_what_is_about_the_stove_explains_it_and_the_smallest_counts():
    assert stove.only_uses("Não tenho batedeira. O fogão tem 4 bocas, uso 2 delas.") == 2
    assert stove.only_uses("O fogão tem 4 bocas. Uso 3 bocas no almoço. Uso 2 bocas na janta.") == 2


@pytest.mark.parametrize(
    "said", ["Tem 4 bocas, uso 2 juntas.", "Tenho 4 bocas mas acendo ao mesmo tempo 3.", "São 4 bocas. Só 2 de uma vez."]
)
def test_the_number_she_lights_at_once_is_the_one_that_counts(table, said):
    with pytest.raises(SaborError):
        burners(table, said, 4)


def test_four_at_once_told_after_two_in_this_dish():
    assert not stove.not_together("Uso 2 bocas ao mesmo tempo nesse prato. Consigo usar as 4 bocas ao mesmo tempo.", 4)
    assert not stove.not_together("O fogão tem 4 bocas, então umas duas ao mesmo tempo não é problema nenhum.", 2)


def test_a_second_reading_cannot_lift_a_denial(table):
    class Yes:
        asked = 0

        def __call__(self, *_, **__):
            self.asked += 1
            return "sim"

    table.agent.reader = reader = Yes()
    said = "Só acendo as da frente no café, no almoço uso tudo. Posso usar as 4 bocas ao mesmo tempo, nunca."
    with pytest.raises(SaborError, match="não disse que acende as 4"):
        burners(table, said, 4, quote="Posso usar as 4 bocas ao mesmo tempo")
    assert reader.asked == 0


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


@pytest.mark.parametrize("said", ["Sem problema.", "Não tem problema.", "...", "", "Juntas."])
def test_a_message_without_a_number_denies_nothing(said):
    assert not stove.not_together(said, 4)


@pytest.mark.parametrize("after", ["nunca", "nem sempre", "quase nunca", "às vezes", "nunca usei", "é difícil", "impossível"])
def test_a_short_denial_right_after_it(after):
    assert stove.not_together(f"As 4 juntas, {after}.", 4)


def test_a_stove_that_does_not_work_is_still_a_no(table):
    table.asks(ASKED)
    table.says("Nenhuma boca funciona, moça.")
    told = {"fact": "bocas", "status": "no", "quote": "Nenhuma boca funciona, moça."}
    assert table.agent.kitchen_confirm("s1", [told])["cozinha"] == ["bocas do fogão: não"]
