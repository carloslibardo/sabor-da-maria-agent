"""Packaging, gas and electricity: a second calculation beside the one of the challenge. Expected numbers were worked out by hand.

The dish costs 3.34 a portion and yields 6. Packaging: 35.00 / 100 = 0.35.
Gas: 40 min of burner x 2.0 kW + 20 min of oven x 2.1 kW = 2.0333 kWh; / 12.8 = 0.15885 kg; / 6 = 26.5 g; x 120.00 / 13 = 0.2444, so 0.25.
Electric oven: 20 min x 1500 W = 0.5 kWh; / 6 = 0.0833; x 190.00 / 200 = 0.0792, so 0.08.
"""

import pytest

from sabor import confirm, verifier
from sabor.consultant import SaborError

from .test_proof import second_dish
from .test_verifier import read_by

DISH = "escondidinho-de-frango"
USE = {"dish_id": DISH, "burner_minutes": 40, "oven_minutes": 20}


def confirms(table, answer="sim", **call):
    """The whole flow: the first call writes the question, the agent sends it, she answers, and the same call saves."""
    first = table.agent.kitchen_costs("s1", **call)
    assert first["guardado"] is False
    table.asks(first["pergunte_assim"])
    table.says(answer)
    result = table.agent.kitchen_costs("s1", **call, confirmed=True)
    assert result["guardado"]
    return result


def pack(price=35, quantity=100, status="had", name="marmita", **more):
    return {"kind": "embalagem", "name": name, "price": price, "quantity": quantity, **more} | (
        {"status": status} if status else {}
    )


def packaging(table, words="o pacote com 100 marmitas custa 35 reais", price=35, quantity=100, status="had", **more):
    table.says(words)
    return confirms(table, prices=[pack(price, quantity, status, **more)])


def gas(table, words="paguei 120 reais no botijão", price=120, **more):
    table.says(words)
    return confirms(table, prices=[{"kind": "gas", "price": price, **more}])


def energy(table, words="a conta de luz veio 190 reais e deu 200 kWh", price=190, quantity=200):
    table.says(words)
    return confirms(table, prices=[{"kind": "energia", "price": price} | ({"quantity": quantity} if quantity else {})])


def oven(table, fuel="gas"):
    return confirms(table, oven=fuel, use=USE)


def committed(table):
    return table.agent.menu_summary()["orcamento"]["comprometido"]


def test_the_calculation_of_the_challenge_does_not_change(accepted):
    before = accepted.agent.price_scenarios("s1", DISH)
    packaging(accepted)
    gas(accepted)
    oven(accepted)
    after = accepted.agent.price_scenarios("s1", DISH)
    for same in ("custo_por_porcao", "de_onde_vem_o_custo", "preco_minimo"):
        assert after[same] == before[same]
    for old, new in zip(before["opcoes"], after["opcoes"], strict=True):
        added = {"lucro_depois_dos_gastos_da_cozinha", "lucro_da_leva_depois_dos_gastos"}
        assert new.keys() - old.keys() == added
        assert {k: v for k, v in new.items() if k not in added} == old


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
    account = oven(accepted, "eletrico")["pratos"][0]
    assert [line.split(":")[0] for line in account["contas"]] == ["Gás, estimativa", "Luz, estimativa"]
    assert "40 min de fogo, uns" in account["contas"][0]
    assert account["contas"][1].endswith("= R$ 0,08 por porção")


def test_appliances_count_by_their_average_power(accepted):
    energy(accepted, "pago 0,95 por kWh na luz", "0,95", None)
    used = confirms(accepted, oven="gas", use=USE | {"appliances": [{"name": "liquidificador", "minutes": 12}]})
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


def test_the_profit_of_the_whole_batch_comes_with_the_one_of_a_portion(accepted):
    """In a real conversation the agent multiplied by itself, and the amount had no source."""
    accepted.says("vou de 10,90")
    accepted.agent.price_choose("s1", DISH, "10,90", "vou de 10,90")
    whole = "lucro_da_leva_depois_dos_gastos"
    # (6.47 - 0.35) x 6 = 36.72
    assert packaging(accepted)["pratos"][0]["preco_escolhido"][whole] == "R$ 36,72 em 6 porções"
    assert accepted.agent.menu_summary()["aceitos"][0]["preco_escolhido"][whole] == "R$ 36,72 em 6 porções"
    assert accepted.agent.price_scenarios("s1", DISH)["opcoes"][1][whole] == "R$ 36,72 em 6 porções"
    # (4.67 - 0.35 - 0.25) x 6 = 24.42, now with the gas in
    gas(accepted)
    oven(accepted)
    assert accepted.agent.price_scenarios("s1", DISH)["opcoes"][0][whole] == "R$ 24,42 em 6 porções"


def test_what_she_did_not_tell_is_missing_and_never_guessed(accepted):
    accepted.agent.kitchen_costs("s1", use=USE)
    result = accepted.agent.price_scenarios("s1", DISH)
    assert "gastos_da_cozinha" not in result
    assert "lucro_depois_dos_gastos_da_cozinha" not in result["opcoes"][0]
    missing = gas(accepted)["pratos"][0]
    assert missing["contas"] == []
    assert "O seu forno é a gás ou elétrico?" in missing["falta_saber"]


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
    assert packaging(accepted, status="to_buy")["orcamento"]["comprometido"] == "R$ 39,50"
    summary = accepted.agent.menu_summary()
    assert {"item": "marmita", "embalagens": 1, "total": "R$ 35,00", "para": "todos os pratos"} in summary["lista_de_compras"]
    packaging(accepted, "já comprei as 100 marmitas, foi 35 reais", status="bought")
    summary = accepted.agent.menu_summary()
    assert summary["orcamento"]["comprometido"] == "R$ 39,50"  # bought is not given back
    assert "marmita" not in [row["item"] for row in summary["lista_de_compras"]]


def test_packaging_that_does_not_fit_the_budget_is_refused(accepted):
    with pytest.raises(SaborError, match=r"passam R\$ 14,50 dos R\$ 80,00"):
        packaging(accepted, "o pacote com 300 marmitas é 90 reais", 90, 300, status="to_buy")
    assert accepted.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 4,50"


def test_packaging_waits_for_the_money_of_an_open_question(accepted):
    """4.50 is paid, 9.00 waits for her yes. A pack of 70 only fits when that money is forgotten, and one of 60 fits anyway."""
    cream = [{"ingredient": "creme de leite", "packs": 1}]
    accepted.says("comprei o creme de leite")
    accepted.agent.purchase_done("s1", True, "comprei o creme de leite", cream)
    accepted.says("comprei mais 2 caixinhas de creme de leite")
    with pytest.raises(SaborError):
        accepted.agent.purchase_done("s1", True, "comprei mais 2 caixinhas de creme de leite", [cream[0] | {"packs": 2}])
    with pytest.raises(SaborError) as refused:
        packaging(accepted, "o pacote com 200 marmitas é 70 reais", 70, 200, status="to_buy")
    assert "R$ 9,00" in str(refused.value) and "creme de leite" in refused.value.payload["como_resolver"]
    assert accepted.agent.menu_summary()["orcamento"]["comprometido"] == "R$ 4,50"
    assert (
        packaging(accepted, "o pacote com 150 marmitas é 60 reais", 60, 150, status="to_buy")["orcamento"]["comprometido"]
        == "R$ 64,50"
    )


