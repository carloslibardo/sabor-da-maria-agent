"""Ways of hiding what she spends behind a price per kilo. Each case was accepted, or refused, wrongly by the first version of the rule."""

from decimal import Decimal

import pytest

from sabor import weighed
from sabor.consultant import SaborError
from sabor.ledger import Offer

from .test_price_by_weight import DISH, KILO, carbonara, heard, quote, refused  # noqa: F401  (carbonara is a fixture)

D = Decimal


def refusal(words, price, asked="", **more):
    return refused(words, price, asked, **more)


def not_per_kilo(words, price, asked="", later=(), size=KILO):
    after = [m if isinstance(m, tuple) else ("", m) for m in later]
    return weighed.said_per(heard(words, asked), D(price), *size, after)


# ---- a closed package, in other words ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "words",
    [
        "100 reais o kg. Só vende o pacote fechado",
        "100 reais o kg, só tem pacote de 1 kg",
        "100 reais o kg\nmas é pacote fechado",
        "100 reais o kg, o pacote vem com 1 kg",
        "100 reais o quilo, não vende menos",
        "100 reais o quilo, não fracionam",
        "100 reais o quilo, não dá pra comprar menos que 1 kg",
        "100 reais o quilo, tem que levar 1 kg",
        "100 reais o quilo, só vende a peça de 3 kg",
        "100 reais o quilo, vem lacradinho",
        "100 reais o quilo, é fexado",
        "100 reais o kg, só tem pacote de 500 g a 1 kg",
        "100 reais o quilo, no mínimo 1 kg",
        "100 reais o quilo, pacote de um quilo",
        "100 reais o quilo, mas o pacote é de quilo",
        "100 reais o kg, vende só o quilo mesmo",
        "100 reais o quilo, somente o pacote",
        "100 reais o quilo a partir de 5 kg",
        "100 reais o quilo no atacado, acima de 3 kg",
        "100 reais o quilo, n vende menos",
        "100 reais o quilo, num vende menos",
        "100 reais o quilo, menos que isso não vende",
        "100 reais o quilo, eles não vendem pedaço",
        "100 reais o quilo, não vende por grama",
        "100 reais o quilo, tem que ser o quilo todo",
        "100 reais o quilo, vem a peça toda",
        "100 reais o quilo, compra mínima de 1 kg",
        "100 reais o kg, já vem embalado a vácuo",
        "100 reais o kg, pct de 1kg",
        "100 reais o kg, bloco de 1 kg",
        "100 reais o kg, é de 1 kg",
        "é 100 reais o quilo o pacote",
        "100 reais o kg, preciso levar o pacote de 1 kg",
        "100 reais o kg, é o pacotão",
        "100 reais o kg, tem só o grandão",
        "100 reais o kg, não tem pacote menor",
        "100 reais o kg, não preciso do quilo todo",
        "100 reais o kg, quero comprar menos",
        "100 reais o kg, dá pra levar pelo menos 1 kg",
        "100 reais o kg, vende por menos no atacado",
        "100 reais o kg, vende por peso mas só o pacote fechado",
        "100 reais o kg, acho que dá pra comprar menos",
        "100 reais o kg, dá pra comprar menos?",
        "100 reais o kg",  # nothing says that she can buy less
    ],
)
def test_a_closed_package_is_never_a_loose_purchase(words):
    assert refusal(words, 100)


def test_the_closed_package_may_come_with_the_yes_or_later():
    asked = "O parmesão custa R$ 100,00 o quilo. É isso?"
    assert refusal("sim, mas é pacote fechado de 1 kg", 100, asked)
    assert refusal("isso, só que só vende o quilo inteiro", 100, asked)
    assert refusal("não, só vende o pacote fechado de 1 kg", 100, asked)
    assert refusal("100 reais o kg", 100, later=["ah, só vende o pacote fechado"])
    assert refusal("100 reais o kg", 100, later=["o pacote é de 1 kg"])


