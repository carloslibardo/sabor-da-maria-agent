"""What the last review of the price by weight found. Each case was reproduced through ``purchase_quote`` before the fix."""

from decimal import Decimal

import pytest

from sabor import purchases, weighed
from sabor.ledger import Need, Offer

from .test_price_by_weight import DISH, KILO, _empty, carbonara, heard, quote, refused  # noqa: F401  (carbonara is a fixture)
from .test_weighed_proof import CHEESE, LESS, PRICE, told

D = Decimal
HUNDRED = (D(100), "g")
ITEM = {"ingredient": "queijo parmesão ralado", "pack_quantity": 1, "pack_unit": "kg", "source": "maria"}


# ---- the budget --------------------------------------------------------------------------------------------------


def test_a_dish_that_buys_nothing_does_not_break_an_empty_budget(carbonara):  # noqa: F811
    """The accepted dish passes the budget with the new price, and the other dish comes from the pantry alone."""
    quote(carbonara)
    carbonara.accepts(DISH)
    words = "receita minha de bacon frito: 100 g de bacon. rende 1 porção, 20 minutos, 1 boca"
    carbonara.says(words)
    carbonara.agent.recipe_register(
        "s1",
        name="Bacon frito",
        portions=1,
        minutes=20,
        burners=1,
        own_recipe_quote="receita minha de bacon frito",
        ingredients=[{"name": "bacon", "quantity": 100, "unit": "g"}],
        steps="Frite.",
    )
    result = quote(carbonara, "o pacote de 1 kg custa 100 reais", by_weight=None, pack_sizes=None)
    assert result["orcamento"]["livre"] == "-R$ 20,00"
    assert "passa_do_orcamento" not in result
    assert "passa_do_orcamento" not in [b["tipo"] for b in carbonara.agent.dish_check("s1", "bacon-frito")["pendencias"]]


def test_the_purchase_of_a_cooked_dish_is_not_shown_beside_the_new_price(carbonara):  # noqa: F811
    quote(carbonara)
    carbonara.accepts(DISH)
    carbonara.says("fiz ontem, rendeu 5 porções")
    carbonara.agent.dish_feedback("s1", DISH, "rendeu 5 porções", portions=5)
    result = quote(carbonara, "o quilo do parmesão subiu, 120 reais o quilo, vende por peso", price=120, pack_sizes=None)
    assert result["precos_guardados"][0]["preco"] == "R$ 120,00 o quilo"
    assert "compra" not in result["precos_guardados"][0]


# ---- the price of 100 g ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "more",
    [
        "vem a peça toda",
        "só a peça",
        "no pacote",
        "vem em bandeja",
        "o pacote é grande",
        "leva pelo menos meio quilo",
        "é aquele da embalagem azul",
        "só vende fechado",
    ],
)
def test_100_grams_with_a_catch_needs_the_question(more):
    assert refused(f"9,90 cada 100g, {more}", "9.90", size=HUNDRED, **CHEESE)
    assert refused("9,90 cada 100g", "9.90", later=[f"o parmesão {more}"], size=HUNDRED, **CHEESE)


@pytest.mark.parametrize(
    "words",
    ["9,90 cada 100g", "o parmesão tá 9,90 cada 100g", "9,90 cada 100 g, no balcão", "9,90 cada 100g. o bacon tem em casa"],
)
def test_100_grams_alone_still_needs_no_question(words):
    assert refused(words, "9.90", size=HUNDRED, **CHEESE) is None


# ---- what comes after the yes ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "answer",
    [
        "dá, mas leva pelo menos meio quilo",
        "sim, só que o preço muda",
        "sim, aí o preço sobe",
        "sim, a metade",
        "sim, no mínimo duas fatias",
        "sim, se comprar na promoção",
        "sim, mas aí é outra marca",
        "sim, mas não esse",
    ],
)
def test_a_clause_that_is_not_known_goes_back_to_the_question(answer):
    assert told((LESS, answer))
    assert told(first=f"{PRICE}, vende por peso, {answer.split(', ', 1)[1]}")


# ---- a yes that is not about the price ---------------------------------------------------------------------------


def agreed(asked, answer="dá sim", price=60, name="queijo parmesão ralado", others=("bacon",)):
    return weighed.agreed(heard(answer, asked), D(price), *KILO, name, others)


def test_a_yes_to_buying_less_does_not_prove_a_price_that_only_the_agent_said():
    assert not agreed("O parmesão custa R$ 60,00 o quilo. Dá para comprar menos de 1 kg?")
    assert not agreed("O bacon custa R$ 60,00 o quilo. Dá para comprar menos de 1 kg de parmesão?")
    assert not agreed("O bacon custa R$ 60,00 o quilo. É isso?", "isso")
    assert not agreed("R$ 60,00 o quilo? E você tem forno?", "sim")
    later = [("O parmesão custa R$ 60,00 o quilo. Dá para comprar menos de 1 kg?", "dá sim")]
    assert weighed.said_per(heard("60 reais"), D(60), *KILO, later)