def test_packs_follow_the_portions_on_the_menu(accepted):
    """Five in a pack and six portions: two packs."""
    assert (
        packaging(accepted, "o pacote com 5 marmitas é 4 reais", 4, 5, status="to_buy")["orcamento"]["comprometido"] == "R$ 12,50"
    )


def test_a_dish_that_needs_one_more_pack_must_fit_the_budget(ready):
    """One pack of six is 40.00. The dish has six portions, so another six would take a second pack: 80.00 plus the cream."""
    packaging(ready, "o pacote com 6 marmitas é 40 reais", 40, 6, status="to_buy")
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
    assert "marmita R$ 35,00 com 100; botijão de 13 kg R$ 120,00; forno: a gás" in context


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
    packaging(accepted, "o pacote com 5 marmitas é 4 reais", 4, 5, status="to_buy")
    accepted.says("fiz ontem, rendeu 6 porções")
    accepted.agent.dish_feedback("s1", DISH, "rendeu 6 porções", portions=6)
    before = accepted.agent.menu_summary()["orcamento"]["comprometido"]
    accepted.says("não quero mais vender o escondidinho")
    accepted.agent.dish_decide("s1", DISH, "withdraw", "não quero mais vender o escondidinho")
    assert accepted.agent.menu_summary()["orcamento"]["comprometido"] == before == "R$ 12,50"


# --------------------------------------------------------------------- nothing is saved before her yes


ALL = [pack(20, 50, "bought", packs=2), {"kind": "gas", "price": 120}, {"kind": "energia", "price": 190, "quantity": 200}]
HER_WORDS = "comprei 2 pacotes de 50 marmitas, 20 reais cada. O botijão foi 120 e a luz veio 190, com 200 kWh"


def test_the_question_shows_every_number_and_saves_nothing(accepted):
    accepted.says(HER_WORDS)
    before = accepted.store.read()
    first = accepted.agent.kitchen_costs("s1", prices=ALL, oven="gas")
    assert first["pergunte_assim"].splitlines() == [
        "Anotei assim:",
        "- marmita: pacote com 50 por R$ 20,00. Você comprou 2 com o dinheiro das compras: R$ 40,00",
        "- gás: botijão de 13 kg por R$ 120,00",
        "- luz: conta de R$ 190,00 com 200 kWh",
        "- forno: a gás",
        "- dos R$ 80,00 das compras, R$ 44,50 já têm destino e sobram R$ 35,50",
        "",
        "Está certo?",
    ]
    assert accepted.store.read() == before


def test_one_yes_saves_everything(accepted):
    accepted.says(HER_WORDS)
    saved = confirms(accepted, prices=ALL, oven="gas", use=USE)
    assert saved["guardado"] and saved["orcamento"]["comprometido"] == "R$ 44,50"
    assert saved["ja_sei"] == [
        "marmita R$ 20,00 com 50",
        "compra já paga c1: 2 x marmita com 50 a R$ 20,00, total R$ 40,00",
        "botijão de 13 kg R$ 120,00",
        "luz R$ 0,95 por kWh",
        "forno: a gás",
    ]


def test_confirmed_without_the_question_saves_nothing(accepted):
    """The model says that she confirmed, but the question was never sent, or had another number."""
    accepted.says(HER_WORDS)
    before = accepted.store.read()
    assert accepted.agent.kitchen_costs("s1", prices=ALL, confirmed=True)["guardado"] is False
    question = accepted.agent.kitchen_costs("s1", prices=ALL)["pergunte_assim"]
    for asked in ("Posso guardar?", question.replace("120,00", "12,00"), question.replace("R$ 40,00", "R$ 20,00")):
        accepted.asks(asked)
        accepted.says("sim")
        assert accepted.agent.kitchen_costs("s1", prices=ALL, confirmed=True)["guardado"] is False
    assert accepted.store.read() == before


def test_the_question_may_come_with_other_words_and_bold(accepted):
    accepted.says(HER_WORDS)
    question = accepted.agent.kitchen_costs("s1", prices=ALL)["pergunte_assim"].replace("- marmita:", "* **Marmita**:")
    accepted.asks(f"Boa, Dona Maria!\n\n{question}")
    accepted.says("isso mesmo")
    assert accepted.agent.kitchen_costs("s1", prices=ALL, confirmed=True)["guardado"]


def test_a_changed_number_after_the_question_needs_a_new_question(accepted):
    accepted.says("o pacote com 100 marmitas é 35 reais, já tenho")
    accepted.asks(accepted.agent.kitchen_costs("s1", prices=[pack()])["pergunte_assim"])
    accepted.says("não, vem 50")
    with pytest.raises(SaborError, match="nada foi guardado"):
        accepted.agent.kitchen_costs("s1", prices=[pack()], confirmed=True)
    assert accepted.agent.kitchen_costs("s1", prices=[pack(35, 50)], confirmed=True)["guardado"] is False
    assert confirms(accepted, prices=[pack(35, 50)])["ja_sei"] == ["marmita R$ 35,00 com 50"]


# The two lists came from the review of the design, before the code.
YES = [
    "sim", "Siiim!", "sim senhora", "sim senhor", "sim, obrigada", "sim, tá certo", "sim, pode salvar", "isso", "isso mesmo", "isso aí",
    "é isso", "é isso mesmo", "é", "é sim", "certo", "certinho", "tá certo", "está certo sim", "correto", "exatamente", "exato",
    "tudo certo", "ok", "pode salvar", "pode anotar", "confirmo", "perfeito", "beleza", "aham", "uhum", "ss", "👍", "foi", "foi isso",
]  # fmt: skip
NOT_A_YES = [
    "não", "não, vem 50", "sim, mas vem 50", "isso, só que são 50", "isso, mas agora tá 40", "tá certo, mas o gás foi 125",
    "sim, comprei 3", "sim, menos o gás", "só a marmita", "sim, e a sacola foi 20", "sim, mas ainda não comprei",
    "sim, a marmita eu já tinha", "acho que sim", "pode ser que sim", "talvez", "não sei", "sim?", "certo?", "como assim?", "tá certo não",
    "certo nada", "tá errado", "quase", "espera", "depois eu vejo", "isso foi ano passado", "obrigada", "👎", "",
    "não, é 40", "sim, já tenho", "o gás sim", "certo, tira a luz", "sim, vinte", "tudo", "o quê?", "sim e não", "a primeira tá certa",
]  # fmt: skip


@pytest.mark.parametrize("answer", YES)
def test_an_ordinary_yes_saves(accepted, answer):
    accepted.says("35 reais, vêm 100")
    assert confirms(accepted, answer, prices=[pack()])["guardado"]


@pytest.mark.parametrize("answer", NOT_A_YES)
def test_anything_more_than_a_yes_saves_nothing(accepted, answer):
    accepted.says("35 reais, vêm 100")
    before = accepted.store.read()
    with pytest.raises(SaborError):
        confirms(accepted, answer, prices=[pack()])
    assert accepted.store.read() == before


def shown(table, **call):
    table.asks(table.agent.kitchen_costs("s1", **call)["pergunte_assim"])


