"""The clear answers that the battery of 2026-12-24 saw refused, and the unclear ones beside them that must stay refused."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from sabor import catalog
from sabor.proof import Heard, Refusal, accepts, chose_price, confirms

ROOT = Path(__file__).parents[2]
DISH = "Bife acebolado"
SCENARIOS = "Com R$ 14,90 você lucra R$ 4,11. Com R$ 17,90, R$ 6,81. Com R$ 20,90, R$ 9,51.\n\n"
OPEN = SCENARIOS + "Por qual desses preços você quer colocar o bife acebolado no cardápio?"
OPEN_YES = SCENARIOS + "Quer colocar o bife acebolado no cardápio, e por qual desses preços?"
ONE_PRICE = "Quer colocar o bife acebolado no cardápio a R$ 14,90?"


def heard(said: str, asked: str, quote: str = "") -> Heard:
    return Heard("s1", 1, quote or said, said, asked=asked)


# ------------------------------------------------------------ a price that answers "por qual desses preços"


@pytest.mark.parametrize("asked", [OPEN, OPEN_YES])
@pytest.mark.parametrize(
    "said",
    [
        "A R$ 14,90",
        "14,90",
        "R$ 14,90, moça.",
        "O de 14,90",
        "Pode ser R$ 14,90",
        "Sim, a 14,90",
        "Coloca a 14,90",
        "Quero a 14,90",
        "Por 14,90 então",
    ],
)
def test_the_price_she_names_takes_the_dish_and_the_price(asked, said):
    assert accepts(heard(said, asked), DISH) is None
    assert chose_price(heard(said, asked), Decimal("14.90"), DISH) is None


@pytest.mark.parametrize("asked", [OPEN, OPEN_YES])
@pytest.mark.parametrize(
    "said",
    [
        "Nenhum deles", "Não", "Deixa eu pensar", "Está caro", "Quais eram mesmo?", "14,90 é barato demais", "14,90 é barato", "14,90 é o valor?", "14,90 ou 17,90", "14,90?",
        "Acho 14,90 pouco", "Talvez 14,90", "12,50", "14,90 ninguém paga", "O lucro de 14,90 é baixo", "Depende", "Se for 14,90 eu penso",
    ],
)  # fmt: skip
def test_what_is_not_a_choice_among_the_prices_takes_nothing(asked, said):
    refusal = accepts(heard(said, asked), DISH)
    assert refusal and not refusal.soft


@pytest.mark.parametrize("said", ["Sim", "Quero sim", "Pode colocar"])
def test_a_yes_without_a_price_takes_the_dish_and_leaves_the_price_to_her(said):
    assert accepts(heard(said, OPEN_YES), DISH) is None
    for price in ("14.90", "17.90", "20.90"):
        assert chose_price(heard(said, OPEN_YES), Decimal(price), DISH) is not None


def test_the_skill_asks_for_the_dish_without_pushing_one_price():
    skill = " ".join((ROOT / "skills/precificacao-delivery/SKILL.md").read_text(encoding="utf-8").split())
    assert '"Quer colocar o <prato> no cardápio, e por qual desses preços?"' in skill
    assert '"Quer colocar o <prato> no cardápio a R$ X?" apenas quando foi ela quem disse R$ X' in skill


@pytest.mark.parametrize(
    "asked",
    [
        SCENARIOS + "Qual desses preços combina mais com o bife acebolado?",
        SCENARIOS + "Qual desses preços você acha melhor?",
        SCENARIOS + "Por qual desses preços você vende hoje?",
        "Quer colocar o bife acebolado no cardápio? Com R$ 14,90 você lucra R$ 4,11. Qual desses preços você acha melhor?",
    ],
)
def test_a_price_alone_does_not_answer_another_question(asked):
    refusal = accepts(heard("14,90", asked), DISH)
    assert refusal and not refusal.soft


def test_the_price_is_for_the_dish_in_the_question():
    asked = SCENARIOS + "Por qual desses preços você quer colocar a lasanha no cardápio?"
    assert accepts(heard("14,90", asked), DISH, ["Lasanha"])


# ------------------------------------------------------------ a yes with a remark beside it goes to the second reading

NO_LOSS = "Então coloca a R$ 20,90, moça. Não quero trabalhar de graça nem perder dinheiro. Pode colocar assim."
SEE_THEM = "Tá bom, moça, pode ser R$ 14,90 então. Quero ver se a freguesia gosta."


@pytest.mark.parametrize(
    "said, asked",
    [
        (NO_LOSS, OPEN),
        ("Pode colocar a 20,90. Não quero ter prejuízo.", OPEN),
        ("Quero sim. Não quero perder dinheiro.", ONE_PRICE),
        (SEE_THEM, ONE_PRICE),
        ("Quero sim, vou ver se os clientes gostam.", ONE_PRICE),
    ],
)
def test_a_remark_beside_a_yes_is_not_a_refusal(said, asked):
    refusal = accepts(heard(said, asked), DISH)
    assert refusal and refusal.soft


def test_the_price_beside_the_remark_is_hers():
    assert chose_price(heard(NO_LOSS, OPEN), Decimal("20.90"), DISH) is None
    assert chose_price(heard(SEE_THEM, ONE_PRICE), Decimal("14.90"), DISH) is None


@pytest.mark.parametrize(
    "said",
    [
        "Não quero trabalhar de graça.", "Não quero perder dinheiro com bife acebolado", "Não quero colocar", "Não quero ter prejuízo, então não",
        "Coloca só se eu não perder dinheiro", "Pode ser, mas não quero perder dinheiro", "Não quero perder dinheiro, deixa eu pensar",
        "Quero ver se a freguesia gosta", "Quero ver se a freguesia gosta antes", "Primeiro quero ver se a freguesia gosta",
        "Pode ser, mas quero ver se a freguesia gosta", "Quero ver se a freguesia gosta, aí eu coloco", "Só quero ver se a freguesia gosta",
        "Sim, depois que eu ver se a freguesia gosta", "Pode ser, quero ver se o Zé deixa",
    ],
)  # fmt: skip
@pytest.mark.parametrize("asked", [OPEN, ONE_PRICE])
def test_a_no_a_doubt_and_a_condition_stay_refused(asked, said):
    refusal = accepts(heard(said, asked), DISH)
    assert refusal and not refusal.soft


def test_the_remark_alone_is_no_proof_of_the_yes_beside_it():
    refusal = accepts(heard(NO_LOSS, OPEN, quote="Não quero trabalhar de graça nem perder dinheiro."), DISH)
    assert refusal and not refusal.soft


# ------------------------------------------------------------ "as duas bocas" that the agent spoke of, on a stove with four

BURNERS = "Você consegue usar as duas bocas do fogão ao mesmo tempo?"


def burners(said: str, value: int, asked: str = BURNERS):
    answer = confirms(heard(said, asked), catalog.subject("bocas", "bocas do fogão"), "yes", value)
    return answer if isinstance(answer, Refusal) else None


@pytest.mark.parametrize(
    "said",
    [
        "As duas bocas eu consigo usar ao mesmo tempo, o fogão tem 4 bocas e todas funcionam.",
        "Consigo usar as duas bocas sim, meu fogão tem 4 bocas e todas funcionam",
    ],
)
def test_the_two_burners_asked_about_do_not_limit_a_stove_with_four(said):
    assert burners(said, 4) is None
    assert burners(said, 5)


@pytest.mark.parametrize(
    "said",
    [
        "Consigo usar só duas bocas, o fogão tem 4 bocas e todas funcionam",
        "Só consigo usar as duas bocas da frente, o fogão tem 4 bocas e todas funcionam",
        "Consigo usar duas bocas ao mesmo tempo, o fogão tem 4 bocas e todas funcionam",
        "Consigo usar as duas bocas, o fogão tem 4 bocas mas só 2 funcionam",
        "Consigo usar as duas bocas, o fogão tem 4 bocas",
        "Consigo usar as duas bocas, o fogão tem 4 bocas e nem todas funcionam",
        "Consigo usar as duas bocas, o fogão tem 4 bocas, todas funcionam menos uma",
        "Eu uso as duas bocas, o fogão tem 4 bocas e todas funcionam",
        "Consigo usar no máximo as duas bocas, o fogão tem 4 bocas e todas funcionam",
    ],
)
def test_a_real_limit_on_the_burners_stays(said):
    assert burners(said, 4)
