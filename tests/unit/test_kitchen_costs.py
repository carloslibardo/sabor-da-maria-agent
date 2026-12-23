"""Packaging, gas and electricity: a second calculation beside the one of the challenge. Expected numbers were worked out by hand.

The dish costs 3.34 a portion and yields 6. Packaging: 35.00 / 100 = 0.35.
Gas: 40 min of burner x 2.0 kW + 20 min of oven x 2.1 kW = 2.0333 kWh; / 12.8 = 0.15885 kg; / 6 = 26.5 g; x 120.00 / 13 = 0.2444, so 0.25.
Electric oven: 20 min x 1500 W = 0.5 kWh; / 6 = 0.0833; x 190.00 / 200 = 0.0792, so 0.08.
"""

import pytest

from sabor.consultant import SaborError

DISH = "escondidinho-de-frango"
USE = {"dish_id": DISH, "burner_minutes": 40, "oven_minutes": 20}


def packaging(table, words="o pacote com 100 marmitas custa 35 reais", price=35, quantity=100, **more):
    table.says(words)
    return table.agent.kitchen_costs(
        "s1", prices=[{"kind": "embalagem", "name": "marmita", "price": price, "quantity": quantity, "quote": words, **more}]
    )


def gas(table, words="paguei 120 reais no botijão", price=120, **more):
    table.says(words)
    return table.agent.kitchen_costs("s1", prices=[{"kind": "gas", "price": price, "quote": words, **more}])


def energy(table, words="a conta de luz veio 190 reais e deu 200 kWh", price=190, quantity=200):
    table.says(words)
    item = {"kind": "energia", "price": price, "quote": words} | ({"quantity": quantity} if quantity else {})
    return table.agent.kitchen_costs("s1", prices=[item])


def oven(table, words="meu forno é a gás", fuel="gas"):
    table.says(words)
    return table.agent.kitchen_costs("s1", oven={"fuel": fuel, "quote": words}, use=USE)


def test_the_calculation_of_the_challenge_does_not_change(accepted):
    before = accepted.agent.price_scenarios("s1", DISH)
    packaging(accepted)
    gas(accepted)
    oven(accepted)
    after = accepted.agent.price_scenarios("s1", DISH)
    for same in ("custo_por_porcao", "de_onde_vem_o_custo", "preco_minimo"):
        assert after[same] == before[same]
    for old, new in zip(before["opcoes"], after["opcoes"], strict=True):
        assert {k: v for k, v in new.items() if k != "lucro_depois_dos_gastos_da_cozinha"} == old


def test_packaging_is_the_price_of_the_pack_over_its_units(accepted):
    dish = packaging(accepted)["pratos"][0]
    assert dish["contas"] == ["Marmita: R$ 35,00 ÷ 100 = R$ 0,35 por porção"]
    options = accepted.agent.price_scenarios("s1", DISH)["opcoes"]
    assert [(o["lucro_por_porcao"], o["lucro_depois_dos_gastos_da_cozinha"]) for o in options] == [
        ("R$ 4,67", "R$ 4,32"),
        ("R$ 6,47", "R$ 6,12"),
        ("R$ 8,27", "R$ 7,92"),
    ]


def test_gas_is_an_estimate_from_her_price_and_the_time_of_the_recipe(accepted):
    gas(accepted)
    account = oven(accepted)["pratos"][0]
    assert account["contas"] == [
        "Gás, estimativa: 40 min de fogo e 20 min de forno, uns 26 g por porção x R$ 9,23 o quilo = R$ 0,25 por porção"
    ]


def test_an_electric_oven_goes_to_the_electricity_bill(accepted):
    gas(accepted)
    energy(accepted)
    account = oven(accepted, "meu forno é elétrico", "eletrico")["pratos"][0]
    assert [line.split(":")[0] for line in account["contas"]] == ["Gás, estimativa", "Luz, estimativa"]
    assert "40 min de fogo, uns" in account["contas"][0]
    assert account["contas"][1].endswith("= R$ 0,08 por porção")