def test_her_answer_is_everything_she_wrote_since_the_question(accepted):
    accepted.says("35 reais, vêm 100")
    shown(accepted, prices=[pack()])
    accepted.says("na verdade são 50")
    accepted.says("sim")
    with pytest.raises(SaborError, match="não confirma tudo"):
        accepted.agent.kitchen_costs("s1", prices=[pack()], confirmed=True)
    shown(accepted, prices=[pack()])
    accepted.says("sim")
    accepted.says("obrigada")
    assert accepted.agent.kitchen_costs("s1", prices=[pack()], confirmed=True)["guardado"]


@pytest.mark.parametrize(
    "change",
    [
        lambda q: q + " E posso colocar o frango no cardápio?",
        lambda q: "Quer vender o frango? " + q,
        lambda q: q.replace("\n\n", "\n- sacola: pacote com 100 por R$ 15,00\n\n"),
        lambda q: "A sacola fica em 15 reais. " + q,
        lambda q: "\n".join(line for line in q.splitlines() if "gás" not in line),
        lambda q: q.replace("botijão de 13 kg por R$ 120,00", "botijão de 13 kg por R$ 12,00"),
        lambda q: q + " Depois te mostro quanto sobra.",
    ],
)
def test_a_yes_to_a_changed_question_saves_nothing(accepted, change):
    accepted.says("35 reais, vêm 100. O gás foi 120 e a sacola 15")
    call = {"prices": [pack(), {"kind": "gas", "price": 120}]}
    accepted.asks(change(accepted.agent.kitchen_costs("s1", **call)["pergunte_assim"]))
    accepted.says("sim")
    assert accepted.agent.kitchen_costs("s1", **call, confirmed=True)["guardado"] is False


def test_only_part_of_the_question_cannot_be_confirmed(accepted):
    accepted.says("35 reais, vêm 100. O gás foi 120")
    shown(accepted, prices=[pack(), {"kind": "gas", "price": 120}])
    accepted.says("sim")
    assert accepted.agent.kitchen_costs("s1", prices=[pack()], confirmed=True)["guardado"] is False


def test_an_old_yes_is_worth_nothing(accepted):
    accepted.says("35 reais, vêm 100")
    shown(accepted, prices=[pack()])
    accepted.says("sim")
    accepted.asks("Quer mudar o preço do prato?")
    accepted.says("sim")
    assert accepted.agent.kitchen_costs("s1", prices=[pack()], confirmed=True)["guardado"] is False


def test_a_budget_that_changed_after_the_question_is_asked_again(accepted):
    accepted.says("35 reais, vêm 100")
    call = {"prices": [pack(35, 100, "to_buy")]}
    shown(accepted, **call)
    accepted.says("sim")
    with accepted.store.change("test", {}) as state:
        state["dishes"][DISH]["status"] = "considering"
    again = accepted.agent.kitchen_costs("s1", **call, confirmed=True)
    assert (
        again["guardado"] is False
        and "dos R$ 80,00 das compras, R$ 35,00 já têm destino e sobram R$ 45,00" in again["pergunte_assim"]
    )


def test_a_yes_to_the_costs_answers_nothing_else(accepted):
    accepted.says("o botijão foi 120")
    shown(accepted, prices=[{"kind": "gas", "price": 120}])
    accepted.says("sim")
    with pytest.raises(SaborError, match="esse sim foi para os gastos"):
        accepted.agent.price_choose("s1", DISH, "120", "sim")
    with pytest.raises(SaborError, match="esse sim foi para os gastos"):
        accepted.agent.dish_decide("s1", DISH, "withdraw", "sim")
    with pytest.raises(SaborError, match="esse sim foi para os gastos"):
        accepted.agent.kitchen_confirm("s1", [{"name": "gas", "value": True, "quote": "sim"}])


# ------------------------------------------------------------------------------ the numbers are hers


@pytest.mark.parametrize(
    ("words", "item", "why"),
    [
        ("o pacote de marmita é barato", pack(), "não disse R"),
        ("a marmita custa 35 reais", pack(), "não disse 100 em um pacote"),
        ("a luz eu não sei", {"kind": "energia", "price": 190, "quantity": 200}, "não disse R"),
        ("a luz foi 190", {"kind": "energia", "price": 190, "quantity": 270}, "não disse 270 kWh"),
        ("o botijão foi 90", {"kind": "gas", "price": 90, "quantity": 8}, "não disse 8 kg"),
        ("gastei 12 reais de gás", {"kind": "gas", "price": 12}, "fora do comum"),
        ("a conta de luz veio 190 reais", {"kind": "energia", "price": 190}, "fora do comum"),
        ("o aluguel é 900 reais", {"kind": "aluguel", "price": 900}, "não conheço o gasto"),
        ("35 reais com 100", pack(status=None), "não sei de onde vem marmita"),
        ("35 reais com 100", pack(status="comprado"), "não serve"),
    ],
)
def test_a_number_nobody_said_is_never_suggested_to_her(accepted, words, item, why):
    accepted.says(words)
    with pytest.raises(SaborError, match=why):
        accepted.agent.kitchen_costs("s1", prices=[item])


@pytest.mark.parametrize(
    ("turns", "item", "line"),
    [
        (["35 reais", "100", "já tenho"], pack(), "marmita: pacote com 100 por R$ 35,00. Você já tem"),
        (["35 com 100, mais 10 de frete"], pack(), "pacote com 100 por R$ 35,00"),
        (["trinta e cinco reais, vem cem"], pack(), "pacote com 100 por R$ 35,00"),
        (["35 reais o cento"], pack(), "pacote com 100 por R$ 35,00"),
        (["o milheiro sai 300 reais"], pack(300, 1000), "pacote com 1000 por R$ 300,00"),
        (["duas dúzias por 20 reais"], pack(20, 24), "pacote com 24 por R$ 20,00"),
        (["50 centavos cada"], pack("0.50", None), "marmita: R$ 0,50 cada"),
        (
            ["comprei 2 pacotes de 50, deu 40 reais"],
            pack(20, 50, "bought", packs=2),
            "comprou 2 com o dinheiro das compras: R$ 40,00",
        ),
        (["comprei dois botijões por 240 reais"], {"kind": "gas", "price": 120}, "gás: botijão de 13 kg por R$ 120,00"),
        (["foi 120, ano passado era 100"], {"kind": "gas", "price": 120}, "R$ 120,00"),
        (["o de 8 quilos, 90 reais"], {"kind": "gas", "price": 90, "quantity": 8}, "gás: botijão de 8 kg por R$ 90,00"),
        (
            ["o boleto foi 190", "o consumo foi 200"],
            {"kind": "energia", "price": 190, "quantity": 200},
            "conta de R$ 190,00 com 200 kWh",
        ),
        (["o kwh tá 95 centavos"], {"kind": "energia", "price": "0.95"}, "luz: R$ 0,95 por kWh"),
    ],
)
def test_the_question_works_for_any_way_she_says_it(accepted, turns, item, line):
    for words in turns:
        accepted.says(words)
    assert line in accepted.agent.kitchen_costs("s1", prices=[item])["pergunte_assim"]
    assert confirms(accepted, prices=[item])["guardado"]


@pytest.mark.parametrize(
    ("words", "price", "quantity"),
    [
        ("cento e vinte, vem cem", 120, 100),
        ("19,90 com 50", "19.90", 50),
        ("dezenove e noventa, com 50", "19.90", 50),
        ("20 conto o meio cento", 20, 50),
        ("uma dúzia por 12 reais", 12, 12),
        ("R$35 o pacote c/ 100", 35, 100),
        ("3 pacotes deu 45, cada um com 20", 15, 20),
    ],
)
def test_a_number_she_said_is_found_in_the_ways_she_says_it(accepted, words, price, quantity):
    accepted.says(words)
    assert accepted.agent.kitchen_costs("s1", prices=[pack(price, quantity)])["pergunte_assim"]


