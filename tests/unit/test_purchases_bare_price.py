"""She says what it cost without "reais", and the model leaves the money out. The account must not keep the planned price in silence."""

import pytest

from sabor.consultant import SaborError

from .test_purchases import CHICKEN, chicken, money, tells  # noqa: F401
from .test_purchases_second_review import purchases_of


@pytest.mark.parametrize(
    "words",
    [
        "comprei o frango, foi 65",
        "comprei o frango, foi 65. quanto sobra dos 80?",
        "comprei o frango, 65",
        "comprei o frango, saiu 65",
        "comprei o frango, saiu por 65",
        "comprei o frango, ficou em 65",
        "comprei o frango, foi 65 no total",
        "comprei o frango, foi 65,50",
        "comprei o frango, tudo 65",
        "comprei o frango, total 65",
        "comprei o frango. 65",
        "comprei o frango e foi 65",
        "comprei o frango, foi sessenta e cinco",
        "comprei os 3 pacotes de frango, foi 65",
        "comprei o frango, foram 65",
        "comprei o frango 65",
        "comprei o frango, foi 65 com desconto",
        "comprei o frango, paguei 65 reais com desconto",
        "comprei o frango, foi 65, até barato",
        "comprei o frango, 65 na feira",
        "comprei o frango, 65 os três",
        "comprei o frango, era 60 mas foi 65",
        "comprei o frango, era 60 reais mas paguei 65 reais",
    ],
)
def test_a_price_without_the_currency_is_not_lost(chicken, words):  # noqa: F811
    with pytest.raises(SaborError) as refused:
        tells(chicken, words, CHICKEN)
    assert "quanto pagou" in str(refused.value) and not purchases_of(chicken)
    tells(chicken, words, CHICKEN, paid=65.5 if "65,50" in words else 65)
    assert money(chicken) == ("R$ 65,50" if "65,50" in words else "R$ 65,00")


@pytest.mark.parametrize(
    "words",
    [
        "comprei o frango, foi 60",
        "comprei o frango, foi sessenta",
        "comprei o frango, foram 3",
        "comprei o frango, 3 pacotes",
        "comprei o frango, foram 3 kg",
        "comprei o frango, foi 20 cada",
        "comprei o frango, foi 20 cada, 60 no total",
        "comprei o frango, foi ontem",
        "comprei o frango dia 20",
        "comprei o frango, foi às 10 horas",
        "comprei o frango hoje, 10h da manhã",
        "comprei o frango, foi 1 hora de fila",
        "comprei o frango. quanto sobra dos 80?",
        "comprei o frango, ainda tenho 20",
        "comprei o frango, sobrou 20",
        "comprei o frango, foi 2 no mercado e 1 na feira",
        "comprei o frango, demorou 40 minutos",
        "comprei o frango, teve 5 reais de desconto",
        "comprei o frango, 5 reais mais barato que no outro mercado",
    ],
)
def test_a_number_that_is_no_price_does_not_stop_the_purchase(chicken, words):  # noqa: F811
    tells(chicken, words, CHICKEN)
    assert purchases_of(chicken) and money(chicken) == "R$ 60,00"


def test_a_price_that_may_be_of_each_one_is_read_back(chicken):  # noqa: F811
    with pytest.raises(SaborError, match="só muda com o sim dela"):
        tells(chicken, "comprei o frango, saiu a 65", CHICKEN, paid=65)
    assert not purchases_of(chicken)
