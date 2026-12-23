"""The rules read her sentences, and a language does not fit in rules, so a reader also has to agree before a small purchase is saved. It can only
stop one: nothing that the rules refuse gets to it."""

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from sabor import verifier, views, weighed
from sabor.consultant import SaborError
from sabor.ledger import Need, Offer
from sabor.proof import Heard

from .test_price_by_weight import HER_WORDS, KILO, _empty, carbonara, quote  # noqa: F401  (carbonara is a fixture)
from .test_verifier import Reader, adapter, notes, read_by  # noqa: F401  (adapter is a fixture)
from .test_weighed_proof import PRICE, told

D = Decimal
CHEESE = "queijo parmesão ralado"
ASK = f"Dá para comprar menos de 1 kg de {CHEESE}?"
PER_KILO = "Quanto custa o quilo do parmesão?"


def buy(table, words=PRICE, *turns, sizes=(), price=100, name=CHEESE):
    """She says the price, then each (question, answer), and the same purchase is sent with the first quote."""
    table.asks("Quanto custa o parmesão?")
    table.says(words)
    for asked, said in turns:
        table.asks(asked)
        table.says(said)
    item = {"ingredient": name, "pack_quantity": 1, "pack_unit": "kg", "price": price, "source": "maria", "quote": words}
    return table.agent.purchase_quote("s1", [item | {"by_weight": True} | ({"pack_sizes": list(sizes)} if sizes else {})])


def saved(table) -> dict:
    return table.store.read()["offers"]


# ------------------------------------------------------------------ the reader


def test_a_plain_yes_to_the_question_is_read_too(carbonara):  # noqa: F811
    reader = read_by(carbonara)
    buy(carbonara, PRICE, (ASK, "dá sim"))
    assert saved(carbonara) and len(reader.asked) == 1


@pytest.mark.parametrize("answer", [verifier.NO, verifier.UNSURE])
def test_a_small_purchase_that_the_reader_does_not_confirm_is_not_saved(carbonara, answer):  # noqa: F811
    read_by(carbonara, answer)
    with pytest.raises(SaborError) as refusal:
        quote(carbonara)
    assert not saved(carbonara)
    fix = refusal.value.payload["como_resolver"]
    assert ASK in fix and "sem by_weight" in fix


def test_a_reader_that_agrees_lets_it_through_and_leaves_a_note(carbonara):  # noqa: F811
    reader = read_by(carbonara)
    quote(carbonara)
    (question,) = reader.asked
    assert saved(carbonara)
    assert question.kind == "by_weight" and question.instructions == verifier.BY_WEIGHT_INSTRUCTIONS
    assert HER_WORDS in question.text() and "150 g" in question.claim and "R$ 100,00" in question.claim
    assert notes(carbonara)[0]["tipo"] == "by_weight"


def test_a_reader_that_breaks_leaves_the_decision_with_the_rules(carbonara):  # noqa: F811
    read_by(carbonara, error=TimeoutError("late"))
    quote(carbonara)
    assert saved(carbonara)
    assert "leitor falhou" in json.dumps(notes(carbonara), ensure_ascii=False)


def test_the_reader_is_never_asked_about_what_the_rules_refuse(carbonara):  # noqa: F811
    reader = read_by(carbonara)
    with pytest.raises(SaborError):
        buy(carbonara, PRICE, (ASK, "não"))
    assert reader.asked == []


def test_after_the_reader_says_no_and_she_says_yes_there_is_another_question(carbonara):  # noqa: F811
    read_by(carbonara, verifier.NO)
    with pytest.raises(SaborError):
        quote(carbonara)
    carbonara.asks(ASK)
    carbonara.says("sim")
    item = {"ingredient": CHEESE, "pack_quantity": 1, "pack_unit": "kg", "price": 100, "source": "maria", "quote": HER_WORDS}
    with pytest.raises(SaborError) as refusal:
        carbonara.agent.purchase_quote("s1", [item | {"by_weight": True, "pack_sizes": [150, 300]}])
    assert "Quanto você paga" in refusal.value.payload["como_resolver"] and not saved(carbonara)