# ------------------------------------------------------------------------- the money of the packaging


NUMBERS = "5 10 18 20 30 31 35 45 50 60 62 90 100"  # what she said along the way; each step below is a call that she confirms


@pytest.mark.parametrize(
    ("steps", "spent"),
    [
        # 4.50 of cream is always there
        ([[pack(60, 100, "to_buy")], [pack(60, 100, "bought")]], "R$ 64,50"),
        ([[pack(60, 100, "to_buy")], [pack(60, 100, "had")]], "R$ 4,50"),
        ([[pack(60, 100, "to_buy")], [pack(30, 50, "to_buy")]], "R$ 34,50"),
        ([[pack(60, 100, "to_buy")], [pack(30, 50, "bought")]], "R$ 34,50"),
        ([[pack(60, 100, "to_buy")], [pack(62, 100, None)]], "R$ 66,50"),
        # a new price, size or product never touches what was paid
        ([[pack(35, 100, "bought")], [pack(45, 100, None)]], "R$ 39,50"),
        ([[pack(60, 100, "bought")], [pack(30, 100, None)]], "R$ 64,50"),
        ([[pack(60, 100, "bought")], [pack(5, 10, "to_buy")]], "R$ 69,50"),
        ([[pack(60, 100, "bought")], [pack(20, 50, "had")]], "R$ 64,50"),
        ([[pack(60, 100, "bought")], [pack(60, 90, None)]], "R$ 64,50"),
        # each purchase adds up, at its own price
        ([[pack(20, 100, "bought")], [pack(30, 100, "bought")]], "R$ 54,50"),
        ([[pack(20, 100, "bought")], [pack(30, 100, "to_buy")]], "R$ 54,50"),
        ([[pack(35, 100, "bought")], [pack(35, 100, "bought")]], "R$ 74,50"),
        ([[pack(20, 50, "bought", packs=2)]], "R$ 44,50"),
        ([[pack(20, 50, "to_buy", packs=2)]], "R$ 44,50"),
        # one of the two planned packs is bought, the other is still to buy
        ([[pack(20, 50, "to_buy", packs=2)], [pack(20, 50, "bought")]], "R$ 44,50"),
        # she gives up the second pack
        ([[pack(35, 100, "bought")], [pack(35, 100, "to_buy")], [pack(35, 100, "had")]], "R$ 39,50"),
        # what she already paid is counted even above the limit
        ([[pack(60, 100, "bought")], [pack(30, 100, "bought")]], "R$ 94,50"),
    ],
)
def test_the_money_of_the_packaging(accepted, steps, spent):
    accepted.says(NUMBERS)
    for prices in steps:
        confirms(accepted, prices=prices)
    assert committed(accepted) == spent


@pytest.mark.parametrize(
    ("wrong", "right", "spent"),
    [
        ("c2", [pack(31, 100, "bought")], "R$ 55,50"),
        ("c1", [pack(18, 100, "bought")], "R$ 52,50"),
        ("c1", [], "R$ 34,50"),
        ("c2", [], "R$ 24,50"),
        ("c2", [pack(30, 100, "to_buy")], "R$ 54,50"),
    ],
)
def test_a_purchase_is_corrected_by_its_id_and_the_others_stay(accepted, wrong, right, spent):
    accepted.says(NUMBERS)
    confirms(accepted, prices=[pack(20, 100, "bought")])
    confirms(accepted, prices=[pack(30, 100, "bought")])
    confirms(accepted, undo=[wrong], prices=right)
    assert committed(accepted) == spent


def test_every_effect_on_the_plan_has_its_line(accepted):
    accepted.says(NUMBERS)
    confirms(accepted, prices=[pack(35, 100, "to_buy", packs=2)])
    lines = accepted.agent.kitchen_costs("s1", prices=[pack(20, 50, "bought")])["pergunte_assim"].splitlines()
    assert lines[1:-2] == [
        "- marmita: pacote com 50 por R$ 20,00. Você comprou 1 com o dinheiro das compras: R$ 20,00",
        "- sai da lista de compras: 2 x marmita com 100 a R$ 35,00, total R$ 70,00",
        "- dos R$ 80,00 das compras, R$ 24,50 já têm destino e sobram R$ 55,50",
    ]
    left = accepted.agent.kitchen_costs("s1", prices=[pack(35, 100, "bought")])["pergunte_assim"]
    assert "Você comprou 1 com o dinheiro das compras: R$ 35,00\n" in left
    assert "- falta comprar com o dinheiro das compras: 1 x marmita com 100 a R$ 35,00, total R$ 35,00, e antes eram 2\n" in left


def test_an_id_is_never_used_again(accepted):
    accepted.says(NUMBERS)
    confirms(accepted, prices=[pack(20, 100, "bought")])
    call = {"undo": ["c1"], "prices": [pack(30, 100, "bought")]}
    assert "c2: 1 x marmita com 100 a R$ 30,00, total R$ 30,00" in confirms(accepted, **call)["orcamento"]["embalagem_ja_paga"]
    assert accepted.agent.kitchen_costs("s1", **call, confirmed=True)[
        "guardado"
    ]  # the same call, with the same yes: nothing changes
    with pytest.raises(SaborError, match="não achei a compra “c1”"):
        accepted.agent.kitchen_costs("s1", **call)
    assert committed(accepted) == "R$ 34,50"


def test_the_same_yes_saves_the_same_purchase_once(accepted):
    """The model repeats the call in the same turn. The same words in a later message are another purchase."""
    accepted.says(NUMBERS)
    call = {"prices": [pack(20, 100, "bought")]}
    confirms(accepted, **call)
    assert accepted.agent.kitchen_costs("s1", **call, confirmed=True)["orcamento"]["comprometido"] == "R$ 24,50"
    confirms(accepted, **call)
    assert committed(accepted) == "R$ 44,50"


def test_packaging_already_paid_leaves_the_portion_and_stays_spent(accepted):
    accepted.says(NUMBERS)
    confirms(accepted, prices=[pack(60, 100, "bought")])
    question = accepted.agent.kitchen_costs("s1", remove=["marmita"])["pergunte_assim"]
    assert (
        "- marmita: você não usa mais, e não entra na conta de cada porção\n" in question
        and "dos R$ 80,00 das compras, R$ 64,50 já têm destino e sobram R$ 15,50" in question
    )
    result = confirms(accepted, remove=["marmita"])
    assert result["pratos"][0]["contas"] == []
    assert result["orcamento"]["embalagem_ja_paga"] == ["c1: 1 x marmita com 100 a R$ 60,00, total R$ 60,00"]
    accepted.new_session()
    assert "compra já paga c1: 1 x marmita com 100 a R$ 60,00" in accepted.agent.context()


def test_packaging_she_gave_up_leaves_the_plan_too(accepted):
    accepted.says(NUMBERS)
    confirms(accepted, prices=[pack(60, 100, "to_buy")])
    assert (
        "- marmita: você não usa mais, e não entra na conta de cada porção\n- sai da lista de compras: 1 x marmita com 100 a R$ 60,00, total R$ 60,00"
        in accepted.agent.kitchen_costs("s1", remove=["marmita"])["pergunte_assim"]
    )
    confirms(accepted, remove=["marmita"])
    assert committed(accepted) == "R$ 4,50"
    with pytest.raises(SaborError, match="não guardei a embalagem"):
        accepted.agent.kitchen_costs("s1", remove=["marmita"])