def test_appliances_count_by_their_average_power(accepted):
    energy(accepted, "pago 0,95 por kWh na luz", "0,95", None)
    accepted.says("e o forno é a gás")
    used = accepted.agent.kitchen_costs(
        "s1",
        oven={"fuel": "gas", "quote": "o forno é a gás"},
        use=USE | {"appliances": [{"name": "liquidificador", "minutes": 12}]},
    )
    assert used["pratos"][0]["contas"] == ["Luz, estimativa: uns 0,01 kWh por porção x R$ 0,95 = R$ 0,01 por porção"]


def test_the_note_names_only_what_is_still_missing(accepted):
    accepted.says("vou de 10,90")
    assert "gás, embalagem" in accepted.agent.price_choose("s1", DISH, "10,90", "vou de 10,90")["aviso"]
    packaging(accepted)
    note = accepted.agent.price_scenarios("s1", DISH)["diga_sempre"][1]
    assert note == "O lucro depois dos gastos da cozinha já desconta embalagem. Ainda não paga gás, luz nem o seu trabalho."
    gas(accepted)
    oven(accepted)
    note = accepted.agent.price_scenarios("s1", DISH)["diga_sempre"][1]
    assert note == "O lucro depois dos gastos da cozinha já desconta embalagem e gás. Ainda não paga luz nem o seu trabalho."


def test_a_saved_price_shows_both_profits_and_the_price_that_pays_everything(accepted):
    accepted.says("vou de 10,90")
    accepted.agent.price_choose("s1", DISH, "10,90", "vou de 10,90")
    packaging(accepted)
    chosen = accepted.agent.menu_summary()["aceitos"][0]["preco_escolhido"]
    assert (chosen["lucro_por_porcao"], chosen["lucro_depois_dos_gastos_da_cozinha"]) == ("R$ 6,47", "R$ 6,12")
    # (3.34 + 0.35) / 0.90 = 4.10
    assert accepted.agent.price_scenarios("s1", DISH)["gastos_da_cozinha"]["preco_que_paga_tudo_isso"] == "R$ 4,10"


def test_what_she_did_not_tell_is_missing_and_never_guessed(accepted):
    accepted.agent.kitchen_costs("s1", use=USE)
    result = accepted.agent.price_scenarios("s1", DISH)
    assert "gastos_da_cozinha" not in result
    assert "lucro_depois_dos_gastos_da_cozinha" not in result["opcoes"][0]
    missing = gas(accepted)["pratos"][0]
    assert missing["contas"] == []
    assert "O seu forno é a gás ou elétrico?" in missing["falta_saber"]


@pytest.mark.parametrize(
    ("words", "item", "why"),
    [
        ("o pacote de marmita é barato", {"kind": "embalagem", "price": 35, "quantity": 100}, "não disse R"),
        ("a marmita custa 35 reais", {"kind": "embalagem", "price": 35, "quantity": 100}, "não disse o número 100"),
        ("a marmita custa 35 reais", {"kind": "embalagem", "price": 35}, "unidades no pacote"),
        ("o frango custou 35 reais e veio 100", {"kind": "embalagem", "price": 35, "quantity": 100}, "não falam de embalagem"),
        ("o frango custou 120 reais", {"kind": "gas", "price": 120}, "não falam de gás"),
        ("a marmita custa 35 e o gás eu não sei", {"kind": "gas", "price": 120}, "não disse R"),
        ("gastei 12 reais de gás", {"kind": "gas", "price": 12}, "fora do comum"),
        ("a conta de luz veio 190 reais", {"kind": "energia", "price": 190}, "fora do comum"),
        ("o aluguel é 900 reais", {"kind": "aluguel", "price": 900}, "não conheço o gasto"),
    ],
)
def test_a_price_needs_her_words(accepted, words, item, why):
    accepted.says(words)
    before = accepted.store.read()
    with pytest.raises(SaborError, match=why):
        accepted.agent.kitchen_costs("s1", prices=[item | {"quote": words}])
    assert accepted.store.read() == before


@pytest.mark.parametrize("words", ["35 reais, vem 100", "35 o cento"])
def test_a_short_answer_counts_when_the_question_was_about_it(accepted, words):
    accepted.asks("Quanto você paga no pacote de embalagem, e quantas vêm?")
    assert packaging(accepted, words)["ja_sei"] == ["marmita R$ 35,00 com 100"]


