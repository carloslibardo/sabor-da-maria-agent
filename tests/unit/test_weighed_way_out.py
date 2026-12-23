"""Two rules that hold whatever she said before: a plain yes to the question always gets out, and a plain no never lets a purchase through.

The review of the first versions found new sentences every time, on both sides. A list of sentences does not close, and these rules do not
depend on one: every sentence that ever fooled the rule is put before the same question.
"""

from decimal import Decimal

import pytest

from sabor import weighed

from .test_price_by_weight import KILO, carbonara, heard, refused  # noqa: F401  (carbonara is a fixture)
from .test_weighed_proof import CHEESE, PRICE, told
from .test_weighed_traps import test_a_closed_package_is_never_a_loose_purchase

D = Decimal
ASK = "Dá para comprar menos de 1 kg de queijo parmesão ralado?"
HUNDRED = (D(100), "g")

DENIED_OR_WISHED = [
    "100 reais o kg, só vende o quilo, não vende 150 g",
    "100 reais o kg, mas eu só quero 150 g",
    "100 reais o kg, queria um pacote de 150 g",
    "100 reais o kg, não tem pacote de 150 g",
    "100 reais o kg, nem tem pacote de 150 g",
]
BIG_AND_LOOSE = [
    "100 reais o kg, tem pacote de 1 kg mas também vende por peso",
    "100 reais o kg, vende por peso ou o pacote de 1 kg",
    "100 reais o kg, a peça tem 5 kg mas eles cortam na hora",
    "100 reais o kg, pesa na hora, cada um pesa uns 800 g",
    "100 reais o kg, pesa na hora, dá uns 800 g",
    "100 reais o kg. pode ser o que você quiser",
    "100 reais o kg, já vem embalado na bandeja",
    "100 reais o kg, não precisa do quilo inteiro",
    "100 reais o kg, dá pra comprar menos de 1 kg, mas a peça toda",
]
TURNS = [
    (ASK, "não, 150 g eles não vendem"),
    (ASK, "não vende 150 g, só o quilo fechado"),
    (ASK, "não, só o quilo mesmo. 150 g não tem"),
    (ASK, "não, e eu só quero 150 g"),
    (ASK, "não"),
    (ASK, "sim, mas aí sai o dobro"),
    (ASK, "sim, mas cobram a mais"),
    (ASK, "sim, só metade"),
    (ASK, "tem pacote de 1 kg mas também cortam na hora"),
    ("Anotei. Quanto custa o bacon?", "não sei, mas eles pesam na hora"),
    ("Anotei. Quanto custa o bacon?", "vem no pacote de 250 g, não lembro o preço"),
    ("Quanto de macarrão você tem em casa?", "um pacote de 500 g"),
    ("Anotei. Quanto custa o espaguete?", "é um pacote de 500 g, não lembro o preço"),
    ("Anotei. E o bacon, onde você compra?", "no açougue, eles cortam na hora"),
    ("E o bacon?", "vende por peso"),
    ("Anotei. Você tem bacon em casa?", "sim, um pacote de 250 g"),
    ("E quanto custa a mussarela?", "não sei, lá é por peso"),
    ("Prefere fazer frango ou carne de sobra?", "pode fazer o que você quiser"),
    ("Quer que eu faça a conta agora?", "pode fazer o que você quiser"),
    "ah não, só vende o pacote fechado, e eu só tenho 80 reais",
    "na verdade só vende fechado, 1 pacote",
    "na verdade não",
]
CLOSED = [mark for mark in test_a_closed_package_is_never_a_loose_purchase.pytestmark if mark.name == "parametrize"][0].args[1]
FIRST = [PRICE, *CLOSED, *DENIED_OR_WISHED, *BIG_AND_LOOSE]


# ---- the two rules -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("first", FIRST)
@pytest.mark.parametrize("yes", ["sim", "dá sim", "dá sim, menos de 1 kg", "dá também"])
def test_a_plain_yes_always_gets_out(first, yes):
    assert told((ASK, yes), first=first) is None


