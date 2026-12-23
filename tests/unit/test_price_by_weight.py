"""A price per kilo is not a one-kilo package.

From a real conversation (22 December): she needed 150 g of parmesan and said "100 reais o kg, tem pacotes diversos de 150 a 300g". The
price was saved as a package of 1 kg for R$ 100.00, which passed the R$ 80.00 budget, and the agent asked for the price again.
150 g x 100.00 / 1000 = 15.00.
"""

from decimal import Decimal

import pytest

from sabor import weighed
from sabor.consultant import SaborError
from sabor.ledger import Ledger, Need, Offer
from sabor.proof import Heard

D = Decimal
KILO = (D(1000), "g")


def heard(words, asked=""):
    return Heard("s1", 0, words, words, asked)


def refused(words, price, asked="", later=(), sizes=(), size=KILO, **names):
    """The whole rule: the price is for a kilo, and she can buy less than that. ``later`` has her next messages, or (question, answer)."""
    after = [m if isinstance(m, tuple) else ("", m) for m in later]
    return weighed.said_per(heard(words, asked), D(price), *size, after, **names) or weighed.said_how_sold(
        [(asked, words), *after], 0, *size, [D(s) for s in sizes], price=D(price), **names
    )


HER_WORDS = "100 reais o kg, tem pacotes diversos de 150 a 300g"
ASKED = "Quanto custa o parmesão no mercado onde você compra, e de que tamanho é o pacote?"
DISH = "espaguete-a-carbonara"


@pytest.fixture
def carbonara(table):
    """The kitchen is confirmed, the pantry has 200 g of parmesan and the recipe takes 350 g."""
    table.says(
        "receita minha de espaguete à carbonara: 500 g de espaguete, 4 ovos, 350 g de queijo parmesão ralado e 200 g de bacon. "
        "rende 5 porções, 40 minutos, 1 boca"
    )
    table.agent.recipe_register(
        "s1",
        name="Espaguete à carbonara",
        portions=5,
        minutes=40,
        burners=1,
        own_recipe_quote="receita minha de espaguete à carbonara",
        ingredients=[
            {"name": "espaguete", "quantity": 500, "unit": "g"},
            {"name": "ovos", "quantity": 4, "unit": ""},
            {"name": "queijo parmesão ralado", "quantity": 350, "unit": "g"},
            {"name": "bacon", "quantity": 200, "unit": "g"},
        ],
        steps="Cozinhe a massa e misture tudo.",
    )
    table.kitchen_is_ready()
    return table


def quote(table, words=HER_WORDS, **changes):
    table.asks(ASKED)
    table.says(words)
    item = {
        "ingredient": "queijo parmesão ralado",
        "pack_quantity": 1,
        "pack_unit": "kg",
        "price": 100,
        "source": "maria",
        "quote": words,
        "by_weight": True,
        "pack_sizes": [150, 300],
    }
    return table.agent.purchase_quote("s1", [{k: v for k, v in (item | changes).items() if v is not None}])


# ---- the conversation that failed --------------------------------------------------------------------------------


def test_what_she_said_is_enough_and_nothing_is_left_to_ask(carbonara):
    result = quote(carbonara)
    assert result["precos_guardados"] == [
        {
            "item": "queijo parmesão ralado",
            "preco": "R$ 100,00 o quilo",
            "tamanhos": "de 150 g a 300 g",
            "origem": "ela informou",
            "compra": {"Espaguete à carbonara": "1 pacote de cerca de 150 g: R$ 15,00"},
        }
    ]
    assert result["falta_por_prato"] == {DISH: []}
    assert "passa_do_orcamento" not in result


def test_the_dish_can_be_accepted_and_the_list_shows_the_weight(carbonara):
    quote(carbonara)
    check = carbonara.agent.dish_check("s1", DISH)
    assert (check["pode_aceitar"], check["compras_deste_prato"]) == (True, "R$ 15,00")
    result = carbonara.accepts(DISH)
    assert result["compras"] == [
        {
            "item": "queijo parmesão ralado",
            "embalagens": 1,
            "quantidade": "1 pacote de cerca de 150 g",
            "total": "R$ 15,00",
            "para": "Espaguete à carbonara",
        }
    ]
    assert result["orcamento"]["livre"] == "R$ 65,00"


