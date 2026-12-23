"""User story 2: cost and price. Expected numbers were worked out by hand from the spreadsheet.

600 g chicken x 0.014 = 8.40; 1000 g potato x 0.006 = 6.00; 2 tbsp butter = 28.5 g x 0.04 = 1.14; 200 g cream = 4.50.
Total 20.04, six portions: 3.34 each. Minimum 3.34 / 0.90 = 3.7111, so 3.72.
Scenarios 3.34 / 0.40 = 8.35, / 0.33 = 10.12, / 0.28 = 11.93, each rounded up to ",90".
"""

import pytest

from sabor.consultant import SaborError

DISH = "escondidinho-de-frango"


def test_cost_and_minimum_match_the_hand_calculation(accepted):
    check = accepted.agent.dish_check("s1", DISH)
    assert (check["custo_ingredientes"], check["custo_por_porcao"]) == ("R$ 20,04", "R$ 3,34")
    assert accepted.agent.price_scenarios("s1", DISH)["preco_minimo"]["valor"] == "R$ 3,72"


def test_the_cost_comes_with_its_math(accepted):
    assert accepted.agent.price_scenarios("s1", DISH)["de_onde_vem_o_custo"] == [
        "Peito de frango: 600 g x R$ 14,00 o quilo = R$ 8,40",
        "Batata: 1 kg x R$ 6,00 o quilo = R$ 6,00",
        "Creme de leite: 200 g x R$ 22,50 o quilo = R$ 4,50",
        "Manteiga: R$ 1,14",
        "Total: R$ 20,04 ÷ 6 porções = R$ 3,34 por porção",
    ]


def test_scenarios_show_fee_net_and_profit(accepted):
    options = accepted.agent.price_scenarios("s1", DISH)["opcoes"]
    assert [o["preco"] for o in options] == ["R$ 8,90", "R$ 10,90", "R$ 12,90"]
    assert options[0] | {"conta": ""} == {
        "nome": "Preço de entrada",
        "preco": "R$ 8,90",
        "taxa_do_app_10": "R$ 0,89",
        "voce_recebe": "R$ 8,01",
        "lucro_por_porcao": "R$ 4,67",
        "ingredientes_no_preco": "38%",
        "conta": "",
        "lucro_da_leva": "R$ 28,02 em 6 porções",
    }


def test_price_comes_only_after_acceptance(table):
    table.escondidinho()
    with pytest.raises(SaborError, match="depois do aceite"):
        table.agent.price_scenarios("s1", DISH)


def test_custom_targets(accepted):
    assert len(accepted.agent.price_scenarios("s1", DISH, [0.35, 0.25])["opcoes"]) == 2
    for targets in ([0.3], [0.3, 0.3], [0.9, 0.3], [0.2, 0.25, 0.3, 0.35]):
        with pytest.raises(SaborError):
            accepted.agent.price_scenarios("s1", DISH, targets)


def test_a_price_can_be_simulated_without_choosing_it(accepted):
    result = accepted.agent.price_scenarios("s1", DISH, prices=[20, "3,50"])
    assert [(o["nome"], o["lucro_por_porcao"]) for o in result["opcoes"]] == [
        ("Cobrando R$ 3,50 (abaixo do mínimo)", "-R$ 0,19"),
        ("Cobrando R$ 20,00", "R$ 14,66"),
    ]
    assert "nada foi salvo" in result["simulacao"]
    assert "price" not in accepted.store.read()["dishes"][DISH]
    for wrong in ({"prices": [1, 2, 3, 4]}, {"prices": [0]}, {"prices": [5], "targets": [0.3, 0.4]}):
        with pytest.raises(SaborError):
            accepted.agent.price_scenarios("s1", DISH, **wrong)


def test_one_cent_below_the_minimum_is_below_the_minimum(accepted):
    accepted.says("quero 3,71")
    with pytest.raises(SaborError, match=r"abaixo do mínimo de R\$ 3,72"):
        accepted.agent.price_choose("s1", DISH, "3,71", "quero 3,71")


def test_she_chooses_the_price(accepted):
    accepted.says("vou de 10,90")
    result = accepted.agent.price_choose("s1", DISH, "10,90", "vou de 10,90")
    assert result["preco_escolhido"]["lucro_por_porcao"] == "R$ 6,47"
    assert "gás, embalagem" in result["aviso"]


def test_price_below_the_minimum_needs_insistence(accepted):
    accepted.says("quero vender a 3 reais")
    with pytest.raises(SaborError, match=r"prejuízo de R\$ 0,64") as error:
        accepted.agent.price_choose("s1", DISH, 3, "quero vender a 3 reais")
    assert error.value.payload["preco_minimo"] == "R$ 3,72"
    accepted.asks("A R$ 3,00 você perde R$ 0,64 em cada porção. O mínimo para não perder é R$ 3,72. Quer mesmo assim?")
    accepted.says("eu sei, mas é 3 reais mesmo, só na estreia")
    accepted.agent.price_choose("s1", DISH, 3, "é 3 reais mesmo", insists_below_minimum=True)
    assert accepted.store.read()["dishes"][DISH]["price"]["below_minimum"]