@pytest.mark.parametrize(
    ("words", "fuel"),
    [("meu forno é elétrico", "gas"), ("meu forno é a gás", "eletrico"), ("meu forno é bom", "gas"), ("não é a gás não", "gas")],
)
def test_the_kind_of_oven_needs_her_words(accepted, words, fuel):
    accepted.says(words)
    with pytest.raises(SaborError):
        accepted.agent.kitchen_costs("s1", oven={"fuel": fuel, "quote": words})


@pytest.mark.parametrize(
    ("use", "why"),
    [
        ({"burner_minutes": 121}, "não cabem"),
        ({"burner_minutes": 10, "oven_minutes": 61}, "passam dos 60"),
        ({"burner_minutes": 10, "appliances": [{"name": "liquidificador", "minutes": 90}]}, "passa do tempo"),
        ({"burner_minutes": 10, "appliances": [{"name": "máquina de lavar", "minutes": 5}]}, "não sei quanto gasta"),
    ],
)
def test_the_use_cannot_pass_the_recipe(accepted, use, why):
    with pytest.raises(SaborError, match=why):
        accepted.agent.kitchen_costs("s1", use={"dish_id": DISH} | use)


def test_packaging_she_still_has_to_buy_comes_out_of_the_budget(accepted):
    """4.50 of cream and 35.00 of packaging."""
    assert packaging(accepted, she_buys=True)["orcamento"]["comprometido"] == "R$ 39,50"
    summary = accepted.agent.menu_summary()
    assert {"item": "marmita", "embalagens": 1, "total": "R$ 35,00", "para": "todos os pratos"} in summary["lista_de_compras"]
    packaging(accepted, "já comprei as 100 marmitas, foi 35 reais", she_buys=False)
    summary = accepted.agent.menu_summary()
    assert summary["orcamento"]["comprometido"] == "R$ 39,50"  # bought is not given back
    assert "marmita" not in [row["item"] for row in summary["lista_de_compras"]]


def test_packaging_that_does_not_fit_the_budget_is_refused(accepted):
    with pytest.raises(SaborError, match=r"passam R\$ 14,50 dos R\$ 80,00"):
        packaging(accepted, "o pacote com 300 marmitas é 90 reais", 90, 300, she_buys=True)
    assert accepted.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 4,50"


def test_packs_follow_the_portions_on_the_menu(accepted):
    """Five in a pack and six portions: two packs."""
    assert (
        packaging(accepted, "o pacote com 5 marmitas é 4 reais", 4, 5, she_buys=True)["orcamento"]["comprometido"] == "R$ 12,50"
    )


def test_a_dish_that_needs_one_more_pack_must_fit_the_budget(ready):
    """One pack of six is 40.00. The dish has six portions, so another six would take a second pack: 80.00 plus the cream."""
    packaging(ready, "o pacote com 6 marmitas é 40 reais", 40, 6, she_buys=True)
    ready.accepts()
    ready.escondidinho(name="Escondidinho da festa")
    with pytest.raises(SaborError):
        ready.accepts("escondidinho-da-festa")
    assert "passa_do_orcamento" in [p["tipo"] for p in ready.agent.dish_check("s1", "escondidinho-da-festa")["pendencias"]]


def test_another_conversation_remembers_what_she_told(accepted):
    packaging(accepted)
    gas(accepted)
    oven(accepted)
    accepted.new_session()
    context = accepted.agent.context()
    assert "marmita R$ 35,00 com 100; botijão de 13 kg R$ 120,00; forno a gás" in context


def test_the_times_survive_the_same_recipe_and_not_a_longer_one(ready):
    ready.agent.kitchen_costs("s1", use=USE)
    ready.escondidinho()
    assert ready.store.read()["dishes"][DISH]["cooking"]["burner_minutes"] == 40
    ready.escondidinho(minutes=90)
    assert "cooking" not in ready.store.read()["dishes"][DISH]


def test_a_state_saved_before_this_feature_still_opens(accepted):
    path = accepted.store.root / "state.json"
    path.write_text(path.read_text().replace('"kitchen_costs"', '"old"'))
    assert accepted.agent.menu_summary()["ok"]


def test_an_empty_call_is_refused(accepted):
    with pytest.raises(SaborError, match="nada para guardar"):
        accepted.agent.kitchen_costs("s1")


