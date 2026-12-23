""" "Dá para comprar menos de 1 kg?" settles the quantity, and only that. A fee, another price or a package that she told is still there after
her yes, so the reader sees it, and when the reader stops the purchase the way out is what she pays for the amount that the dish uses."""

from decimal import Decimal

import pytest

from sabor import verifier, weighed
from sabor.consultant import SaborError

from .test_price_by_weight import KILO, carbonara  # noqa: F401  (carbonara is a fixture)
from .test_verifier import read_by
from .test_weighed_proof import PRICE, told
from .test_weighed_reading import ASK, CHEESE, buy, saved

D = Decimal
PROMISED = "Anotei, R$ 100,00 o quilo. Os 150 g saem por R$ 15,00."
YES = (ASK, "sim")
WHERE = "Onde você compra o parmesão?"


# ------------------------------------------------------------------ what a yes does not settle


@pytest.mark.parametrize(
    "words, turns, sizes",
    [
        ("100 reais o kg, pesam na hora", [("Os 150 g saem por R$ 15,00. Certo?", "tem a taxa de 5 reais pra ralar"), YES], ()),
        (PRICE, [(ASK, "dá"), ("Os 150 g saem por R$ 15,00.", "15? eu paguei 22 num pacotinho desse"), (ASK, "dá sim")], ()),
        (PRICE, [(ASK, "sim, mas sai mais caro"), YES], ()),
        (PRICE, [(ASK, "dá, mas ralado eles cobram a mais"), YES], ()),
        ("100 reais o kg na promoção de levar 3 kg", [YES], ()),
        ("100 reais o kg, já vem embalado na bandeja", [YES], ()),
        ("100 reais o kg, já vem embalado na bandeja", [("De que tamanho é a bandeja?", "ah, varia muito"), YES], ()),
        ("100 reais o kg, tem uns pacotes de vários tamanhos", [(ASK, "tem sim")], ()),
        (PRICE, [("De que tamanho é o pacote?", "500"), YES], ()),
        (PRICE, [("É pacote de 500 g?", "isso"), YES], ()),
        ("100 reais o kg, tem pacote de 200 g mas sai mais caro", [YES], (200,)),
        ("100 reais o kg, o pacote de 200 g é mais caro", [YES], (200,)),
        ("100 reais o kg, tem pacotinho de 200 g, só que é mais caro", [YES], (200,)),
    ],
)
def test_a_yes_does_not_settle_a_price_or_a_package(carbonara, words, turns, sizes):  # noqa: F811
    read_by(carbonara, verifier.NO)
    with pytest.raises(SaborError):
        buy(carbonara, words, *turns, sizes=sizes)
    assert not saved(carbonara)


@pytest.mark.parametrize(
    "question, answer",
    [
        ("Falta o queijo parmesão ralado. Onde você costuma comprar?", "no mercado, vem em pacote de 500 g"),
        ("Você já tem parmesão em casa?", "não, o parmesão vem em pacote de 500 g"),
        ("Onde você compra?", "no mercado, eles cobram 5 reais pra ralar"),
        ("Você tem fogão?", "tenho. ah, e pra ralar o queijo cobram 5 reais"),
    ],
)
def test_whatever_she_told_before_the_price_reaches_the_reader(carbonara, question, answer):  # noqa: F811
    carbonara.asks(question)
    carbonara.says(answer)
    for n in range(12):
        carbonara.asks("E o fogão?")
        carbonara.says(f"tem {n} bocas")
    reader = read_by(carbonara, verifier.NO)
    with pytest.raises(SaborError):
        buy(carbonara, PRICE, YES)
    assert answer in reader.asked[0].text() and not saved(carbonara)


@pytest.mark.parametrize("words", ["tenho que levar 500 g", "preciso levar meio quilo", "precisa levar meio quilo"])
def test_what_she_has_to_take_reaches_the_reader(carbonara, words):  # noqa: F811
    read_by(carbonara, verifier.NO)
    with pytest.raises(SaborError):
        buy(carbonara, f"{PRICE}, mas {words}", YES)
    assert not saved(carbonara)