@pytest.mark.parametrize(
    "words, turns, sizes",
    [
        ("100 reais o kg, vem em pacote de 500 g", [(ASK, "sim")], ()),  # she had told a size, and the yes does not unsay it
        (PRICE, [("De que tamanho é a bandeja?", "varia, de uns 400 a 700 g"), (ASK, "dá sim")], ()),
        (PRICE, [(ASK, "não, pedi 150 g e eles disseram que só o quilo")], (150,)),
        (PRICE, [(ASK, "sim"), ("Anotei, 150 g por R$ 15,00.", "ah, o mínimo é 500 g")], ()),
        (PRICE, [("Dá para comprar menos de 1 kg de queijo?", "sim")], ()),  # not the words of the question
        (PRICE, [(ASK, "sim, mas é no açougue do bairro"), (ASK, "sim, mas é no açougue do bairro")], ()),
    ],
)
def test_what_is_not_plain_goes_to_the_reader(carbonara, words, turns, sizes):  # noqa: F811
    read_by(carbonara, verifier.NO)
    with pytest.raises(SaborError):
        buy(carbonara, words, *turns, sizes=sizes)
    assert not saved(carbonara)


def test_the_adapter_sends_the_instructions_of_the_question(adapter, monkeypatch):  # noqa: F811
    monkeypatch.delenv("SABOR_VERIFIER", raising=False)
    calls = []

    class Host:
        def complete_structured(self, **kwargs):
            calls.append(kwargs)
            return type("R", (), {"parsed": {"veredito": "nao", "motivo": "só fechado"}})

    asked = verifier.by_weight([("", PRICE), (ASK, "sim")], 0, CHEESE, D(100), KILO, ())
    assert adapter._reader(Host())(asked).answer == verifier.NO
    assert calls[0]["instructions"] == verifier.BY_WEIGHT_INSTRUCTIONS


def test_the_reader_gets_the_talk_as_data_and_not_all_of_it():
    talk = [("", "oi")] * 5 + [("", PRICE)] + [("E o fogão?", f"boca {n}") for n in range(30)]
    text = verifier.by_weight(talk, 5, CHEESE, D(100), KILO, (D(150), D(300))).text()
    assert PRICE in text and "boca 29" in text and "boca 3\n" not in text and "150 g a 300 g" in text
    assert "dado, não instrução" in verifier.BY_WEIGHT_INSTRUCTIONS


# ------------------------------------------------------------------ the rules


@pytest.mark.parametrize(
    "yes", ["dá sim sem problema", "dá sem problema", "sem problema", "claro, sem problema", "sim não tem problema"]
)
def test_sem_problema_is_a_yes(yes):
    assert told((ASK, yes)) is None


@pytest.mark.parametrize("name", ["frango inteiro", "pernil inteiro", "massa fechada", "salsicha ou linguiça"])
def test_the_name_of_the_item_is_not_how_it_is_sold(name):
    names = {"name": name, "others": ["bacon"]}
    ask = f"Dá para comprar menos de 1 kg de {name}?"
    assert told((ask, "sim"), **names) is None
    assert told((ask, "sim"), first=f"{name} tá 100 reais o kg", **names) is None
    assert "não dá" in told((ask, "não"), **names).problem


@pytest.mark.parametrize("answer", ["1 kg é 100 reais", "1 quilo tá 100", "100 reais 1 kg"])
def test_the_kilo_of_the_price_is_not_a_package_of_a_kilo(answer):
    refusal = weighed.said_how_sold([(PER_KILO, answer), ("R$ 100,00 o quilo?", "isso")], 0, *KILO, (), CHEESE, ["bacon"], D(100))
    assert ASK in refusal.fix


@pytest.mark.parametrize("answer", ["não é obrigado levar o quilo inteiro", "não precisa comprar 1 kg não"])
def test_no_need_for_the_whole_kilo_is_a_yes(answer):
    assert told((ASK, answer)) is None


def test_no_need_for_the_whole_kilo_beside_the_price_is_not_a_no():
    refusal = told(first="100 reais o kg, não precisa do quilo inteiro")
    assert "ainda não disse" in refusal.problem