def test_a_price_that_pays_the_ingredients_and_not_the_kitchen_is_warned(accepted):
    """3.80 leaves 3.42 - 3.34 = 0.08, and the packaging is 0.35. The price that pays for both is 3.69 / 0.90 = 4.10."""
    accepted.says("vou de 3,80")
    assert accepted.agent.price_choose("s1", DISH, "3,80", "vou de 3,80")["ok"]
    assert accepted.agent.menu_summary()["alertas"] == []
    warning = packaging(accepted)["alertas"]
    assert len(warning) == 1 and "o lucro de R$ 0,08 não paga os R$ 0,35" in warning[0] and "R$ 4,10" in warning[0]


def test_a_price_that_pays_everything_is_not_warned(accepted):
    accepted.says("vou de 10,90")
    accepted.agent.price_choose("s1", DISH, "10,90", "vou de 10,90")
    assert packaging(accepted)["alertas"] == []


def test_the_packs_of_a_cooked_dish_stay_paid_after_it_leaves_the_menu(accepted):
    packaging(accepted, "o pacote com 5 marmitas é 4 reais", 4, 5, she_buys=True)
    accepted.says("fiz ontem, rendeu 6 porções")
    accepted.agent.dish_feedback("s1", DISH, "rendeu 6 porções", portions=6)
    before = accepted.agent.menu_summary()["orcamento"]["comprometido"]
    accepted.says("não quero mais vender o escondidinho")
    accepted.agent.dish_decide("s1", DISH, "withdraw", "não quero mais vender o escondidinho")
    assert accepted.agent.menu_summary()["orcamento"]["comprometido"] == before == "R$ 12,50"


QUESTION = {
    "embalagem": "Quanto você paga no pacote de embalagem, e quantas vêm?",
    "gas": "Quanto você pagou no último botijão de gás?",
    "energia": "Na conta de luz, qual foi o valor e quantos kWh deu?",
    "both": "Quanto você pagou no último botijão de gás? E na conta de luz, qual foi o valor e quantos kWh deu?",
}
ONE_BREATH = "o pacote com 50 marmitas foi R$ 35,00 e o botijão R$ 120,00, a luz eu não sei"
TWO_PRICES = "o pacote com 100 marmitas foi 35 reais e o botijão foi 120"


@pytest.mark.parametrize(
    ("asked", "words", "item"),
    [
        # a doubt about another cost is not a doubt about this one
        ("both", "o botijão foi 120 reais, e a luz eu não sei", {"kind": "gas", "price": 120}),
        ("", ONE_BREATH, {"kind": "gas", "price": 120}),
        ("", ONE_BREATH, {"kind": "embalagem", "price": 35, "quantity": 50}),
        ("", "não sei a luz, mas o botijão foi 120", {"kind": "gas", "price": 120}),
        ("", TWO_PRICES, {"kind": "gas", "price": 120}),
        ("", TWO_PRICES, {"kind": "embalagem", "price": 35, "quantity": 100}),
        # the price before the name
        ("", "paguei 120 no botijão e 35 no pacote de 100 marmitas", {"kind": "gas", "price": 120}),
        ("", "paguei 120 no botijão e 35 no pacote de 100 marmitas", {"kind": "embalagem", "price": 35, "quantity": 100}),
        ("", "paguei cento e vinte reais no botijão", {"kind": "gas", "price": 120}),
        ("", "o frango foi 60 reais e o botijão 120", {"kind": "gas", "price": 120}),
        ("", "a conta veio 190 reais e deu 200 kWh", {"kind": "energia", "price": 190, "quantity": 200}),
        ("both", "120 o botijão e a luz veio 190 com 200 kWh", {"kind": "energia", "price": 190, "quantity": 200}),
        ("gas", "120", {"kind": "gas", "price": 120}),
        ("gas", "foi 120, tá caro né?", {"kind": "gas", "price": 120}),
        ("O botijão foi R$ 120,00?", "sim", {"kind": "gas", "price": 120}),
        # cents and the price of one unit
        ("", "pago 95 centavos por kWh", {"kind": "energia", "price": 0.95}),
        ("", "cada marmita sai 70 centavos", {"kind": "embalagem", "price": 0.70, "quantity": 1}),
        ("", "cada marmita custa R$ 0,70", {"kind": "embalagem", "price": 0.70, "quantity": 1}),
        ("", "cada marmita sai setenta centavos", {"kind": "embalagem", "price": 0.70, "quantity": 1}),
        # other names, and a description that is not a denial
        ("", "a caixinha com 50 custa 30 reais", {"kind": "embalagem", "price": 30, "quantity": 50}),
        ("", "o saquinho com 50 custa 30 reais", {"kind": "embalagem", "price": 30, "quantity": 50}),
        ("", "os sacos de papel, 50 por 30 reais", {"kind": "embalagem", "price": 30, "quantity": 50}),
        ("", "as caixas com 50 custam 30 reais", {"kind": "embalagem", "price": 30, "quantity": 50}),
        ("", "a marmita sem tampa com 100 custa 35 reais", {"kind": "embalagem", "price": 35, "quantity": 100}),
        ("embalagem", "o pacote foi 35 e vem cem", {"kind": "embalagem", "price": 35, "quantity": 100}),
    ],
)
def test_a_price_is_read_from_what_she_said_of_that_cost(accepted, asked, words, item):
    accepted.asks(QUESTION.get(asked, asked))
    accepted.says(words)
    assert accepted.agent.kitchen_costs("s1", prices=[item | {"quote": words}])["ok"]


