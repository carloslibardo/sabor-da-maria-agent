"""What the last battery got wrong: too many questions, too many prices, a budget warning that came late, and a yes that was lost."""

import pytest

from sabor import verifier
from sabor.consultant import SaborError
from sabor.text import norm

from .test_verifier import read_by

DISH = "escondidinho-de-frango"
SPICED = [
    {"name": "peito de frango", "quantity": 600, "unit": "g"},
    {"name": "páprica picante", "quantity": 1, "unit": "colher de chá"},
    {"name": "pimenta-do-reino", "to_taste": True},
]


# ------------------------------------------------------------- questions of the next message


def questions(texts: list[str]) -> int:
    return sum(text.count("?") for text in texts)


def test_two_seasonings_are_one_question(ready):
    """The pending list asked "do you have it?" and "how much is it?" for each seasoning, and the message got three questions."""
    check = ready.escondidinho(ingredients=SPICED)
    assert check["pergunte_agora"] == ["Você tem páprica picante e pimenta-do-reino em casa?"]
    assert all(questions([p["pergunta"]]) == 1 for p in check["pendencias"])


def test_the_price_of_a_seasoning_is_the_next_question_and_not_this_one(ready):
    (pending, *_) = ready.escondidinho(ingredients=SPICED)["pendencias"]
    assert "preço" in pending["se_ela_nao_tiver"] and "próxima mensagem" in pending["se_ela_nao_tiver"]


def test_what_has_no_price_is_asked_in_one_question(ready):
    more = [{"name": n, "quantity": 100, "unit": "g"} for n in ("camarão", "queijo coalho", "leite de coco")]
    check = ready.escondidinho(ingredients=[*SPICED, *more])
    price, seasoning = check["pergunte_agora"]
    assert price == "Quanto custam camarão, queijo coalho e leite de coco no mercado onde você compra, e em que tamanho vêm?"
    assert seasoning == "Você tem páprica picante e pimenta-do-reino em casa?"


def test_one_missing_price_keeps_its_own_question(table):
    table.escondidinho()
    table.kitchen_is_ready()
    asked = table.agent.dish_check("s1", DISH)["pergunte_agora"]
    assert asked == ["Quanto custa creme de leite no mercado onde você compra, e em que tamanho?"]


def test_what_to_buy_is_not_asked_while_the_kitchen_is_open(table):
    first = table.escondidinho(ingredients=SPICED)["pergunte_agora"]
    assert first == ["Você tem forno que funcione bem?"]


def test_a_doubt_about_the_recipe_comes_before_the_prices(ready):
    check = ready.escondidinho(portions=9)
    assert check["pergunte_agora"] == ["Quantas porções isso rende aí?"]


# ------------------------------------------------------------- her price beside two others


def compared(result: dict) -> list[str]:
    return [option["preco"] for option in result["para_comparar"]]


def test_her_price_comes_with_two_others_and_never_with_four(accepted):
    """Two calls gave one price of hers and three of ours, and the message had four."""
    result = accepted.agent.price_scenarios("s1", DISH, prices=[10])
    assert [o["preco"] for o in result["opcoes"]] == ["R$ 10,00"]
    assert compared(result) == ["R$ 8,90", "R$ 10,90"]
    assert accepted.agent.price_scenarios("s1", DISH, prices=[30])["para_comparar"][0]["preco"] == "R$ 10,90"


@pytest.mark.parametrize(("prices", "others"), [([10, 20], 1), ([5, 10, 20], 0)])
def test_three_prices_is_the_most_in_all(accepted, prices, others):
    assert len(accepted.agent.price_scenarios("s1", DISH, prices=prices)["para_comparar"]) == others


def test_a_price_equal_to_an_option_is_not_shown_twice(accepted):
    assert compared(accepted.agent.price_scenarios("s1", DISH, prices=["10,90"])) == ["R$ 8,90", "R$ 12,90"]


def test_one_call_brings_the_cost_and_her_price(accepted):
    """Without the cost lines the agent called twice, once for the cost and once for her price."""
    hers, ours = accepted.agent.price_scenarios("s1", DISH, prices=[10]), accepted.agent.price_scenarios("s1", DISH)
    assert hers["de_onde_vem_o_custo"] == ours["de_onde_vem_o_custo"]
    assert hers["conta_do_preco_minimo"] == ours["preco_minimo"]["conta"]


# ------------------------------------------------------------- packaging in the early warning


def pays_for_packs(table, price: int, units: int) -> None:
    item = {"kind": "embalagem", "price": price, "quantity": units, "status": "to_buy", "name": "marmita"}
    table.says(f"a marmita custa {price} reais, vem {units}, ainda vou comprar")
    asked = table.agent.kitchen_costs("s1", prices=[item])
    table.asks(asked["pergunte_assim"])
    table.says("sim")
    assert table.agent.kitchen_costs("s1", prices=[item], confirmed=True)["guardado"]


@pytest.fixture
def tight(accepted):
    """One pack of six is 40.00 and the cream is 4.50, so 35.50 are left. Another six portions need another pack."""
    pays_for_packs(accepted, 40, 6)
    return accepted


def another(table, item: str) -> dict:
    """A second dish, with the kitchen confirmed for the bigger menu."""
    table.escondidinho(name="Outro", ingredients=[{"name": item, "quantity": 200, "unit": "g"}])
    table.kitchen_is_ready()
    return table.agent.dish_check("s1", "outro")


def test_the_early_warning_counts_the_packaging(tight):
    another(tight, "camarão")
    said = "camarão de 200 g custa 10 reais"
    tight.says(said)
    offer = {"ingredient": "camarão", "pack_quantity": 200, "pack_unit": "g", "price": 10, "source": "maria", "quote": said}
    result = tight.agent.purchase_quote("s1", [offer])
    assert result["passa_do_orcamento"] == [
        "Outro: as compras somam R$ 50,00, com R$ 40,00 de embalagem, e sobram R$ 35,50. O que mais pesa é a embalagem, R$ 40,00"
    ]