@pytest.mark.parametrize(
    "question, answer",
    [
        ("Você já tem parmesão em casa?", "não, o parmesão vem em pacote de 500 g"),
        ("Tem parmesão na despensa?", "acabou, o parmesão só tem pacote de 500 g"),
        ("O que você precisa comprar?", "o parmesão, pacote de 500 g, e o bacon"),
    ],
)
def test_a_package_of_the_shop_told_in_the_pantry_talk_counts(question, answer):
    talk = [(question, answer), ("Quanto custa o parmesão?", PRICE)]
    assert weighed.said_how_sold(talk, 1, *KILO, [D(500)], CHEESE, ["bacon"], D(100)) is None


def test_a_package_told_before_the_price_is_still_there():
    before = (WHERE, "no mercado, vem em pacote de 500 g")
    talk = [before, ("E quanto custa?", PRICE)]
    refusal = weighed.said_how_sold(talk, 1, *KILO, (), CHEESE, ["bacon"], D(100))
    assert "[500]" in refusal.fix
    assert weighed.said_how_sold(talk, 1, *KILO, [D(500)], CHEESE, ["bacon"], D(100)) is None


@pytest.mark.parametrize("answer", ["eles vendem menos?", "dá?", "e pode?", "pode comprar menos?"])
def test_her_question_back_is_not_a_yes(answer):
    assert told((ASK, answer))


# ------------------------------------------------------------------ what she needs or has


@pytest.mark.parametrize(
    "words, turns, sizes",
    [
        ("100 reais o kg, mas eu só quero 150 g", [YES], ()),
        ("100 reais o kg, preciso só de 150 g né", [YES], ()),
        (PRICE, [("Quanto de parmesão você tem?", "200 g"), YES], ()),
        (PRICE, [("Quanto de macarrão você tem em casa?", "um pacote de 500 g"), YES], ()),
        ("100 reais o kg, tem pacotes diversos de 150 a 300g", [YES], (150, 300)),
        ("100 reais o kg, compro 2 pacotes de 200 g", [YES], (200,)),
        (PRICE, [(ASK, "dá sim, viu?")], ()),
    ],
)
def test_the_rules_accept_what_she_needs_or_has(carbonara, words, turns, sizes):  # noqa: F811
    reader = read_by(carbonara)
    buy(carbonara, words, *turns, sizes=sizes)
    assert saved(carbonara) and len(reader.asked) == 1


def test_a_package_at_home_is_not_on_the_shelf():
    pantry = ("O que você tem na despensa?", "1 pacote de parmesão de 200 g e macarrão")
    refusal = weighed.said_how_sold([pantry, ("Quanto custa o parmesão?", PRICE)], 1, *KILO, (), CHEESE, ["bacon"], D(100))
    assert "200" not in refusal.fix


# ------------------------------------------------------------------ the way out


def test_after_the_yes_the_way_out_is_what_she_pays_for_a_little(carbonara):  # noqa: F811
    read_by(carbonara, verifier.NO)
    with pytest.raises(SaborError) as refusal:
        buy(carbonara, "100 reais o kg, tem pacote de 200 g mas sai mais caro", YES, sizes=[200])
    fix = refusal.value.payload["como_resolver"]
    assert ASK not in fix and "Quanto você paga por" in fix and "sem by_weight" in fix
    carbonara.asks(f"Quanto você paga por 150 g de {CHEESE}?")
    carbonara.says("uns 22 reais")
    item = {"ingredient": CHEESE, "pack_quantity": 150, "pack_unit": "g", "price": 22, "source": "maria", "quote": "uns 22 reais"}
    carbonara.agent.purchase_quote("s1", [item])
    (offer,) = saved(carbonara).values()
    assert (offer["pack"], offer["price"]) == ("150", "22")


def test_who_does_not_know_has_a_way_out():
    assert "não sabe" in told((ASK, "não sei")).fix


# ------------------------------------------------------------------ sizes that the rules did not read


