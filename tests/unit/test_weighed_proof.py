"""What does not prove that she can buy less than a kilo: a number, a yes or a loose word that was about something else."""

from decimal import Decimal

import pytest

from sabor import weighed
from sabor.consultant import SaborError

from .test_price_by_weight import KILO, carbonara, refused  # noqa: F401  (carbonara is a fixture)
from .test_weighed_traps import _from_page

D = Decimal
CHEESE = {"name": "queijo parmesão ralado", "others": ["bacon", "ovos", "espaguete"]}
LESS = "Dá para comprar menos de 1 kg?"
PRICE = "100 reais o kg"


def told(*turns, sizes=(), first=PRICE, **names):
    """The refusal, or None, after the price and the next messages: her words, or (question, answer)."""
    return refused(first, 100, later=turns, sizes=sizes, **(CHEESE | names))


# ---- numbers that are not the size of a package ------------------------------------------------------------------


@pytest.mark.parametrize(
    "first, turns, size",
    [
        ("100 reais o kg, só vende o pacote fechado", ["preciso de 150 g"], 150),
        (PRICE, [(LESS, "não"), "preciso de 150 g"], 150),
        ("100 reais o kg, preciso de 150 g, só vende fechado", [], 150),
        (PRICE, [(LESS, "não"), "o bacon é 20 reais o pacote de 250 g"], 250),
        ("o quilo tá 100", [], 100),
        (PRICE, ["demora 40 minutos"], 40),
        (PRICE, ["tenho 80 pra gastar"], 80),
        (PRICE, ["o mercado abre 11 horas"], 11),
        (PRICE, ["faltam 150 g de parmesão"], 150),
        (PRICE, ["comprei um pacote de 200 g mês passado"], 200),
        (PRICE, [("De que tamanho é o pacote do bacon?", "250 g")], 250),
    ],
)
def test_a_number_about_something_else_is_not_a_size(first, turns, size):
    assert told(*turns, sizes=[size], first=first)


def test_what_she_has_at_home_or_in_the_recipe_is_not_a_size():
    for before in ("tenho 200 g de parmesão em casa", "receita minha: 200 g de queijo parmesão ralado e 4 ovos"):
        talk = [("", before), ("Quanto custa o quilo do parmesão?", PRICE)]
        assert weighed.said_how_sold(talk, 1, *KILO, [D(200)], **CHEESE), before


def test_a_size_told_before_the_price_or_without_the_unit():
    sizes = ("De que tamanho são os pacotes de parmesão no mercado?", "de 150 a 300")
    talk = [sizes, ("Quanto custa o quilo do parmesão?", PRICE)]
    assert weighed.said_how_sold(talk, 1, *KILO, [D(150), D(300)], **CHEESE) is None
    assert told(sizes, sizes=[150, 300]) is None
    assert told(("São pacotes de 150 g a 300 g?", "isso"), sizes=[150, 300]) is None


# ---- a yes or a no to another question ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "asked, answer",
    [
        ("Não dá para comprar menos de 1 kg?", "sim"),
        ("Não vende menos de 1 kg, né?", "isso"),
        ("Você precisa de menos de 1 kg?", "sim"),
        ("Faltam 150 g de parmesão, menos de 1 kg, certo?", "sim"),
        ("Pode usar menos parmesão para sair mais barato?", "pode"),
        ("Você consegue gastar menos de R$ 80,00?", "sim"),
        ("Vai fazer a receita inteira?", "não"),
        ("O mercado tá fechado hoje?", "não"),
        ("E a mussarela, vende por peso?", "sim"),
        ("E mussarela, vende por peso?", "sim"),
        ("E a mussarela? Dá para comprar menos de 1 kg?", "sim"),
        ("E a pimenta, de que tamanho é o pacote?", "vende por peso, a granel"),
        ("E o presunto, dá para comprar menos de 1 kg?", "sim"),
        ("E o queijo mussarela, dá para comprar menos de 1 kg?", "sim"),
        ("Dá para comprar menos de 5 kg?", "sim"),
        ("Dá para comprar menos de 1 kg? E você tem forno?", "sim"),
    ],
)
def test_a_yes_to_another_question_proves_nothing(asked, answer):
    assert told((asked, answer))
    assert told((asked, answer), others=[*CHEESE["others"], "queijo mussarela"])


@pytest.mark.parametrize(
    "asked",
    [
        LESS,
        "Anotei o parmesão. Dá pra comprar menos de 1 kg?",
        "O bacon você já tem. Dá para comprar menos de 1 kg de queijo parmesão ralado?",
        "O parmesão, você consegue levar menos de 1 kg lá no mercado?",
        "Eles vendem o parmesão por peso?",
        "Eles pesam na hora?",
    ],
)
def test_the_question_may_be_asked_in_other_words(asked):
    assert told((asked, "sim")) is None


def test_the_refusal_suggests_a_question_that_names_the_item():
    asked = told().fix.split("“")[1].split("”")[0]
    assert asked == "Dá para comprar menos de 1 kg de queijo parmesão ralado?"
    assert told(("E o bacon, tem? " + asked, "sim")) is None


