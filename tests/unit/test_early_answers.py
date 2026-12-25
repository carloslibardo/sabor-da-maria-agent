"""What the last battery got wrong: too many questions, too many prices, a budget warning that came late, and a yes that was lost."""

import pytest

from sabor import proof, verifier, views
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


SEASONINGS = (
    "Você tem páprica picante e pimenta-do-reino em casa? (se ela já disse que não tem, não repita: pergunte o preço e o tamanho)"
)


def questions(texts: list[str]) -> int:
    return sum(text.count("?") for text in texts)


def test_two_seasonings_are_one_question(ready):
    """The pending list asked "do you have it?" and "how much is it?" for each seasoning, and the message got three questions."""
    check = ready.escondidinho(ingredients=SPICED)
    assert check["pergunte_agora"] == [SEASONINGS]
    assert all(questions([p["pergunta"]]) == 1 for p in check["pendencias"])


def test_the_price_of_a_seasoning_is_the_next_question_and_not_this_one(ready):
    (pending, *_) = ready.escondidinho(ingredients=SPICED)["pendencias"]
    assert "preço" in pending["se_ela_nao_tiver"] and "próxima mensagem" in pending["se_ela_nao_tiver"]


def test_after_a_no_the_agent_is_told_to_ask_the_price(ready):
    """Only "do you have it?" was left, and nothing said what to ask when she had already answered no."""
    ready.escondidinho(ingredients=SPICED)
    waiting = ready.cream_costs()["falta_por_prato"][DISH]
    assert all("se ela já disse que não tem, não repita: pergunte o preço" in q for q in waiting)
    assert "pergunte o preço e o tamanho" in ready.agent.context("s1")


def test_the_same_item_twice_is_asked_once(ready):
    twice = [{"name": n, "quantity": 100, "unit": "g"} for n in ("queijo coalho", "queijo coalho")]
    assert ready.escondidinho(ingredients=[*SPICED, SPICED[1], *twice])["pergunte_agora"] == [
        "Quanto custa queijo coalho no mercado onde você compra, e em que tamanho?",
        SEASONINGS,
    ]


@pytest.mark.parametrize("kind", ["price_estimated", "pack_size"])
def test_the_same_question_twice_is_asked_once(kind):
    twice = [{"tipo": kind, "item": "queijo", "pergunta": "Quanto vem na embalagem de queijo?"}] * 2
    assert views.ask_now(twice) == ["Quanto vem na embalagem de queijo?"]


def test_the_purchase_brings_the_next_questions(ready):
    ready.escondidinho(ingredients=[*SPICED, {"name": "camarão", "quantity": 100, "unit": "g"}])
    assert ready.cream_costs()["pergunte_agora"][DISH] == ready.agent.dish_check("s1", DISH)["pergunte_agora"]


def test_what_has_no_price_is_asked_in_one_question(ready):
    more = [{"name": n, "quantity": 100, "unit": "g"} for n in ("camarão", "queijo coalho", "leite de coco")]
    check = ready.escondidinho(ingredients=[*SPICED, *more])
    price, seasoning = check["pergunte_agora"]
    assert price == "Quanto custam camarão, queijo coalho e leite de coco no mercado onde você compra, e em que tamanho vêm?"
    assert seasoning == SEASONINGS


def test_one_missing_price_keeps_its_own_question(table):
    table.escondidinho()
    table.kitchen_is_ready()
    asked = table.agent.dish_check("s1", DISH)["pergunte_agora"]
    assert asked == ["Quanto custa creme de leite no mercado onde você compra, e em que tamanho?"]


def test_what_to_buy_is_not_asked_while_the_kitchen_is_open(table):
    first = table.escondidinho(ingredients=SPICED)["pergunte_agora"]
    assert first[0] == "Você tem forno que funcione bem?" and len(first) == 2 and "bocas" in first[1]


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


def refused_without_the_early_yes(table, dish: str = DISH) -> None:
    """The reader may still be asked about her newest words, but not as if she had said yes before."""
    reader = read_by(table, verifier.UNSURE)
    gives_the_price(table, CLOSES)
    with pytest.raises(SaborError):
        table.agent.dish_decide("s1", dish, "accept", CLOSES)
    assert all(not question.talk for question in reader.asked)


@pytest.mark.parametrize("said", ["😊", "🙏", "sim, fechado, a freguesia do bairro vai adorar! 😊"])
def test_an_emoji_alone_does_not_break_the_acceptance(table, said):
    """The parts of an older message were read one by one, and an emoji has no words."""
    table.escondidinho()
    table.kitchen_is_ready()
    table.asks("Quer colocar o escondidinho no cardápio?")
    table.says(said)
    table.asks("Falta o creme de leite do escondidinho. Quanto você paga na caixinha?")
    read_by(table)
    gives_the_price(table, CLOSES)
    assert table.agent.dish_decide("s1", DISH, "accept", CLOSES)["situacao"] == "aceito"