def test_two_packagings_in_one_portion_are_shown_to_her(accepted):
    accepted.says(NUMBERS)
    confirms(accepted, prices=[pack()])
    question = accepted.agent.kitchen_costs("s1", prices=[pack(20, 50, "had", "sacola")])["pergunte_assim"]
    assert "- em cada porção entram juntas: marmita e sacola" in question


def test_a_plan_after_a_purchase_still_has_the_limit(accepted):
    accepted.says(NUMBERS)
    confirms(accepted, prices=[pack(60, 100, "bought")])
    with pytest.raises(SaborError, match="passam"):
        accepted.agent.kitchen_costs("s1", prices=[pack(20, 50, "to_buy", "sacola")])


def test_a_purchase_above_the_limit_is_saved_with_a_warning(accepted):
    accepted.says("comprei 100 marmitas, 90 reais")
    assert "As compras somam R$ 94,50" in confirms(accepted, prices=[pack(90, 100, "bought")])["alertas"][0]


def test_more_portions_than_the_paid_packs_ask_for_another_one(accepted):
    """Six portions and a paid pack of six. The dish came out with nine portions, so it takes a second pack."""
    accepted.says("comprei 6 marmitas por 10 reais")
    confirms(accepted, prices=[pack(10, 6, "bought")])
    assert committed(accepted) == "R$ 14,50"
    accepted.says("fiz ontem, rendeu 9 porções")
    accepted.agent.dish_feedback("s1", DISH, "rendeu 9 porções", portions=9)
    assert committed(accepted) == "R$ 24,50"


# ------------------------------------------------------------------ what the last review found


def asks_her(table, **call):
    return table.agent.kitchen_costs("s1", **call)["pergunte_assim"].splitlines()[1:-2]


def test_a_corrected_purchase_gives_its_pack_back_to_the_plan(accepted):
    accepted.says("vou comprar 2 pacotes de 50, 20 reais cada. Comprei um. Errei, foi 18")
    confirms(accepted, prices=[pack(20, 50, "to_buy", packs=2)])
    confirms(accepted, prices=[pack(20, 50, "bought")])
    call = {"undo": ["c1"], "prices": [pack(18, 50, "bought")]}
    assert asks_her(accepted, **call) == [
        "- apago a compra de 1 x marmita com 50 a R$ 20,00, total R$ 20,00, porque ela não aconteceu",
        "- marmita: pacote com 50 por R$ 18,00. Você comprou 1 com o dinheiro das compras: R$ 18,00",
        "- falta comprar com o dinheiro das compras: 1 x marmita com 50 a R$ 18,00, total R$ 18,00",
        "- dos R$ 80,00 das compras, R$ 40,50 já têm destino e sobram R$ 39,50",
    ]
    confirms(accepted, **call)
    assert committed(accepted) == "R$ 40,50"


def test_a_purchase_that_did_not_happen_goes_back_to_the_list(accepted):
    accepted.says("vou comprar 2 pacotes de 50, 20 reais cada")
    confirms(accepted, prices=[pack(20, 50, "to_buy", packs=2)])
    confirms(accepted, prices=[pack(20, 50, "bought")])
    assert "- falta comprar com o dinheiro das compras: 2 x marmita com 50 a R$ 20,00, total R$ 40,00, e antes era 1" in asks_her(
        accepted, undo=["c1"]
    )
    confirms(accepted, undo=["c1"])
    assert committed(accepted) == "R$ 44,50"


def test_what_she_gave_up_does_not_come_back_with_a_correction(accepted):
    accepted.says("2 pacotes de 50 por 20 reais")
    confirms(accepted, prices=[pack(20, 50, "to_buy", packs=2)])
    confirms(accepted, prices=[pack(20, 50, "bought")])
    confirms(accepted, prices=[pack(20, 50, "had")])
    confirms(accepted, undo=["c1"])
    assert committed(accepted) == "R$ 4,50"


@pytest.mark.parametrize(
    ("steps", "spent"),
    [
        # the menu has six portions
        ([[pack(20, 50, "had")], [pack(4, 5, "bought")]], "R$ 8,50"),
        ([[pack(20, 50, "had")], [pack(4, 5, "to_buy")]], "R$ 8,50"),
        ([[pack(20, 100, "bought")], [pack(4, 5, "bought")]], "R$ 28,50"),
        ([[pack(5, 4, "bought")], [pack(5, 4, "had")]], "R$ 9,50"),
        ([[pack(5, 4, "bought"), pack(4, 4, "bought")]], "R$ 13,50"),
    ],
)
def test_nothing_is_missing_when_she_has_enough(accepted, steps, spent):
    accepted.says("20 reais com 50, 20 com 100, 4 reais com 5, 5 reais com 4")
    for prices in steps[:-1]:
        confirms(accepted, prices=prices)
    missing = [line for line in asks_her(accepted, prices=steps[-1]) if "falta comprar" in line.lower()]
    assert bool(missing) == (steps[-1][0]["status"] == "to_buy")
    confirms(accepted, prices=steps[-1])
    assert committed(accepted) == spent


def test_a_pack_that_becomes_missing_has_its_line(accepted):
    accepted.says("4 marmitas por 5 reais")
    confirms(accepted, prices=[pack(5, 4, "bought")])
    confirms(accepted, prices=[pack(5, 4, "bought")])
    assert asks_her(accepted, undo=["c1"])[1:] == [
        "- falta comprar com o dinheiro das compras: 1 x marmita com 4 a R$ 5,00, total R$ 5,00",
        "- dos R$ 80,00 das compras, R$ 14,50 já têm destino e sobram R$ 65,50",
    ]


def test_an_equal_purchase_after_the_history_is_shortened_is_not_lost(accepted):
    call = {"prices": [pack(20, 50, "bought")]}
    accepted.says("comprei 50 por 20")
    confirms(accepted, **call)
    yes = accepted.store.read()["kitchen_costs"]["yes"]
    accepted.new_session()
    for _ in range(yes["at"]):
        accepted.says("comprei mais um igual, 50 por 20")
    confirms(accepted, **call)
    assert accepted.agent.evidence.answer("s1")[2] == yes["at"]
    assert committed(accepted) == "R$ 44,50"


@pytest.mark.parametrize(("many", "price"), [(3, 100), (3, 50), (7, 80)])
def test_packs_told_only_by_their_total(accepted, many, price):
    accepted.says(f"comprei {many} pacotes de 50 por {price} reais")
    item = pack(price, 50, "bought", packs=many, total=True)
    assert (
        f"- marmita: {many} pacotes com 50 por R$ {price},00. Você comprou {many} com o dinheiro das compras: R$ {price},00"
        in asks_her(accepted, prices=[item])
    )
    confirms(accepted, prices=[item])
    assert accepted.agent.menu_summary()["orcamento"]["comprometido"] == f"R$ {price + 4},50"