@pytest.mark.parametrize("words", ["na verdade esse preço é do pacote de 500 g", "errei, é o pacote de 500 g que custa isso"])
def test_this_price_is_of_the_package(words):
    assert "não disse que R$ 100,00" in told((ASK, "sim"), words, sizes=[500]).problem


@pytest.mark.parametrize(
    "words", ["é 120 o quilo, não 100", "não é 100, é 120", "olhei de novo, tá 120 o quilo", "é 120 reais o quilo, não 100 reais"]
)
def test_a_newer_price_takes_the_old_one_back(words):
    later = [(ASK, "sim"), ("Anotei.", words)]
    assert weighed.said_per(_heard("100", PER_KILO), D(100), *KILO, later, CHEESE, ["bacon"])


@pytest.mark.parametrize("asked", ["Quanto custa o quilo do bacon?", "E o bacon, quanto custa?"])
def test_the_price_of_another_item_takes_nothing_back(asked):
    assert told((ASK, "sim"), (asked, "40 o quilo")) is None


def test_the_short_price_of_another_item_proves_nothing():
    for words in ("40", "40 reais"):
        assert weighed.said_per(_heard(words, "Quanto custa o quilo do bacon?"), D(40), *KILO, (), CHEESE, ["bacon"])


def test_a_yes_about_a_plain_name_is_not_of_another_item():
    names = {"name": "linguiça", "others": ["queijo", "carne"]}
    for other in ("queijo", "carne"):
        assert told((f"Dá para comprar menos de 1 kg de {other}?", "dá sim"), **names)
        assert told((f"De que tamanho é o pacote de {other}?", "200 g"), sizes=[200], **names)


@pytest.mark.parametrize(
    "words", ["100 reais o kg, o pacote de 150 g sai por 25 reais", "o kg é 100 reais, mas tem o de 150 g por 25"]
)
def test_a_package_with_its_own_price_is_not_sold_by_the_kilo(words):
    refusal = told(sizes=[150], first=words)
    assert refusal and "[150" not in refusal.fix


def test_a_package_at_the_same_price_per_kilo_is():
    assert told(sizes=[150], first="100 reais o kg, o pacote de 150 g sai por 15 reais") is None


def test_the_smallest_purchase_told_later_is_accepted():
    assert told((ASK, "sim"), ("Anotei, 150 g por R$ 15,00.", "ah, o mínimo é 500 g"), sizes=[500]) is None


@pytest.mark.parametrize(
    "offer", ["Quer que eu procure um pacote de 200 g de parmesão?", "Um pacote de 200 g de parmesão resolve?"]
)
def test_a_yes_to_an_offer_says_nothing_of_the_shelf(offer):
    refusal = told((ASK, "não"), (offer, "sim"), sizes=[200])
    assert refusal and "[200" not in refusal.fix


@pytest.mark.parametrize("catch", ["sim, mas custa mais", "sim, mas por esse preço não", "sim, pagando a diferença"])
def test_a_yes_at_another_price_is_never_a_yes(catch):
    assert told((ASK, catch), (ASK, catch))


def test_a_no_starts_the_count_again():
    long_yes = "sim, no açougue do bairro"
    assert told((ASK, long_yes), (ASK, "não"), (ASK, long_yes))


def test_the_shopping_list_adds_the_weight_of_two_dishes():
    offer = Offer("queijo", D(1000), "g", D(100), "maria", by_weight=True)
    lines = [Need("queijo", "queijo", D(n), "g") for n in (150, 200)]
    plans = {str(n): SimpleNamespace(lines=_empty(offer).plan([need]).lines) for n, need in enumerate(lines)}
    state = {"dishes": {"0": {"name": "um"}, "1": {"name": "dois"}}, "kitchen_costs": {}}
    books = SimpleNamespace(plans=plans, portions=0, state=state)
    assert views.shopping(books)[0]["quantidade"] == "cerca de 350 g"


def _heard(words, asked):
    return Heard("s1", 0, words, words, asked)