LESS = "R$ 100,00 o quilo, anotei. Dá para comprar menos de 1 kg?"
FIXED = "Só vende o pacote fechado de 1 kg?"


@pytest.mark.parametrize(
    "answer", ["sim", "dá sim", "Dá", "dá pra comprar menos sim", "👍", "vende sim", "pesa na hora", "sim, eles cortam na hora"]
)
def test_one_question_settles_it(answer):
    assert refused("100 reais o kg", 100, later=[(LESS, plain(answer))]) is None


@pytest.mark.parametrize(
    "asked, answer",
    [
        (LESS, "não"),
        (LESS, "n"),
        (LESS, "não dá"),
        (LESS, "não sei"),
        (LESS, "acho que sim"),
        (LESS, "sim, mas só o grande"),
        (LESS, "tem só o grandão"),
        (LESS, "tem que ser o quilo"),
        (LESS, "1 kg"),
        (LESS, "vende em bloco"),
        (FIXED, "sim"),
        (FIXED, "isso"),
        (FIXED, "não sei"),
        (FIXED, "não, só o quilo mesmo"),
        ("De que tamanho é o pacote?", "1 kg"),
        ("De que tamanho é o pacote?", "de 1 kg"),
        ("De que tamanho é o pacote?", "um quilo"),
        ("Dá para comprar menos, ou o pacote é fechado?", "sim"),
        ("E o bacon, dá para comprar menos de 1 kg?", "sim"),
    ],
)
def test_answers_that_do_not_say_she_can_buy_less(asked, answer):
    assert refused("100 reais o kg", 100, later=[(asked, answer)], name="queijo parmesão", others=["bacon"])


@pytest.mark.parametrize(
    "later",
    [
        "só vende o pacote fechado, 100 reais",
        "ah não, 100 é o pacote de 1 kg",
        "o bacon é 20 reais, e o parmesão só vende o pacote fechado de 1 kg",
        "errei, o parmesão é só o pacote fechado",
    ],
)
def test_a_correction_counts_even_with_an_amount_in_it(later):
    names = {"name": "queijo parmesão", "others": ["bacon"]}
    assert refused("100 reais o kg", 100, later=[later], **names)
    assert "parmesão" not in later or refused("100 reais o kg, vende por peso", 100, later=[later], **names)


def test_the_newest_word_counts():
    first = "100 reais o quilo, só vende o quilo inteiro"
    assert refused(first, 100)
    assert refused(first, 100, later=[(LESS, "sim")]) is None
    assert refused("100 reais o quilo, vende por peso", 100, later=[(LESS, "não")])


@pytest.mark.parametrize(
    "later", ["uso o ovo inteiro", "só tem 1 kg de arroz aqui", "a pimenta vem no pote de 50 g", "o macarrão tem pacote de 500 g"]
)
def test_other_food_says_nothing_of_the_cheese(later):
    assert refused("100 reais o kg, vende por peso", 100, later=[later], name="queijo parmesão ralado", others=["ovos"]) is None


def test_the_kind_of_food_is_not_the_name_of_another_one():
    names = {"name": "parmesão", "others": ["queijo mussarela"]}
    assert refused("o queijo é 100 reais o kg, só vende fechado, por peso", 100, **names)
    assert refused("o queijo é 100 reais o kg, vende por peso", 100, **names) is None


def test_the_question_that_the_refusal_suggests_always_has_a_way_out():
    fix = not_per_kilo("o parmesão tá 100", 100).fix
    assert "“R$ 100,00 o quilo?”" in fix
    for answer in ("o quilo", "é o quilo", "o quilo mesmo", "exato", "sim", "isso", "é", "uhum", "isso, o quilo"):
        asked = [("R$ 100,00 o quilo?", answer)]
        assert not_per_kilo("o quilo por volta de 100", 100, later=asked) is None, answer
        assert weighed.agreed(heard(answer, "R$ 100,00 o quilo?"), D(100), *KILO), answer
    assert not_per_kilo("o parmesão tá 100", 100, later=[("R$ 100,00 o quilo?", "não, o pacote")])
    assert "“Dá para comprar menos de 1 kg?”" in refused("100 reais o kg", 100).fix