def test_the_model_cannot_insist_for_her_in_the_same_message(accepted):
    """The flag is the model's word. Her insistence only counts after a reply that showed her the loss or the minimum."""
    accepted.asks("Qual desses preços combina mais com você?")
    accepted.says("quero vender a 3 reais")
    with pytest.raises(SaborError, match="ainda não viu"):
        accepted.agent.price_choose("s1", DISH, 3, "quero vender a 3 reais", insists_below_minimum=True)
    assert "price" not in accepted.store.read()["dishes"][DISH]


def test_a_vague_warning_is_not_the_loss(accepted):
    accepted.says("quero vender a 3 reais")
    accepted.asks("Esse preço é baixo demais, viu? Quer mesmo?")
    accepted.says("quero, é 3 reais mesmo")
    with pytest.raises(SaborError, match="ainda não viu") as error:
        accepted.agent.price_choose("s1", DISH, 3, "é 3 reais mesmo", insists_below_minimum=True)
    assert error.value.payload["preco_minimo"] == "R$ 3,72"


def test_the_loss_alone_is_enough_to_insist(accepted):
    accepted.says("quero vender a 3 reais")
    accepted.asks("Nesse preço você paga R$ 0,64 do bolso em cada porção. Quer mesmo?")
    accepted.says("quero sim, é 3 reais")
    accepted.agent.price_choose("s1", DISH, 3, "é 3 reais", insists_below_minimum=True)
    assert accepted.store.read()["dishes"][DISH]["price"]["below_minimum"]


def test_the_model_cannot_choose_for_her(accepted):
    accepted.says("hmm, não sei")
    with pytest.raises(SaborError, match="última mensagem"):
        accepted.agent.price_choose("s1", DISH, 10.9, "pode ser 10,90")


def test_tools_answer_in_less_than_100_ms(accepted):
    from time import perf_counter

    started = perf_counter()
    for _ in range(10):
        accepted.agent.price_scenarios("s1", "escondidinho-de-frango")
    assert (perf_counter() - started) / 10 < 0.1


def test_she_can_see_the_prices_before_deciding(ready):
    """She will not put a dish on the menu without knowing what she earns. Nothing is accepted or saved by looking."""
    before = ready.store.read()
    result = ready.agent.price_scenarios("s1", DISH)
    assert [o["preco"] for o in result["opcoes"]] == ["R$ 8,90", "R$ 10,90", "R$ 12,90"]
    assert "ainda não aceitou" in result["prato_em_conversa"]
    assert "ainda não aceitou" in ready.agent.price_scenarios("s1", DISH, prices=[10])["prato_em_conversa"]
    assert ready.store.read() == before
    ready.says("vou de 10,90")
    with pytest.raises(SaborError, match="depois do aceite"):
        ready.agent.price_choose("s1", DISH, "10,90", "vou de 10,90")


def test_looking_at_prices_does_not_skip_the_kitchen_or_the_shopping(table):
    table.escondidinho()
    table.cream_costs()
    with pytest.raises(SaborError, match="depois do aceite") as kitchen_open:
        table.agent.price_scenarios("s1", DISH)
    assert "forno" in str(kitchen_open.value.payload["pendencias"])


def test_no_prices_without_the_cost_of_what_is_missing(table):
    table.escondidinho()
    table.kitchen_is_ready()
    with pytest.raises(SaborError, match="depois do aceite") as cost_open:
        table.agent.price_scenarios("s1", DISH)
    assert "creme de leite" in str(cost_open.value.payload["pendencias"])


def test_a_refused_dish_has_no_prices(ready):
    ready.says("não quero esse prato")
    ready.agent.dish_decide("s1", DISH, "reject", "não quero esse prato")
    with pytest.raises(SaborError, match="depois do aceite"):
        ready.agent.price_scenarios("s1", DISH)


def test_the_minimum_and_the_limits_of_the_profit_are_always_said(accepted):
    for result in (accepted.agent.price_scenarios("s1", DISH), accepted.agent.price_scenarios("s1", DISH, prices=[10])):
        minimum, profit = result["diga_sempre"]
        assert minimum == "Abaixo de R$ 3,72 você paga para trabalhar."
        assert "gás, embalagem" in profit
    assert "prato_em_conversa" not in result


def test_an_incomplete_cost_says_the_part_already_known(table):
    """Without it the model adds the lines up by itself, and the amount has no source."""
    table.escondidinho()
    table.kitchen_is_ready()
    check = table.agent.dish_check("s1", DISH)  # chicken 8.40 + potato 6.00 + butter 1.14; the cream has no price yet
    assert check["custo_ingredientes"] == "incompleto: falta resolver 1 ingrediente. O que já tem preço soma R$ 15,54"
    assert check["custo_por_porcao"] == "incompleto: falta resolver 1 ingrediente"


def test_the_lowest_price_is_explained_without_a_division(accepted):
    lowest = accepted.agent.price_scenarios("s1", DISH)["preco_minimo"]
    assert lowest["valor"] == "R$ 3,72"  # 3,34 ÷ 0,90, rounded up
    assert lowest["conta"] == "De R$ 3,72 você recebe R$ 3,35, que só paga os ingredientes."