@pytest.mark.parametrize(
    ("asked", "words", "item"),
    [
        ("", "o botijão custa 120?", {"kind": "gas", "price": 120}),
        ("gas", "custa 120?", {"kind": "gas", "price": 120}),
        ("", "se o botijão custasse 120 reais?", {"kind": "gas", "price": 120}),
        ("", "se o botijão for 120 reais eu troco", {"kind": "gas", "price": 120}),
        ("", "a vizinha paga 90 no botijão", {"kind": "gas", "price": 90}),
        ("", "o frango foi 60 reais e o botijão 120", {"kind": "gas", "price": 60}),
        ("gas", "o frango foi 120 reais", {"kind": "gas", "price": 120}),
        ("", TWO_PRICES, {"kind": "gas", "price": 100}),
        ("", TWO_PRICES, {"kind": "embalagem", "price": 120, "quantity": 100}),
        ("", TWO_PRICES, {"kind": "embalagem", "price": 35, "quantity": 120}),
        ("", TWO_PRICES, {"kind": "embalagem", "price": 100, "quantity": 35}),
        ("", "paguei 120 no botijão e 35 no pacote de 100 marmitas", {"kind": "embalagem", "price": 120, "quantity": 100}),
        ("", "paguei 90 no botijão e 60 na conta de luz", {"kind": "gas", "price": 60}),
        ("gas", "não sei direito, uns 120", {"kind": "gas", "price": 120}),
        ("", "acho que foi 120 o botijão, não sei", {"kind": "gas", "price": 120}),
        ("", "o botijão era 120 e agora não sei", {"kind": "gas", "price": 120}),
        ("", "a caixinha de creme de leite custa 4 reais, comprei 50", {"kind": "embalagem", "price": 4, "quantity": 50}),
        ("O botijão foi R$ 120,00? E a luz, R$ 90,00?", "sim", {"kind": "gas", "price": 90}),
    ],
)
def test_a_question_a_guess_or_another_price_is_not_what_she_pays(accepted, asked, words, item):
    accepted.asks(QUESTION.get(asked, asked))
    accepted.says(words)
    before = accepted.store.read()
    with pytest.raises(SaborError):
        accepted.agent.kitchen_costs("s1", prices=[item | {"quote": words}])
    assert accepted.store.read() == before


@pytest.mark.parametrize(
    ("words", "price", "size", "saved"),
    [
        ("o botijão de 8 kg foi 90 reais", 90, None, "botijão de 8 kg R$ 90,00"),
        ("o botijão de 5 quilos foi 60 reais", 60, None, "botijão de 5 kg R$ 60,00"),
        ("o P45 de gás foi 450 reais", 450, None, "botijão de 45 kg R$ 450,00"),
        ("o botijão foi 120 reais", 120, None, "botijão de 13 kg R$ 120,00"),
        ("o botijão foi 120 reais", 120, 13, "botijão de 13 kg R$ 120,00"),
        ("o botijão de 8 kg foi 90 reais", 90, 13, None),
        ("o botijão foi 120 reais", 120, 8, None),
        ("o botijão de 8 kg ou o de 13 kg de gás foi 120 reais", 120, None, None),
    ],
)
def test_the_size_of_the_cylinder_is_the_one_she_said(accepted, words, price, size, saved):
    more = {"quantity": size} if size else {}
    if saved:
        assert gas(accepted, words, price, **more)["ja_sei"] == [saved]
    else:
        with pytest.raises(SaborError):
            gas(accepted, words, price, **more)