@pytest.mark.parametrize("turn", TURNS)
def test_a_plain_yes_gets_out_after_any_message(turn):
    assert told(turn, (ASK, "sim")) is None
    assert told((ASK, "não"), turn, (ASK, "sim")) is None


@pytest.mark.parametrize("first", FIRST)
@pytest.mark.parametrize("size", [None, 150, 250, 500])
def test_a_plain_no_never_lets_a_small_purchase_through(first, size):
    assert told((ASK, "não"), first=first, sizes=[size] if size else ())


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("size", [None, 150, 250, 500])
def test_no_message_undoes_the_no_by_accident(turn, size):
    refusal = told((ASK, "não"), turn, sizes=[size] if size else ())
    assert refusal
    assert "pack_sizes [150" not in refusal.fix and "pack_sizes [250" not in refusal.fix and "pack_sizes [500" not in refusal.fix


@pytest.mark.parametrize("first", [*DENIED_OR_WISHED, *BIG_AND_LOOSE])
@pytest.mark.parametrize("size", [None, 150])
def test_an_unclear_price_goes_to_the_question_and_never_dictates_a_small_size(first, size):
    refusal = told(first=first, sizes=[size] if size else ())
    assert refusal
    assert "150" not in refusal.fix


@pytest.mark.parametrize("turn", TURNS)
def test_nothing_that_is_not_an_answer_to_it_proves_the_cheese(turn):
    assert told(turn)


# ---- saying it with the words of the question --------------------------------------------------------------------


@pytest.mark.parametrize(
    "words",
    [
        "dá pra comprar menos de 1 kg",
        "dá pra comprar menos de um quilo",
        "dá pra comprar menos do que 1 kg",
        "vende menos que 1 kg",
    ],
)
def test_less_than_a_kilo_is_not_a_package_of_a_kilo(words):
    assert told(first=f"{PRICE}, {words}") is None
    assert told((ASK, words)) is None
    assert told((ASK, f"sim, {words}")) is None


@pytest.mark.parametrize(
    "answer", ["sim, não precisa do quilo inteiro", "não precisa do quilo inteiro", "não precisa de 1 kg inteiro"]
)
def test_no_need_of_the_whole_kilo_is_a_yes_to_the_question(answer):
    assert told((ASK, answer)) is None


@pytest.mark.parametrize(
    "words, size", [("não vende menos de 500 g", 500), ("não tem pacote menor que 500 g", 500), ("vem num pacote de 200 g", 200)]
)
def test_the_smallest_package_may_be_told_with_a_no(words, size):
    assert told(first=f"{PRICE}, {words}", sizes=[size]) is None
    assert told((ASK, f"não, {words}" if size == 500 else words), sizes=[size]) is None


def test_the_newest_word_counts():
    assert told("na verdade vende por peso", first=f"{PRICE}, pacote de 1 kg") is None
    assert told((ASK, "sim"), "ah não, só vende o pacote fechado, e eu só tenho 80 reais")
    assert told((ASK, "sim"), "na verdade só vende fechado, 1 pacote")
    assert told((ASK, "não"), "já falei, tem pacote de 150 a 300 g", sizes=[150, 300]) is None
    ranged = f"{PRICE}, tem pacotes diversos de 150 a 300g"
    assert told((ASK, "sim"), first=ranged, sizes=[150, 300]) is None


# ---- the same price for another measure --------------------------------------------------------------------------


def test_a_price_that_becomes_the_price_of_a_package_is_not_per_kilo():
    now = "ah não, 100 reais é o pacote de 500 g"
    assert told(now, sizes=[500])
    assert told((ASK, "sim"), now, sizes=[500])
    assert told(now, "me enganei, é 100 reais o kg mesmo, vende por peso") is None
    assert told("o bacon é 100 reais o pacote de 500 g", (ASK, "sim")) is None


