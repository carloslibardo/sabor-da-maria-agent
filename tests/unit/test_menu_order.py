""" "Pode colocar o escondidinho de frango no cardápio por esse preço" is a yes, whatever the agent asked before it."""

from __future__ import annotations

from decimal import Decimal

import pytest

from sabor.proof import Heard, Refusal, accepts, chose_price

DISH = "Escondidinho de frango"
LOSS = (
    "R$ 3,50: recebe R$ 3,15, perde R$ 0,34 por porção.\nR$ 8,90: recebe R$ 8,01, lucra R$ 4,52\n\n"
    "Você prefere começar com R$ 8,90 ou quer mesmo cobrar R$ 3,50?"
)
OPEN_PRICE = (
    "R$ 8,90: recebe R$ 8,01, lucra R$ 4,52\n\nQuer colocar o escondidinho de frango no cardápio, e por qual desses preços?"
)
RECORDED = "Ah, então vou de R$ 8,90 mesmo, moça. Não quero ficar no prejuízo. Pode colocar o escondidinho de frango no cardápio por esse preço."


def answer(said: str, asked: str = LOSS, quote: str | None = None, others: list[str] | None = None) -> Refusal | None:
    return accepts(Heard("s1", 1, quote=quote or said, message=said, asked=asked), DISH, others)


def test_the_recorded_yes_and_its_price_are_taken():
    """What she said in the battery of 2026-12-25. The agent had to ask her again."""
    assert answer(RECORDED, quote="Pode colocar o escondidinho de frango no cardápio por esse preço.") is None
    price = Heard("s1", 1, quote="Ah, então vou de R$ 8,90 mesmo, moça.", message=RECORDED, asked=LOSS)
    assert chose_price(price, Decimal("8.90"), DISH) is None


@pytest.mark.parametrize("asked", [LOSS, OPEN_PRICE, "O que você acha?"])
@pytest.mark.parametrize(
    "said",
    [
        "Pode colocar o escondidinho de frango no cardápio por esse preço.",
        "Pode colocar o escondidinho no cardápio.",
        "Então pode colocar o meu escondidinho no cardápio, moça.",
        "Pode botar o escondidinho no cardápio com esse valor.",
        "Pode pôr o escondidinho no cardápio a R$ 8,90.",
        "Quero colocar o escondidinho de frango no cardápio por esse preço.",
        "Coloca o escondidinho no cardápio por R$ 8,90.",
    ],
)
def test_an_order_to_put_this_dish_on_the_menu_is_a_yes(said, asked):
    assert answer(said, asked) is None


@pytest.mark.parametrize(
    "said",
    [
        "Pode colocar o escondidinho de frango no cardápio por esse preço?",
        "Quero colocar o escondidinho no cardápio por esse preço?",
        "Não pode colocar o escondidinho no cardápio.",
        "Pode não colocar o escondidinho no cardápio.",
        "Pode colocar a lasanha no cardápio por esse preço.",
        "Pode colocar a lasanha e o escondidinho no cardápio.",
        "Pode colocar no cardápio.",
        "Pode colocar o preço do escondidinho na conta.",
        "Quando eu comprar o creme, pode colocar o escondidinho no cardápio.",
        "Pode colocar o escondidinho no cardápio se der lucro.",
        "Pode colocar o escondidinho no cardápio, mas deixa eu falar com meu marido.",
        "Acho que pode colocar o escondidinho no cardápio.",
        "Minha filha disse que pode colocar o escondidinho no cardápio.",
        "Quem pode colocar o escondidinho no cardápio é a minha filha.",
        "Pode colocar o escondidinho no cardápio da minha irmã.",
        "Pode colocar o escondidinho no cardápio só depois.",
        "Pode colocar o escondidinho no cardápio, não.",
    ],
)
def test_what_is_not_that_order_stays_refused(said):
    refusal = answer(said)
    assert isinstance(refusal, Refusal) and not refusal.soft


@pytest.mark.parametrize(
    "said",
    [
        "Depois, pode colocar o escondidinho no cardápio.",
        "Pode colocar o escondidinho no cardápio, brincadeira.",
    ],
)
def test_the_order_with_more_around_it_is_never_taken_by_the_rules_alone(said):
    assert isinstance(answer(said), Refusal)


def test_a_name_that_fits_two_dishes_is_not_an_order_for_one_of_them():
    said = "Pode colocar o escondidinho no cardápio por esse preço."
    assert isinstance(answer(said, others=["Escondidinho de carne"]), Refusal)
    assert answer("Pode colocar o escondidinho de frango no cardápio.", others=["Escondidinho de carne"]) is None


def test_the_name_may_have_short_words_in_the_middle():
    said = "Pode colocar o espaguete à carbonara no cardápio por esse preço."
    assert (
        accepts(
            Heard("s1", 1, quote=said, message=said, asked="Qual desses preços combina mais com você?"), "Espaguete à carbonara"
        )
        is None
    )


def test_the_fear_of_a_loss_beside_the_order_goes_to_the_second_reading():
    refusal = answer(RECORDED)
    assert isinstance(refusal, Refusal) and refusal.soft
    assert not answer("Não quero ficar no prejuízo com o escondidinho. Pode colocar o escondidinho no cardápio.").soft