def plain(text):
    from sabor.text import spoken

    return spoken(text)


def test_another_purchase_later_does_not_change_this_one():
    assert not refusal("100 reais o kg, vende por peso", 100, later=["o pacote de 500 g custa 20 reais"])
    others = ["bacon", "ovos"]
    assert not refusal(
        "100 reais o kg, vende por peso", 100, later=["o bacon só vem fechado"], name="queijo parmesão ralado", others=others
    )
    words = "o bacon é 40 o pacote de 500 g e o quilo do parmesão é 100, vende por peso"
    assert not refusal(words, 100, name="queijo parmesão ralado", others=others)


@pytest.mark.parametrize(
    "words",
    [
        "100 reais o quilo, não precisa comprar inteiro",
        "100 reais o quilo, não é fechado, pesa na hora",
        "100 o quilo, pesa na hora, o mercado tava quase fechado",
        "100 reais o quilo, não precisa levar o quilo inteiro",
        "100 reais o quilo, sem mínimo",
        "100 reais o quilo, não sou obrigada a levar o quilo",
        "100 reais o quilo, dá pra comprar menos",
        "100 reais o quilo, compro só o que precisa",
        "100 reais o quilo, vende qualquer quantidade",
        "100 reais o quilo, não tem pacote, vende por peso",
    ],
)
def test_words_that_deny_the_closed_package(words):
    assert refusal(words, 100) is None


def test_the_sizes_she_told_must_come_along():
    assert "pack_sizes [5000]" in refusal("o saco de 5 kg sai 20 reais o quilo", 20).fix
    assert "pack_sizes [500, 1000]" in refusal("100 reais o kg, só tem pacote de 500 g a 1 kg", 100).fix
    assert refusal("o saco de 5 kg sai 20 reais o quilo", 20, sizes=[5000]) is None
    assert refusal("100 reais o kg, só vende pacote fechado de 1 kg", 100, sizes=[1000]) is None
    assert refusal("100 reais o kg, só tem pacote de 1 kg", 100, sizes=[150, 300])  # sizes of something else
    assert refusal("o pacote de 5 kg sai 100 reais, dá 20 reais o quilo", 20)


# ---- the price of another thing ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "words, price",
    [
        ("o pacote tá 35 reais, o quilo não vi", "35"),
        ("o pacote tá 35, o quilo sai mais caro", "35"),
        ("a caixinha tá 3,50 e o quilo do extrato é 20", "3.50"),
        ("o bacon é 40 o pacote e o quilo do parmesão é 100", "40"),
        ("a caixinha tá três e cinquenta e o extrato vinte reais o quilo", "3.50"),
        ("a caixinha 3 reais e 50 centavos e o extrato 5 reais e 90 centavos o quilo", "3.50"),
        ("100 reais, o quilo eu não sei", "100"),
        ("35 o pacote, o quilo 100", "35"),
    ],
)
def test_the_kilo_belongs_to_another_price(words, price):
    assert not_per_kilo(words, price)


@pytest.mark.parametrize(
    "words, price",
    [
        ("a caixinha tá 3,50 e o quilo do extrato é 20", "20"),
        ("o bacon é 40 o pacote e o quilo do parmesão é 100", "100"),
        ("a caixinha tá três e cinquenta e o extrato vinte reais o quilo", "20"),
        ("a caixinha 3 reais e 50 centavos e o extrato 5 reais e 90 centavos o quilo", "5.90"),
        ("35 o pacote, o quilo 100", "100"),
    ],
)
def test_and_the_right_one_is_still_read(words, price):
    assert not_per_kilo(words, price) is None