def test_a_total_that_takes_all_the_money_left_is_not_above_the_limit(accepted):
    """75.50 / 7 does not divide. Its seven parts are still 75.50."""
    accepted.says("vou comprar 7 pacotes de 50, tudo por 75,50")
    confirms(accepted, prices=[pack("75.50", 50, "to_buy", packs=7, total=True)])
    assert committed(accepted) == "R$ 80,00"


def test_a_total_nobody_said_is_refused(accepted):
    accepted.says("comprei 3 pacotes de 50")
    with pytest.raises(SaborError, match="não disse R. 100,00"):
        accepted.agent.kitchen_costs("s1", prices=[pack(100, 50, "bought", packs=3, total=True)])


@pytest.mark.parametrize(
    ("words", "units"),
    [
        ("duzentas marmitas", 200),
        ("trezentas marmitas", 300),
        ("quinhentas", 500),
        ("vêm quatrocentos", 400),
        ("novecentas e cinquenta", 950),
        ("vem mil", 1000),
        ("dois mil", 2000),
        ("mil e duzentas", 1200),
        ("dois centos", 200),
        ("meio milheiro", 500),
        ("3 milheiros", 3000),
        ("2 pacotes, 100 marmitas ao todo", 50),
    ],
)
def test_big_numbers_in_words(accepted, words, units):
    accepted.says(f"{words}, por 35 reais")
    packs = 2 if units == 50 else 1
    assert f"com {units} por" in asks_her(accepted, prices=[pack(35, units, "had", packs=packs)])[0]


def test_a_question_of_the_agent_in_the_same_words_is_not_about_the_costs(accepted):
    accepted.asks("Anotei assim: a sua energia aguenta a air fryer e o forno junto. Está certo?")
    accepted.says("sim")
    assert accepted.agent._require_quote("s1", "sim").message == "sim"


def test_an_older_answer_in_the_same_words_still_counts(accepted):
    accepted.asks("A energia da sua casa aguenta tudo ligado?")
    accepted.says("isso mesmo")
    accepted.asks("E quanto foi o botijão?")
    accepted.says("o botijão foi 120")
    shown(accepted, prices=[{"kind": "gas", "price": 120}])
    accepted.says("isso mesmo")
    assert "aguenta" in accepted.agent._require_quote("s1", "isso mesmo").asked
    with pytest.raises(SaborError, match="esse sim foi para os gastos"):
        accepted.agent._require_quote("s1", "isso mesmo", latest=True)


@pytest.mark.parametrize("call", [{"oven": "gas"}, {"oven": "eletrico"}, {"prices": [{"kind": "energia", "price": "0.95"}]}])
def test_the_yes_to_one_line_is_still_only_for_the_costs(accepted, call):
    accepted.says("o kwh é 0,95")
    shown(accepted, **call)
    accepted.says("sim")
    with pytest.raises(SaborError, match="esse sim foi para os gastos"):
        accepted.agent._require_quote("s1", "sim")


@pytest.mark.parametrize(
    "answer", ["está", "sim, muito obrigada", "claro que sim", "com certeza", "confere", "sim, pode continuar"]
)
def test_more_ways_to_say_yes(accepted, answer):
    accepted.says("35 reais, vêm 100")
    assert confirms(accepted, answer, prices=[pack()])["guardado"]


@pytest.mark.parametrize("answer", ["confere aí", "sim, muito caro", "pode continuar", "que"])
def test_and_what_is_still_not_a_yes(accepted, answer):
    accepted.says("35 reais, vêm 100")
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, answer, prices=[pack()])


def test_the_question_with_numbered_lines_is_the_same_question(accepted):
    accepted.says(HER_WORDS)
    lines = accepted.agent.kitchen_costs("s1", prices=ALL)["pergunte_assim"].split("\n- ")
    accepted.asks(lines[0] + "".join(f"\n{n}. {line}" for n, line in enumerate(lines[1:], 1)))
    accepted.says("sim")
    assert accepted.agent.kitchen_costs("s1", prices=ALL, confirmed=True)["guardado"]


def test_a_rate_with_three_decimals_is_shown_whole(accepted):
    accepted.says("o kwh é 0,956")
    item = {"kind": "energia", "price": 0.956}
    assert asks_her(accepted, prices=[item]) == ["- luz: R$ 0,956 por kWh"]
    assert confirms(accepted, prices=[item])["ja_sei"] == ["luz R$ 0,956 por kWh"]


def test_a_new_conversation_knows_every_pack_still_to_buy(accepted):
    accepted.says("o pacote com 5 é 4 reais")
    confirms(accepted, prices=[pack(4, 5, "to_buy")])
    accepted.new_session()
    assert "marmita R$ 4,00 com 5 (falta comprar 2)" in accepted.agent.context()


def test_a_plan_made_after_she_had_some_comes_back_with_a_correction(accepted):
    accepted.says("tenho 50 em casa, foi 20 reais. Vou comprar mais 2. Comprei 1. Errei, foi 18")
    confirms(accepted, prices=[pack(20, 50, "had")])
    confirms(accepted, prices=[pack(20, 50, "to_buy", packs=2)])
    confirms(accepted, prices=[pack(20, 50, "bought")])
    confirms(accepted, undo=["c1"], prices=[pack(18, 50, "bought")])
    assert committed(accepted) == "R$ 40,50"


@pytest.mark.parametrize("answer", ["que isso", "que é isso", "que isso, tá certo"])
def test_surprise_is_not_a_yes(accepted, answer):
    accepted.says("35 reais, vêm 100")
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, answer, prices=[pack()])


def test_one_pack_of_a_total_keeps_the_price_she_confirmed(accepted):
    """3 packs for 50.00 were shown to her as 16.67 each. The saved price stays exact."""
    accepted.says("vou comprar 3 pacotes de 50, tudo por 50 reais")
    confirms(accepted, prices=[pack(50, 50, "to_buy", packs=3, total=True)])
    confirms(accepted, prices=[pack(16.67, 50, "bought")])
    assert committed(accepted) == "R$ 54,50"
    confirms(accepted, prices=[pack(16.67, 50, "bought", packs=2)])
    assert committed(accepted) == "R$ 54,50"
    with pytest.raises(SaborError, match="não disse R. 16,60"):
        accepted.agent.kitchen_costs("s1", prices=[pack(16.60, 50, "bought")])


# ------------------------------------------------------- a yes and something more: the reader says whether it changes anything

HAD_AND_GAS = {"prices": [pack(35, 50), {"kind": "gas", "price": 120}]}
AND_MORE = (
    "Está certo sim, moça. A marmita eu já tenho, e o gás eu paguei de uma vez. Agora, quanto sobra por porção depois do gás?"
)


def heard_facts(table):
    table.says("35 reais, vêm 50, já tenho. O gás foi 120")


def test_a_yes_with_something_more_is_saved_when_the_reader_agrees(accepted):
    reader = read_by(accepted)
    heard_facts(accepted)
    assert confirms(accepted, AND_MORE, **HAD_AND_GAS)["guardado"]
    (asked,) = reader.asked
    assert asked.kind == "kitchen_costs" and asked.instructions == verifier.COSTS_INSTRUCTIONS
    assert AND_MORE in asked.text() and "gás: botijão de 13 kg por R$ 120,00" in asked.text()


@pytest.mark.parametrize("answer", [verifier.NO, verifier.UNSURE, "?"])
def test_the_reader_that_does_not_agree_saves_nothing(accepted, answer):
    read_by(accepted, answer)
    heard_facts(accepted)
    before = accepted.store.read()
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, AND_MORE, **HAD_AND_GAS)
    assert accepted.store.read() == before