OVEN = "O seu forno é a gás ou elétrico?"


@pytest.mark.parametrize(
    ("asked", "words", "fuel"),
    [
        (OVEN, "é a gás", "gas"),
        (OVEN, "gás", "gas"),
        (OVEN, "elétrico", "eletrico"),
        (OVEN, "a gás não, elétrico", "eletrico"),
        (OVEN, "ligo na tomada", "eletrico"),
        (OVEN, "a gás, e a conta de luz veio 190", "gas"),
        ("O seu forno é a gás?", "não, é elétrico", "eletrico"),
        ("O seu forno é a gás?", "sim", "gas"),
        ("O seu forno é a gás?", "é sim", "gas"),
        ("", "o fogão é a gás e o forno é elétrico", "eletrico"),
        ("", "o fogão é elétrico e o forno é a gás", "gas"),
        ("", "tenho forno, é elétrico", "eletrico"),
        ("", "uso forno a gás", "gas"),
        ("", "é a gás o meu forno", "gas"),
        ("", "não é elétrico, meu forno é a gás", "gas"),
        ("", "não tenho forno elétrico, meu forno é a gás", "gas"),
    ],
)
def test_the_oven_is_the_one_she_described(accepted, asked, words, fuel):
    other = "eletrico" if fuel == "gas" else "gas"
    accepted.asks(asked)
    accepted.says(words)
    with pytest.raises(SaborError):
        accepted.agent.kitchen_costs("s1", oven={"fuel": other, "quote": words})
    assert accepted.agent.kitchen_costs("s1", oven={"fuel": fuel, "quote": words})["ok"]


@pytest.mark.parametrize(
    ("asked", "words"),
    [
        (OVEN, "não sei"),
        (OVEN, "sim"),
        (OVEN, "não tenho forno"),
        (OVEN, "quanto eu vou lucrar?"),
        (OVEN, "o gás está cheio"),
        (OVEN, "acho que é elétrico"),
        (OVEN, "o da minha irmã é elétrico"),
        ("O seu forno é a gás?", "não"),
        ("O seu forno é a gás?", "sim, mas não sei direito"),
        ("Você tem forno? O fogão é a gás?", "sim, tenho os dois aqui em casa"),
        ("", "meu fogão é a gás"),
        ("", "o gás está cheio"),
        ("", "a conta de luz veio 190"),
        ("", "será que o meu forno é elétrico?"),
        ("", "quero comprar um forno elétrico"),
        ("", "tenho um forno a gás e um forno elétrico"),
    ],
)
@pytest.mark.parametrize("fuel", ["gas", "eletrico"])
def test_the_oven_is_never_taken_from_something_else(accepted, asked, words, fuel):
    accepted.asks(asked)
    accepted.says(words)
    with pytest.raises(SaborError):
        accepted.agent.kitchen_costs("s1", oven={"fuel": fuel, "quote": words})


def committed(table):
    return table.agent.menu_summary()["orcamento"]["comprometido"]


def test_what_she_bought_stays_spent_and_a_second_pack_is_refused(accepted):
    """4.50 of cream and 70.00 of packaging: 74.50. Another 70.00 does not fit."""
    packaging(accepted, "vou comprar o pacote com 100 marmitas, 70 reais", 70, she_buys=True)
    packaging(accepted, "comprei as 100 marmitas hoje, foi 70 reais", 70, she_buys=False)
    assert committed(accepted) == "R$ 74,50"
    words = "vou comprar 50 sacolas, 70 reais"
    accepted.says(words)
    bags = {"kind": "embalagem", "name": "sacola", "price": 70, "quantity": 50, "she_buys": True, "quote": words}
    with pytest.raises(SaborError, match="passam"):
        accepted.agent.kitchen_costs("s1", prices=[bags])