# ---- two items ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["queijo", "leite", "creme de leite", "carne", "peixe"])
def test_a_plain_name_after_the_confirmation_of_another_item(name):
    asked = f"Anotei, R$ 40,00 o quilo do bacon. Dá para comprar menos de 1 kg de {name}?"
    assert told((asked, "dá sim"), name=name, others=["bacon"]) is None
    assert told((asked.replace(f"{name}?", "bacon?"), "dá sim"), name=name, others=["bacon"])


def test_queijo_alone_is_not_the_answer_about_another_cheese():
    assert told(("Dá para comprar menos de 1 kg de queijo prato?", "dá sim"), name="queijo", others=["bacon"])


@pytest.mark.parametrize("answer", ["dá também", "também dá", "também", "dá tb"])
def test_the_second_item_is_answered_with_also(answer):
    assert told(("E de queijo parmesão ralado, dá para comprar menos de 1 kg?", answer)) is None


def test_every_refusal_names_the_item():
    for turns, sizes in [((), ()), (((ASK, "não"),), ()), (("tem pacote de 200 g",), ()), ((), (150,))]:
        refusal = told(*turns, sizes=sizes)
        assert "queijo parmesão ralado" in refusal.problem + refusal.fix
    said = weighed.said_per(heard("1 kg é 100 reais"), D(100), *KILO, (), **CHEESE)
    assert "queijo parmesão ralado" in said.problem + said.fix


# ---- short answers, through the tool -----------------------------------------------------------------------------


@pytest.mark.parametrize("first", ["1 kg é 100 reais", "100 reais", "100"])
@pytest.mark.parametrize("yes", ["isso", "sim", "é"])
@pytest.mark.parametrize("less", ["dá sim", "sim"])
def test_repeating_the_call_is_enough_after_both_answers(carbonara, first, yes, less):  # noqa: F811
    from sabor.consultant import SaborError

    def send(words):
        item = {"ingredient": "queijo parmesão ralado", "pack_quantity": 1, "pack_unit": "kg", "price": 100, "source": "maria"}
        return carbonara.agent.purchase_quote("s1", [item | {"quote": words, "by_weight": True}])

    carbonara.asks("Quanto custa o parmesão?")
    carbonara.says(first)
    with pytest.raises(SaborError):
        send(first)
    carbonara.asks("R$ 100,00 o quilo?")
    carbonara.says(yes)
    with pytest.raises(SaborError, match="menos de 1 kg"):
        send(yes)
    carbonara.asks(ASK)
    carbonara.says(less)
    assert send(yes)["precos_guardados"][0]["compra"] == {"Espaguete à carbonara": "cerca de 150 g: R$ 15,00"}


# ---- 100 g and pages ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("more", ["é o queijo todo", "leva a peça toda", "não vende em pedaço", "mas é o pacote"])
def test_a_counter_price_with_a_catch_needs_the_question(more):
    assert refused(f"10 reais cada 100g, {more}", 10, size=HUNDRED, **CHEESE)


@pytest.mark.parametrize(
    "page",
    [
        "Queijo Parmesão peça 5kg\nR$ 89,90/kg\nPresunto cozido 200 g\nR$ 9,90",
        "Queijo Parmesão peça 1kg R$ 89,90\nR$ 89,90/kg\nVeja também\nMussarela fatiada 150 g R$ 12,00",
        "Queijo Parmesão peça 1kg\nR$ 89,90/kg\nPorção de 30 g: 120 kcal",
    ],
)
def test_the_page_never_lends_the_size_of_a_neighbour(page):
    refusal = weighed.shown_by_weight(page, D("89.90"), *KILO, (), **CHEESE)
    assert refusal and "pack_sizes" not in refusal.fix
    for size in (30, 150, 200):
        assert weighed.shown_by_weight(page, D("89.90"), *KILO, [D(size)], **CHEESE)


def test_an_answer_about_the_kitchen_costs_one_more_question_and_no_more():
    aside = ("Você tem forno?", "tenho. e lá pesa na hora")
    assert told(aside)
    assert told(aside, (ASK, "sim")) is None