@pytest.mark.parametrize(
    "changed",
    [
        {"batches": 2},
        {"minutes": 90},
        {
            "ingredients": [
                {"name": "carne moída", "quantity": 600, "unit": "g"},
                {"name": "creme de leite", "quantity": 200, "unit": "g"},
            ]
        },
    ],
)
def test_a_yes_to_the_dish_as_it_was_is_not_a_yes_to_the_dish_as_it_is(early, changed):
    """She said yes to six portions, and the agent registered twelve in the same turn."""
    early.escondidinho(**changed)
    refused_without_the_early_yes(early)


def test_the_same_recipe_registered_again_keeps_her_yes(early):
    early.escondidinho()
    reader = read_by(early)
    gives_the_price(early, CLOSES)
    assert early.agent.dish_decide("s1", DISH, "accept", CLOSES)["situacao"] == "aceito"
    assert reader.asked[0].talk


def test_a_dish_from_another_conversation_or_from_a_shortened_one_has_no_early_yes(early):
    """There is no telling which came first, the yes or the recipe, so the question is asked once more."""
    early.escondidinho(batches=2)
    early.asks("Rende 12 porções. Quer colocar o escondidinho no cardápio?")
    early.says("quero sim!")
    early.history = early.history[-2:]
    refused_without_the_early_yes(early)
    early.new_session()
    early.asks("Quer colocar o escondidinho no cardápio?")
    early.says("quero sim!")
    early.asks("Falta o creme de leite do escondidinho. Quanto você paga na caixinha?")
    refused_without_the_early_yes(early)


def test_a_yes_from_before_a_rejection_does_not_come_back_with_a_new_registration(early):
    early.says("pensando bem, não quero esse prato não")
    early.agent.dish_decide("s1", DISH, "reject", "não quero esse prato não")
    early.says("ah, quero ver esse prato de novo, muda de volta")
    early.agent.dish_decide("s1", DISH, "reopen", "quero ver esse prato de novo")
    early.escondidinho()
    refused_without_the_early_yes(early)


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ("Para o escondidinho, sobra espaço na geladeira?", "sim"),
        ("O escondidinho leva creme de leite. Você tem forno que funcione bem?", "sim"),
        ("A receita rende 6 porções, tudo bem?", "sim"),
        ("No escondidinho vai creme de leite. Você compra de caixinha?", "isso"),
        ("Posso procurar o preço das compras do escondidinho para você?", "pode sim"),
        ("O que mais você precisa?", "vou comprar frango amanhã"),
    ],
)
def test_a_yes_to_something_else_is_not_a_yes_to_the_dish(table, asked, said):
    table.escondidinho()
    table.kitchen_is_ready()
    table.asks(asked)
    table.says(said)
    table.asks("Falta o creme de leite do escondidinho. Quanto você paga na caixinha?")
    refused_without_the_early_yes(table)


def test_a_yes_to_the_costs_of_the_kitchen_is_not_a_yes_to_the_dish(table):
    table.escondidinho()
    table.kitchen_is_ready()
    pays_for_packs(table, 10, 50)
    table.asks("Falta o creme de leite do escondidinho. Quanto você paga na caixinha?")
    refused_without_the_early_yes(table)


@pytest.mark.parametrize("asked", ["Quer colocar o escondidinho no cardápio?", "O escondidinho sai por pouco. Quer fazer?"])
def test_a_short_yes_to_the_offer_is_one(table, asked):
    table.escondidinho()
    table.kitchen_is_ready()
    table.asks(asked)
    table.says("quero sim!")
    table.asks("Falta o creme de leite do escondidinho. Quanto você paga na caixinha?")
    reader = read_by(table)
    gives_the_price(table, CLOSES)
    assert table.agent.dish_decide("s1", DISH, "accept", CLOSES)["situacao"] == "aceito"
    assert reader.asked[0].talk


# ------------------------------------------------------------- two dishes with the same meat, as in scenario 09

RICE = "arroz com frango. Leva 2,4 kg de peito de frango, 1 kg de arroz branco e 1 cebola. Rende 8 porções, leva 50 minutos e uso 2 bocas"
STEW = "frango ensopado com batata: 1,2 kg de peito de frango, 1 kg de batata. Rende 8 porções, 60 minutos, 1 boca do fogão"