def test_a_closed_package_over_the_budget_says_why(carbonara):
    words = "o pacote de 1 kg custa 100 reais"
    result = quote(carbonara, words, by_weight=None, pack_sizes=None)
    assert result["passa_do_orcamento"] == [
        "Espaguete à carbonara: as compras somam R$ 100,00 e sobram R$ 80,00. O que mais pesa é queijo parmesão ralado, R$ 100,00"
    ]


def test_nothing_to_buy_is_told_before_the_kitchen_is_confirmed(table):
    table.escondidinho()
    table.says("o creme de leite é 20 reais o quilo, vende por peso")
    item = {"ingredient": "creme de leite", "pack_quantity": 1, "pack_unit": "kg", "price": 20, "source": "maria"}
    result = table.agent.purchase_quote("s1", [{**item, "quote": "20 reais o quilo", "by_weight": True}])
    assert "compra" not in result["precos_guardados"][0]


# ---- how much she buys -------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "missing, sizes, packs, amount, total",
    [
        (150, (150, 300), 1, 150, "15.00"),
        (200, (150, 300), 1, 200, "20.00"),  # she picks a package close to what is missing
        (40, (150, 300), 1, 150, "15.00"),  # the smallest one is more than she needs
        (310, (150, 300), 2, 310, "31.00"),
        (310, (250, 300), 2, 500, "50.00"),  # two packages of at least 250 g
        (150, (340, 340), 1, 340, "34.00"),  # one size only: the whole tin
        (400, (340, 340), 2, 680, "68.00"),
        (120, (0, 0), 1, 120, "12.00"),  # weighed at the counter
        (10, (0, 0), 1, 50, "5.00"),  # nobody weighs 10 g for her
        ("33.33", (0, 0), 1, 50, "5.00"),
        ("173.337", (0, 0), 1, "173.337", "17.33"),  # the scale rounds to the cent
    ],
)
def test_the_purchase_follows_the_sizes(missing, sizes, packs, amount, total):
    offer = Offer("queijo", D(1000), "g", D(100), "maria", by_weight=True, smallest=D(sizes[0]), largest=D(sizes[1]))
    line = _empty(offer).plan([Need("queijo", "queijo", D(missing), "g")]).lines[0]
    assert (line.packs, line.bought, line.purchase_total) == (packs, D(amount), D(total))
    assert line.cost == D(missing) / 10  # the dish pays only for what it uses


def test_what_is_left_of_the_package_serves_the_next_dish():
    offer = Offer("queijo", D(1000), "g", D(100), "maria", by_weight=True, smallest=D(150), largest=D(300))
    ledger = _empty(offer)
    ledger.commit([Need("queijo", "queijo", D(100), "g")])
    second = ledger.commit([Need("queijo", "queijo", D(50), "g")]).lines[0]
    assert (second.from_stock, second.packs, ledger.spent) == (50, 0, D("15.00"))


def _empty(offer):
    class Nothing:
        items: dict = {}

    return Ledger(Nothing(), {offer.name: offer})


def test_a_purchase_by_weight_stays_paid_when_she_counts_more_at_home(carbonara):
    """The same rule of the closed packages: a higher count does not give back money that was spent."""
    quote(carbonara)
    carbonara.accepts(DISH)
    carbonara.says("comprei o queijo, agora tenho 350 g de parmesão")
    carbonara.agent.pantry_update("s1", "queijo parmesão ralado", "g", "agora tenho 350 g", stock_quantity=350)
    assert carbonara.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 15,00"


# ---- only her words make it a price by weight: read wrongly, it would hide what she really spends ---------------


@pytest.mark.parametrize(
    "words, price, size",
    [
        ("o quilo tá 100", "100", (1000, "g")),
        ("Quilo a 99,90", "99.90", (1000, "g")),
        ("R$ 99,90/kg", "99.90", (1000, "g")),
        ("cem reais o quilo", "100", (1000, "g")),
        ("cinco e noventa o quilo", "5.90", (1000, "g")),
        ("5 reais e 90 centavos o quilo", "5.90", (1000, "g")),
        ("tá 100 reais, o quilo", "100", (1000, "g")),
        ("a caixinha tá 3,50 e o extrato pago 20 reais o quilo", "20", (1000, "g")),
        ("8 reais o litro", "8", (1000, "ml")),
        ("9,90 cada 100g", "9.90", (100, "g")),
    ],
)
def test_her_words_give_a_price_by_weight(words, price, size):
    assert weighed.said_per(heard(words), D(price), D(size[0]), size[1]) is None