# ---- how people say it -------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "words, price",
    [
        ("o preço do quilo é 100 reais", "100"),
        ("100 reais é o preço do quilo", "100"),
        ("o valor do kg tá 100", "100"),
        ("o quilo do parmesão, tá 100 reais", "100"),
        ("quilo: 100 reais", "100"),
        ("R$ 100 kg", "100"),
        ("5 e 90 o quilo", "5.90"),
        ("5 reais e 90 o quilo", "5.90"),
        ("39 e 90 o quilo", "39.90"),
        ("trinta e nove e noventa o quilo", "39.90"),
        ("100 conto o quilo", "100"),
        ("100 pila o quilo", "100"),
        ("fica 100 reais cada quilo", "100"),
        ("a 100 reais, por quilo", "100"),
        ("sai por 100 reais, no quilo", "100"),
        ("o quilo do parmesão ta uns 100 reais", "100"),
        ("acho que é uns 100 reais o quilo", "100"),
        ("1.200 reais o quilo", "1200"),
        ("100 reais o quilo, preciso de 350 g", "100"),
        ("o quilo saiu 100 reais", "100"),
        ("o quilo saiu por 100", "100"),
        ("o quilo eu pago 100", "100"),
        ("o quilo custa em torno de 100 reais", "100"),
        ("o kg do queijo tá na faixa de 100 reais", "100"),
        ("100 reais p/ kg", "100"),
        ("100 reais p/kg", "100"),
        ("100 reais (kg)", "100"),
        ("100 reais por quilo, dá pra levar 150 g", "100"),
        ("lá no mercado o quilo do queijo parmesão tá saindo a 100 reais", "100"),
    ],
)
def test_common_ways_of_saying_it(words, price):
    assert not_per_kilo(words, price) is None


def test_the_price_of_100_grams():
    assert refusal("10 reais as 100 gramas", 10, size=(D(100), "g")) is None
    assert refusal("10 reais a cada 100g", 10, size=(D(100), "g")) is None


def test_the_question_may_say_the_kilo():
    assert not_per_kilo("100 reais", 100, "Quanto custa o quilo do parmesão?") is None
    assert not_per_kilo("sim", 100, "Os R$ 100,00 são o preço do quilo?") is None
    assert not_per_kilo("100 reais o pacote", 100, "Quanto custa o quilo do parmesão?")
    assert not_per_kilo("100 reais", 100, "Quanto custa o quilo do parmesão? E o pacote do bacon, quanto custa?")
    assert not_per_kilo("sim", 100, "É R$ 100,00 o quilo ou o pacote?")


def test_she_may_say_the_kilo_after_the_price():
    assert not_per_kilo("100 reais", 100, later=["isso, é o quilo, dá pra comprar menos sim"]) is None
    assert not_per_kilo("100 reais", 100, later=["o quilo eu não sei"])
    assert not_per_kilo("o pacote tá 100 reais", 100, later=["é o quilo do bacon que eu não sei"])


# ---- the sizes ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "words, sizes",
    [
        ("100 reais o kg, vem em pacotes de 1 a 2 kg", [1, 2]),
        ("100 reais o kg, vem em pacotes de 1 a 2 kg", [1]),
        ("100 reais o kg, pacote de meio quilo a 1 kg", ["0.5", 1]),
        ("100 reais o kg, pacotes de 150 a 300g", ["0.15", "0.3"]),
    ],
)
def test_kilos_are_never_read_as_grams(carbonara, words, sizes):  # noqa: F811
    with pytest.raises(SaborError, match="gramas ou ml"):
        quote(carbonara, words, pack_sizes=[float(s) for s in sizes])


@pytest.mark.parametrize(
    "words, sizes",
    [
        ("100 reais o kg, pacote de ½ kg", [500]),
        ("100 reais o kg, pacote de 1/2kg", [500]),
        ("100 reais o kg, pacote de 1/4 de kg", [250]),
        ("100 reais o kg, pacote de quinhentos gramas", [500]),
        ("100 reais o kg, bandejinha de 200g", [200]),
        ("100 reais o kg, pacotes de 150, 200 e 300g", [150, 300]),
        ("100 reais o kg, pacote de um quilo e meio", [1500]),
    ],
)
def test_ways_of_writing_a_size(words, sizes):
    assert refused(words, 100).fix == f"envie pack_sizes {sizes}"
    assert refused(words, 100, sizes=sizes) is None