@pytest.mark.parametrize(
    "words",
    [
        "compro 1 pacote de 200 g",
        "levo 2 pacotes de 200 g",
        "tem dois pacotes de 200 g",
        "1 pacotinho tem 200 g",
        "tem pacote de 200 g com 10 fatias",
        "tem pacote de 200 g em promoção leve 3",
    ],
)
def test_a_count_is_not_a_price(words):
    assert told(first=f"{PRICE}, {words}", sizes=[200]) is None
    assert "[200]" in told(first=f"{PRICE}, {words}").fix


def test_a_count_in_the_answer_is_not_a_price():
    assert told(("De que tamanho é o pacote de parmesão?", "1 pacote de 200 g"), sizes=[200]) is None
    assert told((ASK, "dá, compro 1 pacote de 200 g"), sizes=[200]) is None


def test_the_price_of_a_range_is_between_its_ends():
    assert told(first="100 reais o kg, tem pacote de 150 a 300 g que sai uns 20 reais", sizes=[150, 300]) is None
    assert told(first="100 reais o kg, tem pacote de 150 a 300 g que sai uns 40 reais", sizes=[150, 300])


@pytest.mark.parametrize(
    "words",
    [
        "a partir de 500 g",
        "ah, é a partir de 500 g",
        "ah, eles vendem a partir de 500 g",
        "só vendem a partir de 500 g",
        "ah, o menor é 500 g",
    ],
)
def test_the_smallest_purchase_has_more_than_one_name(words):
    assert told(YES, (PROMISED, words), sizes=[500]) is None
    assert told(YES, (PROMISED, words), YES, sizes=[500]) is None


def test_the_smallest_purchase_beside_the_price_of_another_item():
    asked = f"{PROMISED} E o bacon, quanto custa?"
    assert told(YES, (asked, "ah, o mínimo é 500 g"), sizes=[500]) is None
    assert told(YES, (asked, "40 reais o quilo, o mínimo é 500 g")) is None  # that one is of the bacon
    assert told(YES, (f"{PROMISED} E o bacon, de que tamanho é o pacote?", "o mínimo é 500 g")) is None


# ------------------------------------------------------------------ sentences that change no price


@pytest.mark.parametrize("words", ["não vou gastar 100 reais em queijo", "não tenho 100 reais", "não acho caro 100 reais"])
def test_a_no_far_from_the_price_does_not_deny_it(words):
    assert told(("O pacote de 1 kg sai por R$ 100,00 e passa dos R$ 80,00.", words), YES) is None


def test_the_same_price_is_not_another_price():
    assert told(("Esse preço é do quilo ou do pacote?", "esse preço é o quilo"), YES) is None
    assert told(("Esse preço é do quilo ou do pacote?", "esse preço é por quilo"), YES) is None
    assert told(YES, ("Anotei. Agora me diz o preço do bacon.", "40 reais o quilo")) is None


@pytest.mark.parametrize(
    "yes",
    ["dá, por esse preço mesmo", "sim, por esse preço", "sim, nesse preço", "dá, não custa mais", "sim, sem diferença de preço"],
)
def test_a_yes_at_the_same_price_is_a_yes(yes):
    assert told((ASK, yes), (ASK, yes)) is None


@pytest.mark.parametrize("yes", ["claro que sim por que não", "sim nem precisa levar tudo"])
def test_a_yes_with_a_no_after_it_is_not_a_no(yes):
    assert "ainda não disse" in told((ASK, yes)).problem


@pytest.mark.parametrize("no", ["dá não", "claro que não", "pode não, só o quilo"])
def test_a_no_after_the_verb_is_a_no(no):
    assert "não dá" in told((ASK, no)).problem


# ------------------------------------------------------------------ what the reader sees


def test_the_reader_sees_the_yes_of_a_long_talk(carbonara):  # noqa: F811
    reader = read_by(carbonara)
    stove = [("E o fogão?", f"tem {n} bocas") for n in range(14)]
    buy(carbonara, PRICE, YES, *stove)
    (question,) = reader.asked
    assert ASK in question.text() and PRICE in question.text() and "tem 0 bocas" not in question.text()