@pytest.mark.parametrize(
    "words, price, size",
    [
        ("o pacote de 1 kg custa 100 reais", "100", (1000, "g")),
        ("1 kg por 100", "100", (1000, "g")),
        ("100 reais", "100", (1000, "g")),
        ("a caixinha tá 3,50 e o extrato pago 20 reais o quilo", "3.50", (1000, "g")),
        ("a caixinha tá 3,50, o quilo do extrato é 20", "3.50", (1000, "g")),
        ("9,90 cada 100g", "9.90", (1000, "g")),  # ten times cheaper than it is
        ("8 reais o litro", "8", (1000, "g")),
        ("100 reais o kg, mas só vende o quilo inteiro", "100", (1000, "g")),
        ("10 reais 100g", "10", (100, "g")),  # a package of 100 g, in doubt
        ("100 reais o kg fechado", "100", (1000, "g")),
    ],
)
def test_other_prices_are_not_by_weight(words, price, size):
    assert refused(words, price, size=(D(size[0]), size[1]))


def test_the_sizes_she_told_are_asked_of_the_model_and_not_of_her():
    assert refused(HER_WORDS, 100).fix == "envie pack_sizes [150, 300]"
    assert refused(HER_WORDS, 100, sizes=[150, 300]) is None


def test_a_yes_to_the_price_per_kilo_counts():
    asked = "O parmesão custa R$ 100,00 o quilo. É isso?"
    assert weighed.said_per(heard("isso", asked), D(100), D(1000), "g") is None


def test_the_tool_refuses_what_she_did_not_say(carbonara):
    with pytest.raises(SaborError, match="não disse que R\\$ 100,00 é o preço de 1 kg"):
        quote(carbonara, "o pacote de 1 kg custa 100 reais", pack_sizes=None)
    with pytest.raises(SaborError, match="ela não falou de pacote de 20 g"):
        quote(carbonara, pack_sizes=[20, 300])
    with pytest.raises(SaborError, match="só vale com by_weight"):
        quote(carbonara, by_weight=None)
    with pytest.raises(SaborError, match="peso ou volume"):
        quote(carbonara, pack_unit="un")
    with pytest.raises(SaborError, match="menor e o maior"):
        quote(carbonara, pack_sizes=[150, 200, 300])
    assert not carbonara.store.read()["offers"]


def test_the_sizes_may_come_in_another_message(carbonara):
    carbonara.says("100 reais o kg")
    carbonara.asks("E de que tamanho são os pacotes?")
    carbonara.says("de 150 a 300g")
    item = {"ingredient": "queijo parmesão ralado", "pack_quantity": 1, "pack_unit": "kg", "price": 100, "source": "maria"}
    result = carbonara.agent.purchase_quote(
        "s1", [{**item, "quote": "100 reais o kg", "by_weight": True, "pack_sizes": [150, 300]}]
    )
    assert result["precos_guardados"][0]["tamanhos"] == "de 150 g a 300 g"


def test_a_page_must_show_the_price_per_kilo(carbonara):
    item = {"ingredient": "queijo parmesão ralado", "pack_quantity": 1, "pack_unit": "kg", "price": "89,90", "source": "web"}
    carbonara.opens("https://mercado.com/a", "Parmesão pacote R$ 89,90")
    with pytest.raises(SaborError, match="não mostra"):
        carbonara.agent.purchase_quote("s1", [{**item, "url": "https://mercado.com/a", "by_weight": True}])
    carbonara.opens("https://mercado.com/b", "Frango R$ 12,90\nParmesão fracionado\nR$ 89,90/kg")
    result = carbonara.agent.purchase_quote("s1", [{**item, "url": "https://mercado.com/b", "by_weight": True}])
    assert result["precos_guardados"][0]["preco"] == "R$ 89,90 o quilo"


def test_a_closed_package_is_still_shown_as_before(carbonara):
    result = carbonara.cream_costs()
    assert result["precos_guardados"][0] == {
        "item": "creme de leite",
        "embalagem": "200 g",
        "preco": "R$ 4,50",
        "origem": "ela informou",
    }