def test_the_same_sizes_in_grams(carbonara):  # noqa: F811
    result = quote(carbonara, "100 reais o kg, vem em pacotes de 1 a 2 kg", pack_sizes=[1000, 2000])
    assert "R$ 100,00" in result["passa_do_orcamento"][0]
    result = quote(carbonara, "100 reais o kg, pacote de meio quilo a 1 kg", pack_sizes=[500, 1000])
    assert result["precos_guardados"][0]["compra"] == {"Espaguete à carbonara": "1 pacote de cerca de 500 g: R$ 50,00"}


def test_two_sizes_are_not_a_range(carbonara):  # noqa: F811
    result = quote(carbonara, "100 reais o kg, tem pacote de 100 g e pacote de 200 g", pack_sizes=[100, 200])
    saved = result["precos_guardados"][0]
    assert saved["tamanhos"] == "100 g ou 200 g"
    assert saved["compra"] == {"Espaguete à carbonara": "1 pacote de cerca de 200 g: R$ 20,00"}


@pytest.mark.parametrize("missing, packs, amount", [(260, 1, 300), (150, 1, 150), (310, 2, 450), (460, 2, 600), (40, 1, 150)])
def test_separate_sizes_take_the_cheapest_that_covers_it(missing, packs, amount):
    offer = Offer("queijo", D(1000), "g", D(100), "maria", by_weight=True, smallest=D(150), largest=D(300), separate=True)
    assert offer.purchase(D(missing)) == (packs, D(amount), D(amount) / 10)


# ---- pages -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "page",
    [
        "Queijo Parmesão Ralado pacote 5kg\nR$ 449,50\nR$ 89,90/kg",
        "Queijo Parmesão peça 1kg R$ 89,90 (R$ 89,90/kg)",
        "Queijo Parmesão peça\nR$ 89,90/kg\nEmbalagem fechada de 1 kg",
        "Queijo Parmesão peça\nR$ 89,90/kg\nPeso aproximado: 1 kg",
        "Queijo Parmesão peça inteira\nR$ 89,90/kg",
        "Queijo Parmesão 1kg\nMarca\n5 estrelas\n20 avaliações\nEm estoque\nR$ 89,90/kg",
    ],
)
def test_the_unit_price_of_a_big_package(carbonara, page):  # noqa: F811
    with pytest.raises(SaborError, match="a página (vende|não diz)"):
        _from_page(carbonara, page)


def test_sizes_that_the_page_does_not_show(carbonara):  # noqa: F811
    page = "Parmesão peça de 1 kg a 2 kg\nR$ 89,90/kg"
    with pytest.raises(SaborError, match="página"):
        _from_page(carbonara, page, pack_sizes=[100, 200])
    result = _from_page(carbonara, page, pack_sizes=[1000, 2000])
    assert result["precos_guardados"][0]["compra"] == {"Espaguete à carbonara": "1 pacote de cerca de 1 kg: R$ 89,90"}


def _from_page(table, text, **extra):
    table.opens("https://mercado.com/p", text)
    item = {"ingredient": "queijo parmesão ralado", "pack_quantity": 1, "pack_unit": "kg", "price": "89,90", "source": "web"}
    return table.agent.purchase_quote("s1", [{**item, "url": "https://mercado.com/p", "by_weight": True, **extra}])


# ---- the money already spent, and what she hears -----------------------------------------------------------------


