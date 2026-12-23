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
    packaging(accepted, "já comprei as 100 marmitas, foi 35 reais")
    assert accepted.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 4,50"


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