def test_a_corrected_price_keeps_the_money_reserved(accepted):
    packaging(accepted, "vou comprar o pacote com 100 marmitas, 70 reais", 70, she_buys=True)
    packaging(accepted, "errei, o pacote com 100 marmitas é 72 reais", 72)
    assert committed(accepted) == "R$ 76,50"


def test_the_money_comes_back_when_she_already_had_it(accepted):
    packaging(accepted, "vou comprar o pacote com 100 marmitas, 35 reais", she_buys=True)
    packaging(accepted, "não comprei, já tinha 100 marmitas aqui, paguei 35 reais", she_buys=False)
    assert committed(accepted) == "R$ 4,50"


def test_what_she_had_before_never_touches_the_budget(accepted):
    packaging(accepted, "já tenho, o pacote com 100 marmitas foi 35 reais", she_buys=False)
    assert committed(accepted) == "R$ 4,50"


def test_more_portions_than_the_paid_packs_ask_for_another_one(accepted):
    """Six portions and packs of six: one is paid. The dish came out with nine portions, so it takes a second one."""
    packaging(accepted, "vou comprar o pacote com 6 marmitas, 10 reais", 10, 6, she_buys=True)
    packaging(accepted, "comprei as 6 marmitas, foi 10 reais", 10, 6, she_buys=False)
    accepted.says("fiz ontem, rendeu 9 porções")
    accepted.agent.dish_feedback("s1", DISH, "rendeu 9 porções", portions=9)
    rows = {row["item"]: row for row in accepted.agent.menu_summary()["lista_de_compras"]}
    assert (rows["marmita"]["embalagens"], rows["marmita"]["total"]) == (1, "R$ 10,00")


def test_the_same_packaging_under_another_name_is_replaced_and_not_added(accepted):
    packaging(accepted)
    words = "o pacote com 100 marmitas foi 40 reais"
    accepted.says(words)
    lid = {"kind": "embalagem", "name": "marmita com tampa", "price": 40, "quantity": 100, "quote": words}
    result = accepted.agent.kitchen_costs("s1", prices=[lid])
    assert result["trocou"] == ["“marmita com tampa” entrou no lugar de “marmita”"]
    assert result["pratos"][0]["contas"] == ["Marmita com tampa: R$ 40,00 ÷ 100 = R$ 0,40 por porção"]


def test_a_bag_is_added_to_the_box(accepted):
    packaging(accepted)
    words = "e a sacola é 20 reais com 100"
    accepted.says(words)
    bag = {"kind": "embalagem", "name": "sacola", "price": 20, "quantity": 100, "quote": words}
    assert len(accepted.agent.kitchen_costs("s1", prices=[bag])["pratos"][0]["contas"]) == 2


def drops(table, words, name="marmita"):
    table.says(words)
    return table.agent.kitchen_costs("s1", remove=[{"name": name, "quote": words}])


def test_packaging_she_gave_up_leaves_the_account_and_the_budget(accepted):
    packaging(accepted, "vou comprar o pacote com 100 marmitas, 35 reais", she_buys=True)
    assert drops(accepted, "não vou mais comprar a marmita")["ja_sei"] == []
    assert committed(accepted) == "R$ 4,50"


def test_packaging_already_paid_leaves_the_account_and_stays_spent(accepted):
    packaging(accepted, "vou comprar o pacote com 100 marmitas, 35 reais", she_buys=True)
    packaging(accepted, "comprei as 100 marmitas, foi 35 reais", she_buys=False)
    dropped = drops(accepted, "não uso mais essa marmita")
    assert dropped["ja_sei"] == [] and dropped["pratos"][0]["contas"] == []
    assert committed(accepted) == "R$ 39,50"
    packaging(accepted, "comprei outro pacote com 100 marmitas, 20 reais", 20, she_buys=True)
    assert committed(accepted) == "R$ 59,50"


@pytest.mark.parametrize("words", ["uso muito a marmita", "a marmita é boa?", "não uso sacola"])
def test_packaging_only_leaves_by_her_words(accepted, words):
    packaging(accepted)
    with pytest.raises(SaborError, match="não disse que deixou"):
        drops(accepted, words)


def test_only_saved_packaging_can_leave(accepted):
    packaging(accepted)
    with pytest.raises(SaborError, match="não guardei a embalagem"):
        drops(accepted, "não uso mais sacola", "sacola")