def registers_the_rice(table, **changes) -> None:
    recipe = {
        "name": "Arroz com frango",
        "portions": 8,
        "minutes": 50,
        "burners": 2,
        "own_recipe_quote": "arroz com frango. Leva 2,4 kg de peito de frango",
        "steps": "Refogue o frango e cozinhe com o arroz.",
        "ingredients": [
            {"name": "peito de frango", "quantity": "2.4", "unit": "kg"},
            {"name": "arroz branco", "quantity": 1, "unit": "kg"},
            {"name": "cebola", "quantity": 1, "unit": "un"},
        ],
    }
    table.agent.recipe_register("s1", **recipe | changes)


@pytest.fixture
def rice_and_stew(table):
    table.says(f"Quero vender dois pratos meus. {STEW}. E {RICE}.")
    table.agent.recipe_register(
        "s1",
        name="Frango ensopado com batata",
        portions=8,
        minutes=60,
        burners=1,
        own_recipe_quote="frango ensopado com batata: 1,2 kg de peito de frango",
        steps="Cozinhe tudo.",
        ingredients=[
            {"name": "peito de frango", "quantity": "1.2", "unit": "kg"},
            {"name": "batata", "quantity": 1, "unit": "kg"},
        ],
    )
    registers_the_rice(table)
    table.kitchen_is_ready()
    return table


def talk_after_the_price(table) -> list:
    """What the reader hears of the talk when she gives the price of the chicken and closes the subject."""
    reader = read_by(table, verifier.UNSURE)
    closes = "Então eu compro mais uma bandeja e fica tudo certo"
    table.asks("Para o arroz com frango falta peito de frango. Quanto custa no mercado, e em que tamanho vem?")
    table.says(f"O peito de frango custa 14,90 a bandeja de 1 kg. {closes}. Obrigada, moça!")
    offer = {"ingredient": "peito de frango", "pack_quantity": 1, "pack_unit": "kg", "price": "14,90", "source": "maria"}
    table.agent.purchase_quote("s1", [{**offer, "quote": "O peito de frango custa 14,90 a bandeja de 1 kg"}])
    with pytest.raises(SaborError):
        table.agent.dish_decide("s1", "arroz-com-frango", "accept", closes)
    return [said for question in reader.asked for _, said in question.talk]


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ("Quer colocar o frango ensopado no cardápio?", "quero sim!"),
        ("Quer colocar o frango ensopado no cardápio?", "sim"),
        ("Quer colocar o frango ensopado com batata no cardápio?", "Pode colocar o frango ensopado no cardápio, aceito"),
        ("Quer colocar o frango ensopado no cardápio?", "pode colocar o frango no cardápio, aceito"),
        ("Qual dos dois a gente acerta primeiro?", "vamos fazer o frango ensopado"),
        ("Qual dos dois vai para o cardápio?", "pode colocar o frango no cardápio, aceito"),
        ("Quer colocar uma lasanha no cardápio também?", "quero sim!"),
        ("O arroz com frango está quase. Quer colocar uma lasanha no cardápio também?", "quero sim!"),
        ("Posso fazer a troca da cebola pelo alho no arroz com frango?", "pode sim"),
        ("Posso colocar o gás e a embalagem na conta do arroz com frango?", "pode"),
        ("Vamos fazer as perguntas da cozinha para o arroz com frango?", "vamos"),
        ("Vamos ver o preço do arroz com frango?", "vamos"),
        ("Vamos comprar o arroz?", "vamos"),
        ("O que você acha?", "pode colocar o frango assado no cardápio, aceito"),
        ("Posso anotar o arroz a R$ 6,00?", "pode sim"),
        ("O arroz é o de 1 kg por R$ 6,00. Posso fechar o arroz?", "pode fechar"),
        ("Posso anotar as 8 porções do arroz com frango?", "pode sim"),
        ("Posso anotar a receita do arroz com frango?", "pode sim"),
        ("Quer vender o arroz com frango a R$ 20,00?", "quero"),
        ("Posso colocar o arroz na lista de compras?", "pode sim"),
        ("Posso fazer a lista de compras do arroz com frango?", "pode sim"),
        ("Quer colocar o segundo prato no cardápio?", "quero sim!"),
        ("O arroz com frango está quase. Quer colocar o segundo prato no cardápio?", "quero sim!"),
        ("O arroz com frango leva sal e alho. Posso incluir?", "pode"),
        ("Quer fazer arroz também?", "quero"),
    ],
)
def test_a_yes_to_the_other_dish_or_to_a_step_is_not_a_yes_to_this_one(rice_and_stew, asked, said):
    rice_and_stew.asks(asked)
    rice_and_stew.says(said)
    assert talk_after_the_price(rice_and_stew) == []


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ("Quer colocar o arroz com frango no cardápio?", "quero sim!"),
        ("Posso fechar o arroz com frango para sábado?", "Pode fechar sim, moça!"),
        ("Vamos de arroz com frango?", "vamos sim!"),
        ("Que tal o arroz com frango no cardápio?", "quero sim!"),
        ("O arroz com frango rende 8 porções. Quer colocar esse no cardápio?", "quero sim!"),
        ("O que você acha?", "Pode colocar o arroz com frango no cardápio, aceito"),
        ("Você quer colocar o arroz com frango no cardápio desta semana?", "quero sim!"),
        ("O segundo prato é o arroz com frango. Quer colocar esse no cardápio também?", "quero sim!"),
        ("Você quer fazer o arroz com frango com essa compra?", "Quero sim, moça"),
        ("Você quer fazer o arroz com frango para vender?", "Quero sim, moça!"),
    ],
)
def test_a_yes_to_this_dish_is_one_even_with_another_that_shares_the_meat(rice_and_stew, asked, said):
    rice_and_stew.asks(asked)
    rice_and_stew.says(said)
    assert talk_after_the_price(rice_and_stew)[0] == said