# ---- words that do not say it ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "words",
    [
        "vende por peso, mas só o quilo",
        "por peso, a peça toda",
        "pesa na hora mas leva a peça toda",
        "por peso já embalado",
        "no balcão só peça grande",
        "vende pedaço grande",
        "dá pra levar um pedaço de 1 kg",
        "vende qualquer tamanho de pacote",
        "no outro mercado dá pra comprar menos",
        "dá pra comprar menos só na feira",
        "fracionado só no outro mercado",
        "fracionado é mais caro",
        "o fracionado custa 130",
        "dá pra usar menos queijo",
        "dá pra fazer com menos",
        "vendem pouco",
        "se fosse por peso era bom",
        "não tá fechado o preço ainda",
        "e a mussarela vende por peso",
    ],
)
def test_loose_words_with_a_catch(words):
    assert told(first=f"{PRICE}, {words}")


@pytest.mark.parametrize(
    "answer",
    ["sim, o pacote", "sim, na feira", "sim, no atacadão", "sim, em outro mercado", "sim, mas sai 130", "sim, mas é mais caro"],
)
def test_a_yes_with_a_catch(answer):
    assert told((LESS, answer))


# ---- she corrects herself ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "correction",
    [
        "ah não, só vende o pacote fechado",
        "é fechado viu",
        "me enganei, é pacote de 1 kg",
        "ah não, a moça disse que não dá pra comprar menos",
        "o rapaz disse que só vende fechado",
        "fui lá e só tinha peça de 1 kg",
        "mudou, agora só vem embalado",
        "só vende o pacote fechado, 100 reais",
        "na verdade não, só de quilo",
        "opa, errei, não dá não",
    ],
)
def test_a_correction_counts_without_the_name_of_the_item(correction):
    assert told((LESS, "sim"), correction)
    assert told(correction, first=f"{PRICE}, vende por peso")


@pytest.mark.parametrize(
    "turn",
    [
        "o bacon é fechado",
        "vou fazer a receita inteira",
        "tem que ser rápido",
        "errei, o bacon é 30 reais",
        ("E o bacon, como vende?", "só fechado"),
        ("E a mussarela, vem em pacote?", "é fechado"),
        "estragou, agora tenho só 200 g",
        "o pacote de 500 g custa 20 reais",
    ],
)
def test_other_matters_do_not_undo_her_yes(turn):
    assert told((LESS, "sim"), turn) is None


def test_a_corrected_size_replaces_the_first_one():
    first = "100 reais o kg, pacotes de 150 a 300 g"
    assert told(first=first, sizes=[150, 300]) is None
    assert told("me enganei, é pacote de 1 kg", first=first, sizes=[150, 300])
    assert told("me enganei, é pacote de 1 kg", first=first, sizes=[1000]) is None


# ---- what she did say is heard -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "answer",
    [
        "eles cortam",
        "cortam sim",
        "eles pesam",
        "fatiam na hora",
        "é no peso",
        "vende no peso",
        "quanto eu quiser",
        "o tanto que eu quiser",
        "lógico",
        "óbvio",
        "s",
        "sim, e o bacon também",
        "dá sim. o bacon é 40 o quilo",
        "sim, mas tem que pedir",
        "sim, é só pedir",
        "sim, mas demora",
        "sim, compro só o que preciso",
        "não precisa ser 1 kg",
        "não, não precisa ser 1 kg",
    ],
)
def test_natural_answers_to_the_question(answer):
    assert told((LESS, answer)) is None


@pytest.mark.parametrize("words", ["dá pra comprar menos", "vende por peso", ("Você tem forno?", "tenho. e lá pesa na hora")])
def test_what_she_adds_right_after_the_price_is_heard(words):
    assert told(words) is None


@pytest.mark.parametrize("answer", ["não", "n", "dá não", "não dá", "claro que não", "que nada"])
def test_a_no_never_counts_as_a_yes(answer):
    assert told((LESS, answer))


def test_both_things_in_one_message_end_in_the_question():
    assert "Dá para comprar menos de 1 kg" in told(first="100 o quilo inteiro, mas vende menos").fix
    assert told((LESS, "sim"), first="100 o quilo inteiro, mas vende menos") is None


# ---- pages -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "more, sizes",
    [
        ("Não vendemos por peso", None),
        ("Não vendemos fracionado", None),
        ("Mussarela fracionada", None),
        ("Produto por peso, sujeito a variação", None),
        ("Veja 150 avaliações", [150]),
        ("1\n2\n3\n4\n5\n6\n7\n8\nMussarela 200 g", [200]),
    ],
)
def test_a_neighbour_or_a_denial_on_the_page(carbonara, more, sizes):  # noqa: F811
    with pytest.raises(SaborError, match="página"):
        _from_page(carbonara, f"Parmesão peça\nR$ 89,90/kg\n{more}", **({"pack_sizes": sizes} if sizes else {}))


def test_a_page_that_sells_it_loose(carbonara):  # noqa: F811
    result = _from_page(carbonara, "Queijo parmesão fracionado\nR$ 89,90/kg")
    assert list(result["precos_guardados"][0]["compra"].values()) == ["cerca de 150 g: R$ 13,49"]


def test_a_huge_number_is_read_quickly():
    import time

    start = time.perf_counter()
    told("1" * 60_000)
    told((LESS, "1" * 5_000))
    assert time.perf_counter() - start < 5