def test_a_reader_that_breaks_or_is_off_saves_nothing(accepted):
    heard_facts(accepted)
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, AND_MORE, **HAD_AND_GAS)
    read_by(accepted, error=TimeoutError("slow"))
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, AND_MORE, **HAD_AND_GAS)


@pytest.mark.parametrize(
    "answer",
    [
        "Sim. O botijão foi R$ 125,00.", "Sim. O botijão é de 45 kg.", "Sim, mas vem 60", "sim, comprei 3", "Sim. 35,50,120",
        "A marmita já tenho e o botijão foi R$ 120,00.", "Agora me diz quanto sobra.", "Não. Faz a conta.", "Obrigada!",
    ],
)  # fmt: skip
def test_a_new_number_or_no_yes_at_all_never_gets_to_the_reader(accepted, answer):
    reader = read_by(accepted)
    heard_facts(accepted)
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, answer, **HAD_AND_GAS)
    assert not reader.asked


@pytest.mark.parametrize("words", ["dos R$ 80,00", "dos meus R$ 80", "nos 80 reais", "dos seus R$80,00 das compras"])
def test_the_shopping_money_is_not_a_new_number_but_the_reader_still_decides(accepted, words):
    """In a real conversation she said "não tira nada dos R$ 80,00" twice, and two clear yeses were refused."""
    reader = read_by(accepted, verifier.NO)
    heard_facts(accepted)
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, f"Está certo sim, moça! A marmita eu já tenho, então não tira nada {words}.", **HAD_AND_GAS)
    assert len(reader.asked) == 1


@pytest.mark.parametrize(
    "words",
    [
        "não desconta dos R$ 80,00",
        "não sai dos meus 80 reais",
        "não entra nos R$ 80,00",
        "não mexe em nada dos 80 reais",
        "não tira mais dos R$ 80",
    ],
)
def test_each_way_to_say_that_it_does_not_come_out_of_the_shopping_money_gets_to_the_reader(accepted, words):
    reader = read_by(accepted, verifier.NO)
    heard_facts(accepted)
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, f"Isso mesmo. A marmita {words}.", **HAD_AND_GAS)
    assert len(reader.asked) == 1


@pytest.mark.parametrize(
    "words",
    [
        "custou R$ 80,00", "foi 80 reais", "vem dos 80 pacotes", "sai dos R$ 80,50", "sai dos R$ 800", "paguei os 80 reais",
        "aqui tá nos 80 reais", "fica na casa dos 80 reais", "vem nos 80 reais", "é dos 80 reais, não o outro", "é dos R$ 80,00 que paguei",
        "sai nos 80 reais", "eu comprei dos 80 reais", "tira 50 dos R$ 80,00",
    ],
)  # fmt: skip
def test_eighty_as_a_price_or_a_quantity_never_gets_to_the_reader(accepted, words):
    reader = read_by(accepted)
    heard_facts(accepted)
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, f"Está certo sim, moça! A marmita {words}.", **HAD_AND_GAS)
    assert not reader.asked


def test_a_plain_yes_does_not_need_the_reader(accepted):
    reader = read_by(accepted, verifier.NO)
    heard_facts(accepted)
    assert confirms(accepted, "Sim, moça, está certo!", **HAD_AND_GAS)["guardado"]
    assert not reader.asked


def test_what_she_wrote_after_the_yes_goes_to_the_reader_too(accepted):
    reader = read_by(accepted, verifier.NO)
    heard_facts(accepted)
    shown(accepted, **HAD_AND_GAS)
    accepted.says("Sim.")
    accepted.says("Pensando bem, deixa a marmita pra depois")
    with pytest.raises(SaborError, match="nada foi guardado"):
        accepted.agent.kitchen_costs("s1", **HAD_AND_GAS, confirmed=True)
    assert "deixa a marmita pra depois" in reader.asked[0].message


@pytest.mark.parametrize("quote", ["Está certo sim, moça", "certo", AND_MORE.split(".")[0]])
def test_the_yes_inside_a_longer_answer_is_still_only_for_the_costs(accepted, quote):
    read_by(accepted)
    heard_facts(accepted)
    confirms(accepted, AND_MORE, **HAD_AND_GAS)
    with pytest.raises(SaborError, match="esse sim foi para os gastos"):
        accepted.agent._require_quote("s1", quote, latest=True)
    assert accepted.agent._require_quote("s1", "A marmita eu já tenho", latest=True)


def test_a_yes_word_alone_does_not_hide_a_number_of_the_question():
    asked = confirm.question(["gás: botijão de 13 kg por R$ 120,00"])
    assert confirm.may_be_yes("Sim, o de 13 kg, R$ 120", asked)
    assert not confirm.may_be_yes("Sim, o de 13 kg, R$ 121", asked)


@pytest.mark.parametrize("quote", ["Sim, está certo. Pode fazer a conta.", "Pode fazer a conta", "Está certo. Pode fazer"])
@pytest.mark.parametrize("fact", ["gas", "forno"])
def test_the_yes_to_the_costs_proves_nothing_about_the_kitchen(accepted, quote, fact):
    """The question has "gás" and "forno" in it, and nobody asked her if the gas is enough or if the oven works."""
    read_by(accepted)
    heard_facts(accepted)
    confirms(accepted, "Sim, está certo. Pode fazer a conta.", **HAD_AND_GAS, oven="gas")
    before = accepted.store.read()["kitchen"]
    with pytest.raises(SaborError):
        accepted.agent.kitchen_confirm("s1", [{"fact": fact, "status": "yes", "quote": quote}])
    assert accepted.store.read()["kitchen"] == before


def test_what_she_says_by_itself_beside_that_yes_still_proves_the_kitchen(accepted):
    read_by(accepted)
    heard_facts(accepted)
    confirms(accepted, "Sim, está certo. O gás está cheio.", **HAD_AND_GAS)
    accepted.agent.kitchen_confirm("s1", [{"fact": "gás", "status": "yes", "quote": "O gás está cheio"}])
    assert accepted.store.read()["kitchen"]["gas"]["status"] == "yes"


def test_the_reader_is_not_asked_again_about_the_same_answer(accepted):
    reader = read_by(accepted, verifier.NO)
    heard_facts(accepted)
    shown(accepted, **HAD_AND_GAS)
    accepted.says("Sim. Deixa a marmita pra depois.")
    for _ in range(2):
        with pytest.raises(SaborError, match="nada foi guardado"):
            accepted.agent.kitchen_costs("s1", **HAD_AND_GAS, confirmed=True)
        reader.answer = verifier.YES
    assert len(reader.asked) == 1
    accepted.says("Não, está tudo certo, pode guardar sim")
    assert accepted.agent.kitchen_costs("s1", **HAD_AND_GAS, confirmed=True)["guardado"], (
        "she wrote more, so it is another answer"
    )


def test_a_reader_that_broke_may_be_asked_again(accepted):
    read_by(accepted, error=TimeoutError("slow"))
    heard_facts(accepted)
    shown(accepted, **HAD_AND_GAS)
    accepted.says(AND_MORE)
    with pytest.raises(SaborError, match="nada foi guardado"):
        accepted.agent.kitchen_costs("s1", **HAD_AND_GAS, confirmed=True)
    read_by(accepted)
    assert accepted.agent.kitchen_costs("s1", **HAD_AND_GAS, confirmed=True)["guardado"]