def test_the_message_that_brings_her_recipe_may_also_bring_her_yes(table):
    """ "O segundo é arroz com frango. Leva [...]. Pode colocar esse no cardápio também, aceito.": that yes was lost."""
    table.kitchen_is_ready()
    table.asks("Agora me conta o segundo prato.")
    said = f"O segundo é {RICE}. Pode colocar esse no cardápio também, aceito."
    table.says(said)
    registers_the_rice(table)
    assert talk_after_the_price(table)[0] == said


def test_a_name_with_only_short_words_is_not_named_by_every_question():
    heard = proof.Heard("s1", 0, "quero sim", "quero sim", "Quer fazer outro prato?")
    assert not proof.took_it(heard, "Pão de mel", [], [])


def test_wanting_to_sell_her_recipe_is_not_yet_a_yes(table):
    table.kitchen_is_ready()
    table.says(f"Quero vender {RICE}. Será que compensa?")
    registers_the_rice(table)
    assert talk_after_the_price(table) == []


def test_a_dish_whose_name_is_inside_another_one_can_be_named(table):
    table.kitchen_is_ready()
    table.says(f"Quero vender {RICE}. E também arroz com frango e cebola, com a mesma receita.")
    registers_the_rice(table)
    registers_the_rice(table, name="Arroz com frango e cebola")
    table.asks("Quer colocar o arroz com frango no cardápio?")
    table.says("quero sim!")
    assert talk_after_the_price(table)[0] == "quero sim!"


def test_the_reader_is_told_to_check_what_the_early_yes_was_for():
    """The rules only filter. Told as a fact, every gap in them would become a wrong fact."""
    assert "Primeiro confira o sim antigo" in verifier.AFTER_A_YES and "desde que ela disse sim" not in verifier.AFTER_A_YES


def test_a_yes_in_the_message_that_changes_the_recipe_does_not_count(table):
    """Only a first registration comes from that message. Here the agent changed a dish she already knew."""
    table.kitchen_is_ready()
    table.says(f"Quero vender {RICE}. Pode colocar esse no cardápio, aceito.")
    registers_the_rice(table)
    registers_the_rice(table, batches=2)
    assert talk_after_the_price(table) == []


@pytest.mark.parametrize("old", [None, {"session": "s0", "messages": 1, "newest": ["", "oi"]}])
def test_a_mark_that_is_no_longer_useful_is_made_again(table, old):
    """The same recipe kept the old mark for ever, even from another conversation, and no later yes counted."""
    table.kitchen_is_ready()
    table.says(f"Quero vender {RICE}.")
    registers_the_rice(table)
    with table.store.change("test", {}) as state:
        state["dishes"]["arroz-com-frango"]["registered_in"] = old
    registers_the_rice(table)
    table.asks("Quer colocar o arroz com frango no cardápio?")
    table.says("quero sim!")
    assert talk_after_the_price(table)[0] == "quero sim!"


def test_the_mark_survives_a_block_added_to_the_message(table):
    evidence = table.evidence
    evidence.start_turn("s1", "oi, quero  vender bolo", [])
    mark = evidence.newest("s1")
    added = "oi, quero  vender bolo\n\n<estado_sabor_da_maria>x</estado_sabor_da_maria>"
    evidence.start_turn("s1", "sim", [{"role": "user", "content": added}, {"role": "assistant", "content": "Vamos?"}])
    assert evidence.since("s1", mark) == 1


# ------------------------------------------------------------- an example is not a price


def test_the_notice_after_a_flag_says_not_to_repeat_the_number():
    """ "R$ 4,50 was only an example" was flagged again, because it wrote the number again."""
    from .test_amount_guard import adapter

    assert "sem escrever o numero" in norm(adapter.RECALCULATE) and "exemplo" in adapter.RECALCULATE