def test_what_was_paid_by_weight_survives_a_closed_package(carbonara):  # noqa: F811
    def counts(words, grams):
        carbonara.says(words)
        carbonara.agent.pantry_update("s1", "queijo parmesão ralado", "g", words, stock_quantity=grams)
        return carbonara.agent.menu_summary()["orcamento"]["comprometido"]

    quote(carbonara)
    carbonara.accepts(DISH)
    assert counts("comprei o queijo, agora tenho 350 g", 350) == "R$ 15,00"
    assert counts("estragou, agora tenho só 200 g", 200) == "R$ 30,00"
    words = "o pacote de 200 g custa 20 reais"
    quote(carbonara, words, by_weight=None, pack_sizes=None, pack_quantity=200, pack_unit="g", price=20)
    assert carbonara.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 35,00"
    assert counts("comprei outro, agora tenho 400 g", 400) == "R$ 35,00"


def test_a_purchase_saved_by_the_old_version_is_still_paid(carbonara):  # noqa: F811
    quote(carbonara)
    carbonara.accepts(DISH)
    with carbonara.store.change("old", {}) as state:
        offer = {**state["offers"]["queijo parmesao ralado"], "packs": "0.15"}
        state["dishes"][DISH]["bought"] = {"queijo parmesao ralado": offer}
    assert carbonara.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 15,00"


def test_an_item_listed_twice_in_the_dish_is_one_purchase(table):
    table.says("receita minha de macarrão: 500 g de queijo coalho, 100 g de queijo coalho. rende 5 porções, 40 minutos, 1 boca")
    cheese = {"name": "queijo coalho", "unit": "g"}
    table.agent.recipe_register(
        "s1",
        name="Macarrão",
        portions=5,
        minutes=40,
        burners=1,
        own_recipe_quote="receita minha de macarrão",
        ingredients=[{**cheese, "quantity": 500}, {**cheese, "quantity": 100}],
        steps="Cozinhe tudo.",
    )
    table.kitchen_is_ready()
    table.says("150 reais o quilo do queijo coalho, vende por peso")
    item = {"ingredient": "queijo coalho", "pack_quantity": 1, "pack_unit": "kg", "price": 150, "source": "maria"}
    result = table.agent.purchase_quote("s1", [{**item, "quote": "150 reais o quilo", "by_weight": True}])
    assert result["precos_guardados"][0]["compra"] == {"Macarrão": "cerca de 600 g: R$ 90,00"}
    assert "O que mais pesa é queijo coalho, R$ 90,00" in result["passa_do_orcamento"][0]


def test_long_texts_are_read_quickly():
    import time

    start = time.perf_counter()
    weighed.shown_by_weight("Parmesão 500 g R$ 20,00 R$ 89,90/kg " * 1700, D("89.90"), *KILO)  # the size of the longest page kept
    not_per_kilo("100 reais o kg " * 700, 90)
    assert time.perf_counter() - start < 5


def test_the_whole_conversation_when_she_tells_only_the_price(carbonara):  # noqa: F811
    with pytest.raises(SaborError, match="ainda não disse se dá para comprar menos de 1 kg"):
        quote(carbonara, "100 reais o kg", pack_sizes=None)
    carbonara.asks("Dá para comprar menos de 1 kg?")
    carbonara.says("dá sim")
    item = {"ingredient": "queijo parmesão ralado", "pack_quantity": 1, "pack_unit": "kg", "price": 100, "source": "maria"}
    result = carbonara.agent.purchase_quote("s1", [{**item, "quote": "100 reais o kg", "by_weight": True}])
    assert result["precos_guardados"][0]["compra"] == {"Espaguete à carbonara": "cerca de 150 g: R$ 15,00"}


def test_the_price_that_she_only_confirms(carbonara):  # noqa: F811
    carbonara.says("o quilo por volta de 100")
    carbonara.asks("R$ 100,00 o quilo?")
    carbonara.says("exato, pesa na hora")
    item = {"ingredient": "queijo parmesão ralado", "pack_quantity": 1, "pack_unit": "kg", "price": 100, "source": "maria"}
    result = carbonara.agent.purchase_quote("s1", [{**item, "quote": "exato, pesa na hora", "by_weight": True}])
    assert result["precos_guardados"][0]["preco"] == "R$ 100,00 o quilo"