def test_a_dish_that_buys_only_packaging_is_warned_without_breaking(tight):
    (pending,) = another(tight, "batata")["pendencias"]
    assert pending["detalhe"] == "as compras somam R$ 40,00, com R$ 40,00 de embalagem, e sobram R$ 35,50"
    assert "embalagem" in pending["pergunta"]
    assert tight.cream_costs()["passa_do_orcamento"][0].startswith("Outro: as compras somam R$ 40,00, com R$ 40,00 de embalagem")


def test_what_is_left_after_the_dish_counts_the_packaging(ready):
    pays_for_packs(ready, 10, 3)  # one pack is in the plan, and six portions take two
    check = ready.agent.dish_check("s1", DISH)
    assert (check["compras_deste_prato"], check["embalagem_a_comprar"]) == ("R$ 4,50", "R$ 10,00")
    assert check["orcamento_livre_depois"] == "R$ 55,50"
    ready.accepts()
    assert ready.agent.menu_summary()["orcamento"]["livre"] == "R$ 55,50"
    assert ready.agent.dish_check("s1", DISH)["orcamento_livre_depois"] == "R$ 55,50"


# ------------------------------------------------------------- a yes given before the price was known

EARLY = "Tem espaço sim. Pode colocar o escondidinho de frango no cardápio, aceito. Qual item está faltando?"
CLOSES = "Então eu compro mais uma caixinha e fica tudo certo"


@pytest.fixture
def early(table):
    """She accepts while the cream has no price, then gives the price and closes the subject."""
    table.escondidinho()
    table.kitchen_is_ready()
    table.asks("Sobra espaço na geladeira para as 6 porções?")
    table.says(EARLY)
    table.asks("Falta o creme de leite do escondidinho. Quanto você paga na caixinha?")
    return table


def gives_the_price(table, ending: str) -> None:
    said = f"O creme de leite de 200 g custa 4,50. {ending}. Obrigada, moça!"
    table.says(said)
    offer = {"ingredient": "creme de leite", "pack_quantity": 200, "pack_unit": "g", "price": "4,50", "source": "maria"}
    table.agent.purchase_quote("s1", [{**offer, "quote": "creme de leite de 200 g custa 4,50"}])


def test_the_reader_sees_the_yes_she_gave_before_the_price(early):
    reader = read_by(early)
    gives_the_price(early, CLOSES)
    assert early.agent.dish_decide("s1", DISH, "accept", CLOSES)["situacao"] == "aceito"
    (question,) = reader.asked
    assert [said for _, said in question.talk][0] == EARLY and CLOSES in question.text()
    assert question.instructions != verifier.INSTRUCTIONS


@pytest.mark.parametrize("answer", [verifier.NO, verifier.UNSURE])
def test_the_early_yes_alone_accepts_nothing(early, answer):
    read_by(early, answer)
    gives_the_price(early, CLOSES)
    with pytest.raises(SaborError, match="mais do que um sim"):
        early.agent.dish_decide("s1", DISH, "accept", CLOSES)


def test_without_a_reader_the_early_yes_changes_nothing(early):
    gives_the_price(early, CLOSES)
    with pytest.raises(SaborError, match="mais do que um sim"):
        early.agent.dish_decide("s1", DISH, "accept", CLOSES)


def test_only_the_price_is_not_a_yes_even_after_an_early_one(early):
    reader = read_by(early)
    gives_the_price(early, "É o de caixinha")
    with pytest.raises(SaborError, match="não é um aceite"):
        early.agent.dish_decide("s1", DISH, "accept", "O creme de leite de 200 g custa 4,50")
    assert reader.asked == []


def test_a_yes_she_took_back_is_not_shown_as_a_yes(early):
    reader = read_by(early, verifier.UNSURE)
    early.says("pensando bem, não quero esse prato não")
    early.agent.dish_decide("s1", DISH, "reject", "não quero esse prato não")
    early.says("ah, quero ver esse prato de novo, muda de volta")
    early.agent.dish_decide("s1", DISH, "reopen", "quero ver esse prato de novo")
    gives_the_price(early, CLOSES)
    with pytest.raises(SaborError):
        early.agent.dish_decide("s1", DISH, "accept", CLOSES)
    assert all(not question.talk for question in reader.asked)


def test_a_yes_to_another_dish_is_not_a_yes_to_this_one(early):
    reader = read_by(early, verifier.UNSURE)
    early.escondidinho(name="Torta de batata")
    gives_the_price(early, CLOSES)
    with pytest.raises(SaborError):
        early.agent.dish_decide("s1", "torta-de-batata", "accept", CLOSES)
    assert all(not question.talk for question in reader.asked)


def test_an_old_yes_is_not_shown(early):
    reader = read_by(early, verifier.UNSURE)
    for n in range(verifier.EARLIER_YES + 1):
        early.says(f"deixa eu ver aqui o preço {'de novo ' * n}")
        early.asks("Combinado, fico esperando.")
    gives_the_price(early, CLOSES)
    with pytest.raises(SaborError):
        early.agent.dish_decide("s1", DISH, "accept", CLOSES)
    assert all(not question.talk for question in reader.asked)


# ------------------------------------------------------------- an example is not a price


def test_the_notice_after_a_flag_says_not_to_repeat_the_number():
    """ "R$ 4,50 was only an example" was flagged again, because it wrote the number again."""
    from .test_amount_guard import adapter

    assert "sem escrever o numero" in norm(adapter.RECALCULATE) and "exemplo" in adapter.RECALCULATE