@pytest.mark.parametrize(
    "answer",
    [
        "Com certeza, me mostra a conta.",
        "Tá bom, me mostra a conta.",
        "Pode anotar! Me mostra a conta.",
        "Confere! Quanto sobra?",
    ],
)
def test_every_plain_yes_with_something_more_gets_to_the_reader(accepted, answer):
    reader = read_by(accepted)
    heard_facts(accepted)
    assert confirms(accepted, answer, **HAD_AND_GAS)["guardado"] and len(reader.asked) == 1


@pytest.mark.parametrize("answer", [None, "sim", {"veredito": "sim"}])
def test_a_reader_that_returns_something_else_saves_nothing(accepted, answer):
    heard_facts(accepted)
    accepted.agent.reader = lambda question: answer
    with pytest.raises(SaborError, match="nada foi guardado"):
        confirms(accepted, AND_MORE, **HAD_AND_GAS)


@pytest.mark.parametrize("opening", ["Anotei assim:", "**Anotei  assim:**"])
def test_beside_the_costs_the_words_about_another_dish_still_count(accepted, opening):
    second_dish(accepted)
    heard_facts(accepted)
    question = accepted.agent.kitchen_costs("s1", **HAD_AND_GAS)["pergunte_assim"].replace("Anotei assim:", opening)
    accepted.asks(f"Agora os gastos da panqueca de carne.\n\n{question}")
    accepted.says("Tá certo. Quero cobrar 17,90.")
    with pytest.raises(SaborError, match="outro prato"):
        accepted.agent.price_choose("s1", DISH, "17,90", "Quero cobrar 17,90")
    accepted.asks(f"Agora os gastos do escondidinho de frango.\n\n{question}")
    accepted.says("Sim, está certo. Quero fazer esse prato.")
    with pytest.raises(SaborError, match="outro prato"):
        accepted.agent.dish_decide("s1", "panqueca-de-carne", "accept", "Sim, está certo. Quero fazer esse prato.")


def test_what_the_agent_wrote_before_the_question_proves_nothing_about_the_kitchen(accepted):
    read_by(accepted)
    heard_facts(accepted)
    accepted.asks("Agora o gás.\n\n" + accepted.agent.kitchen_costs("s1", **HAD_AND_GAS)["pergunte_assim"])
    accepted.says("Sim, está certo. Pode fazer a conta.")
    with pytest.raises(SaborError):
        accepted.agent.kitchen_confirm("s1", [{"fact": "gás", "status": "yes", "quote": "Pode fazer a conta"}])


@pytest.mark.parametrize(
    "again",
    [
        [pack(35.0, 50, "to_buy"), {"kind": "gas", "price": 120}],
        [pack("35", 50, "to_buy"), {"kind": "gas", "price": 120}],
        [pack(35, 50, "to_buy", packs=1), {"kind": "gas", "price": 120}],
        [pack(35, 50, "to_buy"), {"kind": "gas", "price": 120, "quantity": 13}],
    ],
)
def test_the_same_call_written_in_another_way_does_not_ask_the_reader_again(accepted, again):
    reader = read_by(accepted, verifier.NO)
    heard_facts(accepted)
    shown(accepted, prices=[pack(35, 50, "to_buy"), {"kind": "gas", "price": 120}])
    accepted.says("Sim. Deixa a marmita pra depois.")
    for prices in ([pack(35, 50, "to_buy"), {"kind": "gas", "price": 120}], again):
        with pytest.raises(SaborError, match="nada foi guardado"):
            accepted.agent.kitchen_costs("s1", prices=prices, confirmed=True)
        reader.answer = verifier.YES
    assert len(reader.asked) == 1


def test_packaging_she_already_had_says_nothing_of_the_shopping_money(accepted):
    """In a real conversation she objected to the R$ 80,00 line, so the marmita she had confirmed was never saved."""
    accepted.says("a marmita eu já tinha em casa, o pacote com 50 custou 35 reais")
    question = accepted.agent.kitchen_costs("s1", prices=[pack(35, 50, "had")])["pergunte_assim"]
    assert "marmita" in question
    assert "80,00" not in question


@pytest.mark.parametrize("status", ["bought", "to_buy"])
def test_packaging_that_moves_the_shopping_money_still_shows_it(accepted, status):
    accepted.says("o pacote com 50 marmitas custa 35 reais")
    question = accepted.agent.kitchen_costs("s1", prices=[pack(35, 50, status)])["pergunte_assim"]
    assert "dos R$ 80,00 das compras, R$ 39,50 já têm destino" in question


NO_NUMBER = "um número antes da pergunta"


def test_the_first_question_already_says_that_no_number_may_come_before_it(accepted):
    accepted.says(HER_WORDS)
    first = accepted.agent.kitchen_costs("s1", prices=ALL)
    assert "sem escrever número antes" in first["depois"]
    assert "sem o preço" in first["depois"]  # she had just chosen it, and the agent wrote it before the question
    assert "motivo" not in first  # nothing went wrong yet


def test_a_number_before_the_question_is_refused_with_the_reason(accepted):
    """In a real conversation the agent wrote "o frango rende 6 porções" before it. Her two yeses did not count, and nobody told the agent why."""
    accepted.says(HER_WORDS)
    question = accepted.agent.kitchen_costs("s1", prices=ALL)["pergunte_assim"]
    accepted.asks(f"O frango rende 6 porções, então as marmitas dão e sobram.\n\n{question}")
    accepted.says("Está certo sim, moça.")
    again = accepted.agent.kitchen_costs("s1", prices=ALL, confirmed=True)
    assert again["guardado"] is False and again["pergunte_assim"] == question
    assert NO_NUMBER in again["motivo"] and "chame de novo com o valor dela" in again["motivo"]
    accepted.asks(f"Desculpe, pergunto só mais uma vez.\n\n{question}")
    accepted.says("Está certo sim, moça.")
    assert accepted.agent.kitchen_costs("s1", prices=ALL, confirmed=True)["guardado"]


@pytest.mark.parametrize(
    "asked",
    [
        "Posso guardar?",
        "Vou anotar 2 coisas. Posso?",
        "Rende 6 porções, tudo bem?\n\n{question}",
        "Rende 6.\n\n{question}\n\nE o arroz?",
    ],
)
def test_a_question_that_was_not_sent_gets_another_reason(accepted, asked):
    accepted.says(HER_WORDS)
    question = accepted.agent.kitchen_costs("s1", prices=ALL)["pergunte_assim"]
    accepted.asks(asked.format(question=question))
    accepted.says("sim")
    again = accepted.agent.kitchen_costs("s1", prices=ALL, confirmed=True)
    assert again["guardado"] is False
    assert NO_NUMBER not in again["motivo"] and "não foi a sua última mensagem" in again["motivo"]


def test_the_reader_knows_that_gas_never_leaves_the_shopping_money():
    assert "O gás e a luz nunca saem do dinheiro das compras" in verifier.COSTS_INSTRUCTIONS
    assert "não mexe nos R$ 80,00, que são o dinheiro das compras dela, quando a linha diz o mesmo" in verifier.COSTS_INSTRUCTIONS
    assert (
        'dito do gás ou da luz, pode ser o preço: se\na linha tem outro preço, responda "incerto".' in verifier.COSTS_INSTRUCTIONS
    )