def test_a_yes_to_the_price_still_proves_it():
    assert agreed("O parmesão custa R$ 60,00 o quilo. É isso?", "isso")
    assert agreed("R$ 60,00 o quilo?", "sim")
    assert agreed("Anotei o bacon. O parmesão tá R$ 60,00 o quilo, certo?", "certo, isso")


# ---- the sizes of another item -----------------------------------------------------------------------------------


def test_a_range_of_the_bacon_is_not_a_range_of_the_cheese(carbonara):  # noqa: F811
    words = "100 reais o kg do parmesão, tem pacote de 150 g e pacote de 300 g. o bacon tem de 150 a 300 g"
    assert quote(carbonara, words)["precos_guardados"][0]["tamanhos"] == "150 g ou 300 g"
    carbonara.new_session()
    carbonara.asks("E o bacon, de que tamanho é o pacote?")
    carbonara.says("de 150 a 300 g")
    words = "100 reais o kg, tem pacote de 150 g e pacote de 300 g"
    assert quote(carbonara, words)["precos_guardados"][0]["tamanhos"] == "150 g ou 300 g"


# ---- a way out ---------------------------------------------------------------------------------------------------


def test_the_same_yes_twice_is_enough():
    """A long yes has words that are not known. The question comes back once, and never a third time."""
    long = "Dá sim, moça, no açougue perto de casa eles vendem o tanto que eu quiser, pode anotar"
    assert told((LESS, long))
    assert told((LESS, long), (LESS, long)) is None
    assert told((LESS, "Sim, moça, no açougue do seu Zé"), (LESS, "já falei que sim, uai, no açougue do seu Zé")) is None
    assert told((LESS, long), (LESS, "não"))
    assert told((LESS, "sim, mas a peça toda"), (LESS, "sim, mas a peça toda"))  # known to be closed: never a yes


def test_a_new_price_by_weight_leaves_the_old_sizes_behind():
    talk = [("", "100 reais o kg do parmesão, pacotes de 150 a 300 g"), ("", "120 reais o kg do parmesão, vende por peso")]
    assert weighed.said_how_sold(talk, 1, *KILO, price=D(120), **CHEESE) is None


# ---- the sums ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("parts", [(100, 60), (60, 100), (160,), (50, 50, 60)])
def test_an_item_listed_twice_is_not_two_smallest_packages(parts):
    offer = Offer("queijo", D(1000), "g", D(300), "maria", by_weight=True, smallest=D(150), largest=D(300))
    ledger = _empty(offer)
    plan = ledger.plan([Need("queijo", "queijo", D(part), "g") for part in parts])
    assert (plan.purchase_total, plan.cost) == (D("48.00"), D(48))
    assert sum(line.packs for line in plan.lines) == 1
    assert sum(line.bought for line in plan.lines) == 160
    assert not [line for line in plan.lines if line.to_buy and not line.packs]  # it would be shown as an item without a price
    ledger.commit([Need("queijo", "queijo", D(part), "g") for part in parts])
    assert ledger.available("queijo") == 0


def test_what_a_repeated_item_leaves_serves_the_next_dish():
    offer = Offer("queijo", D(1000), "g", D(100), "maria", by_weight=True, smallest=D(340), largest=D(340))
    ledger = _empty(offer)
    ledger.commit([Need("queijo", "queijo", D(300), "g"), Need("queijo", "queijo", D(100), "g")])
    assert (ledger.spent, ledger.available("queijo")) == (D("68.00"), 280)


def test_the_total_by_weight_rounds_half_up():
    offer = Offer("queijo", D(1000), "g", D("33.30"), "maria", by_weight=True)
    assert _empty(offer).plan([Need("queijo", "queijo", D(150), "g")]).purchase_total == D("5.00")  # 4.995
    old = {"name": "queijo", "pack": "1000", "unit": "g", "price": "33.30", "source": "maria", "packs": "0.15"}
    state = {"dishes": {"x": {"status": "accepted", "bought": {"queijo": old}}}}
    purchases.adopt(state)
    assert [row["total"] for row in state[purchases.PAID]] == ["5.00"]
    ledger = _empty(offer)
    ledger.bought("queijo", D(150), D("5.00"), offer)
    assert (ledger.spent, ledger.available("queijo")) == (D("5.00"), 150)


def test_a_cooked_dish_keeps_what_was_paid_by_weight(carbonara):  # noqa: F811
    quote(carbonara)
    carbonara.accepts(DISH)
    carbonara.says("fiz ontem, rendeu 5 porções")
    carbonara.agent.dish_feedback("s1", DISH, "rendeu 5 porções", portions=5)
    result = quote(carbonara, "o quilo do parmesão subiu, 120 reais o quilo, vende por peso", price=120, pack_sizes=None)
    assert result["orcamento"]["comprometido"] == "R$ 15,00"


# ---- her numbers in words ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("words, grams", [("quatrocentos", 400), ("quinhentos", 500), ("setecentos e cinquenta", 750)])
def test_hundreds_in_words_are_read_everywhere(carbonara, words, grams):  # noqa: F811
    said = f"tenho {words} gramas de parmesão"
    carbonara.says(said)
    assert carbonara.agent.pantry_update("s1", "queijo parmesão ralado", "g", said, stock_quantity=grams)["ok"]
