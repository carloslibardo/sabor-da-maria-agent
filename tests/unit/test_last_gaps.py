"""The clear answers that the battery of 2026-12-24 saw refused, and the unclear ones beside them that must stay refused."""

from __future__ import annotations

import time
from decimal import Decimal
from pathlib import Path

import pytest

from sabor import catalog, recipe, weighed
from sabor.checks import SaborError
from sabor.proof import Heard, Refusal, accepts, chose_price, confirms, said_price
from sabor.text import money_in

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
        "14,90 é pouco", "R$ 14,90 é muito pouco, moça", "17,90 é muito", "20,90 é demais", "14,90 tá pouco", "É pouco 14,90", "14,90 vai ficar pouco",
        "Ver 14,90", "Testar 14,90", "14,90 amanhã", "6,81", "4,11", "9,51", "A 6,81", "Esse de 6,81", "o de 9,51",
    ],
)  # fmt: skip
def test_what_is_not_a_choice_among_the_prices_takes_nothing(asked, said):
    refusal = accepts(heard(said, asked), DISH)
    assert refusal and not refusal.soft


@pytest.mark.parametrize(
    "shown",
    [
        SCENARIOS,
        "R$ 14,90: você lucra R$ 4,11 por porção\nR$ 17,90: você lucra R$ 6,81 por porção\nR$ 20,90: você lucra R$ 9,51 por porção\n\n"
        "De R$ 17,90 você recebe R$ 16,11. Tirando os R$ 9,30 de ingredientes, sobram R$ 6,81. Abaixo de R$ 10,34 você paga para trabalhar.\n\n",
        "| Preço | Você lucra |\n|---|---|\n| R$ 14,90 | R$ 4,11 |\n| R$ 17,90 | R$ 6,81 |\n| R$ 20,90 | R$ 9,51 |\n\n",
        "- **R$ 14,90**: sobra R$ 4,11\n- **R$ 17,90**: sobra R$ 6,81\n- **R$ 20,90**: sobra R$ 9,51\n\n",
        "Dá para vender a R$ 14,90, R$ 17,90 ou R$ 20,90. Nessa ordem, você lucra R$ 4,11, R$ 6,81 ou R$ 9,51.\n\n",
        "Vendendo a R$ 14,90, sobram R$ 4,11; a R$ 17,90, sobram R$ 6,81; a R$ 20,90, sobram R$ 9,51.\n\n",
    ],
    ids=["sentence", "lines", "table", "bold", "list", "selling"],
)
def test_a_price_is_one_of_the_offered_and_never_a_profit(shown):
    asked = shown + "Por qual desses preços você quer colocar o bife acebolado no cardápio?"
    for price in ("14,90", "17,90", "20,90"):
        value = Decimal(price.replace(",", "."))
        assert accepts(heard(price, asked), DISH) is None
        assert chose_price(heard(price, asked), value, DISH) is None
    for profit in ("4,11", "6,81", "9,51"):
        assert accepts(heard(profit, asked), DISH)
        assert chose_price(heard(profit, asked), Decimal(profit.replace(",", ".")), DISH)


WHICH = " Por qual desses preços você quer vender?"


@pytest.mark.parametrize(
    "shown, said, price",
    [
        ("R$ 14,90 lucra R$ 4,11 e R$ 17,90 lucra R$ 6,81.", "Pode ser R$ 17,90", "17.90"),
        (
            "R$ 14,90 (lucro de R$ 4,11), R$ 17,90 (lucro de R$ 6,81), R$ 20,90 (lucro de R$ 9,51).",
            "Quero R$ 17,90, moça",
            "17.90",
        ),
        ("O preço fica em R$ 14,90 ou R$ 17,90. Antes você falou em cobrar R$ 20,00.", "R$ 17,90", "17.90"),
        ("O mínimo é R$ 14,90, mas eu cobraria R$ 17,90.", "Pode ser R$ 14,90", "14.90"),
        ("Sem contar o gás e a embalagem, R$ 14,90 dá R$ 4,11 e R$ 17,90 dá R$ 6,81.", "14,90", "14.90"),
        ("R$ 17,90 lucra R$ 6,81 e R$ 14,90 lucra R$ 4,11.", "Pode ser R$ 14,90", "14.90"),
        ("R$ 17,90 (lucro de R$ 6,81) ou R$ 14,90 (lucro de R$ 4,11).", "14,90", "14.90"),
        ("Abaixo de R$ 14,90 você perde dinheiro. Eu cobraria R$ 14,90 ou R$ 17,90.", "14,90", "14.90"),
        ("O preço mínimo dá R$ 14,90.", "14,90", "14.90"),
        ("Dá para vender a R$ 14,90 ou R$ 17,90, e o lucro muda.", "14,90", "14.90"),
    ],
)
def test_a_price_told_in_the_same_sentence_as_a_profit_is_still_a_price(shown, said, price):
    assert chose_price(heard(said, shown + WHICH), Decimal(price), DISH) is None


@pytest.mark.parametrize(
    "shown",
    [
        "R$ 14,90 lucra R$ 4,11 e R$ 17,90 lucra R$ 6,81.",
        "Com R$ 14,90 vão R$ 4,11 para o seu bolso. Com R$ 17,90 vão R$ 6,81 para o seu bolso.",
        "Sem contar o gás e a embalagem, R$ 14,90 dá R$ 4,11 e R$ 17,90 dá R$ 6,81.",
        "R$ 14,90 dá lucro de R$ 4,11, R$ 17,90 dá lucro de R$ 6,81.",
        "| Você lucra | Preço |\n|---|---|\n| R$ 4,11 | R$ 14,90 |\n| R$ 6,81 | R$ 17,90 |\n\n",
    ],
)
def test_a_profit_is_never_the_price_however_it_is_told(shown):
    for profit in ("4,11", "6,81"):
        assert chose_price(heard(profit, shown + WHICH), Decimal(profit.replace(",", ".")), DISH)
        assert accepts(heard(profit, shown + OPEN.removeprefix(SCENARIOS)), DISH)
    for price in ("14,90", "17,90"):
        assert chose_price(heard(price, shown + WHICH), Decimal(price.replace(",", ".")), DISH) is None


@pytest.mark.parametrize("asked", [OPEN, OPEN_YES])
def test_a_price_waved_away_does_not_reach_the_second_reading(asked):
    refusal = accepts(heard("Deixa 14,90 pra lá", asked), DISH)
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


MARMITA = "Marmita de frango ao molho com arroz e feijão"
WHICH_MARMITA = SCENARIOS + (
    "A marmita completa entra no cardápio no lugar do frango sozinho. Por qual desses preços você quer colocar?"
)
ORDER = "Então coloca a marmita de frango com arroz e feijão por R$ 14,90, moça."
PRAISE = " Acho bom, fica um preço justo pra mim e pro cliente. Obrigada pela ajuda!"


def test_an_order_with_the_dish_and_the_price_takes_both():
    order = heard(ORDER, WHICH_MARMITA)
    assert accepts(order, MARMITA) is None
    assert chose_price(order, Decimal("14.90"), MARMITA) is None
    assert chose_price(order, Decimal("17.90"), MARMITA)


@pytest.mark.parametrize("quote", [ORDER, ORDER + PRAISE])
def test_i_think_it_is_good_beside_the_order_is_not_a_doubt(quote):
    """What she really said in a recorded conversation. At most, the second reading looks at it."""
    order = Heard("s", 1, quote, ORDER + PRAISE, asked=WHICH_MARMITA)
    refusal = accepts(order, MARMITA)
    assert refusal is None or refusal.soft
    assert chose_price(order, Decimal("14.90"), MARMITA) is None


@pytest.mark.parametrize(
    "said",
    [
        "Acho bom",
        "Acho bom, moça",
        "Acho bom, mas vou pensar",
        "Acho bom esperar",
        "Acho bom, talvez eu coloque",
        "Coloca a marmita, acho bom, mas antes quero ver a lista",
        "Quero, acho",
        "Acho que coloca a marmita",
        "Não coloca a marmita, acho bom",
        "Coloca a marmita? Acho bom, não sei",
    ],
)
def test_i_think_it_is_good_alone_or_with_a_doubt_is_still_no_yes(said):
    refusal = accepts(heard(said, WHICH_MARMITA), MARMITA)
    assert refusal and not refusal.soft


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


HOW_MANY = ["Quantas bocas do fogão acendem?", "Quantas bocas acendem?", "E quantas bocas acendem hoje?"]


@pytest.mark.parametrize("asked", HOW_MANY)
@pytest.mark.parametrize(
    ("said", "value"),
    [
        ("Hoje acendem só 2 bocas", 2), ("Só 2", 2), ("Hoje acendem só 2", 2), ("Acendem 3", 3), ("as 4 bocas acendem", 4),
        ("hoje só acende uma", 1),
    ],
)  # fmt: skip
def test_the_burners_that_light_answer_how_many_light(said, value, asked):
    assert burners(said, value, asked) is None


@pytest.mark.parametrize("asked", HOW_MANY)
@pytest.mark.parametrize(
    ("said", "value"),
    [
        ("Hoje acendem só 2 bocas", 4), ("não sei, acho que 2", 2), ("a receita usa 3", 3), ("4 e uma num acende", 4), ("tinha 4", 4),
    ],
)  # fmt: skip
def test_another_count_a_doubt_and_a_past_do_not_answer_how_many_light(said, value, asked):
    assert burners(said, value, asked)


# ------------------------------------------------------------ a page that glues amount, unit, name and note

GLUED = [  # the line as the page of a real recipe reached the model, the ingredient, the amount and the line as the model wrote it
    ("500gcarne moídapatinho ou acém", "carne moída", 500, "g", "500 g carne moída patinho ou acém"),
    ("1cebolapicada", "cebola", 1, "un", "1 cebola picada"),
    ("3dentesalhopicados", "alho", 3, "dentes", "3 dentes alho picados"),
    ("2colheres de sopaazeite ou óleo", "azeite", 2, "colher de sopa", "2 colheres de sopa azeite ou óleo"),
    ("300gpresuntoem fatias", "presunto", 300, "g", "300 g presunto em fatias"),
    ("400gmuçarelaem fatias", "muçarela", 400, "g", "400 g muçarela em fatias"),
    ("680gmolho de tomate2 sachês ou caixinhas de 340 g", "molho de tomate", 680, "g", "680 g molho de tomate"),
    ("1xícaraágua240 ml", "água", 1, "xícara", "1 xícara água (240 ml)"),
    ("1,5kgbatatadescascada", "batata", 1.5, "kg", "1,5 kg batata descascada"),
]
PAGE = (
    "Lasanha\nRende 6 porções\nIngredientes\n" + "\n".join(f"- {line[0]}" for line in GLUED) + "\nModo de preparo\nMonte e asse."
)


def difference(page, line, name, quantity, unit):
    return recipe._difference(line, name, Decimal(str(quantity)), unit, page)


@pytest.mark.parametrize(("glued", "name", "quantity", "unit", "spaced"), GLUED)
def test_a_glued_line_agrees_as_it_is_and_with_its_spaces(glued, name, quantity, unit, spaced):
    """Seen in the battery of 2026-12-24: both ways were refused, and the same recipe was registered up to six times."""
    assert difference(PAGE, glued, name, quantity, unit) == ""
    assert difference(PAGE, spaced, name, quantity, unit) == ""


@pytest.mark.parametrize("written", [0, 4], ids=["glued", "spaced"])
def test_no_glued_line_is_said_to_be_missing(written):
    ingredients = [{"name": line[1], "source_text": line[written]} for line in GLUED]
    assert recipe.left_out(PAGE, ingredients) == []
    assert recipe.left_out(PAGE, ingredients[1:]) == [GLUED[0][0]]  # what is missing is still told


@pytest.mark.parametrize(("glued", "name", "quantity", "unit", "spaced"), GLUED)
def test_a_wrong_amount_on_a_glued_line_is_still_told(glued, name, quantity, unit, spaced):
    for line in (glued, spaced):
        assert "a página diz" in difference(PAGE, line, name, quantity * 7, unit)


@pytest.mark.parametrize(
    ("page", "line", "name", "quantity", "unit"),
    [
        ("13ovos", "3 ovos", "ovo", 3, "un"),
        ("1,5kgbatata", "15 kg batata", "batata", 15, "kg"),
        ("15kgbatata", "1,5 kg batata", "batata", 1.5, "kg"),
        ("1 1/2xícaraleite", "11/2 xícara leite", "leite", 5.5, "xícara"),
        ("5garrafaságua", "5 g", "água", 5, "g"),
        ("500gcarne moída", "500 g carne de porco", "carne", 500, "g"),
        ("Leia: 500gcarne moída", "500 g carne moída", "carne moída", 500, "g"),
        ("300 g pimentão", "300 g pimenta", "pimenta", 300, "g"),
        ("300g pimentão picado", "300 g pimenta", "pimenta", 300, "g"),
    ],
)
def test_a_line_that_the_glued_page_does_not_have_is_still_refused(page, line, name, quantity, unit):
    assert difference(page, line, name, quantity, unit) == "não achei esta linha na página"


def test_a_package_is_never_read_as_grams():
    assert "a página diz" in difference("5garrafasleite", "5garrafasleite", "leite", 5, "g")


# ------------------------------------------------------------ four burners that all work, and a "mas" about something else

FOUR = (
    "Quantas bocas do fogão você consegue usar ao mesmo tempo?\n\nE quantos minutos você costuma ter para cozinhar de cada vez?"
)
CONFIRM_FOUR = "Esse jeito em etapas funciona para você?\n\nE me confirma: das 4 bocas, quantas você pode usar ao mesmo tempo?"
COUNT_ON_FOUR = "Posso contar com as 4 bocas ligadas ao mesmo tempo?\n\nO gás e a luz dão conta de cozinhar mais esta semana?"
TOGETHER = "quantas bocas do fogão você liga juntas?"


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        (FOUR, "Tenho 4 bocas no fogão e todas funcionam, mas uso só uma para essa panela."),
        (FOUR, "Tenho 4 bocas no fogão e todas funcionam, mas uso só uma pra essa receita."),
        (
            CONFIRM_FOUR,
            "Das 4 bocas, posso usar todas ao mesmo tempo, todas funcionam. Mas parar e religar a carne eu não sei se dá certo.",
        ),
        (
            COUNT_ON_FOUR,
            "Sim, posso usar as 4 bocas ao mesmo tempo, todas funcionam."
            " Mas o gás está cheio e a luz aguenta, então cozinhar essa semana não é problema.",
        ),
        (TOGETHER, "4 bocas, todas juntas."),
        (TOGETHER, "São 4 bocas, todas juntas, todas funcionam"),
    ],
)
def test_four_burners_stay_four_when_the_rest_is_about_something_else(asked, said):
    assert burners(said, 4, asked) is None
    assert burners(said, 5, asked)


@pytest.mark.parametrize("asked", [FOUR, CONFIRM_FOUR, COUNT_ON_FOUR, TOGETHER])
@pytest.mark.parametrize(
    "said",
    [
        "Tenho 4 bocas, mas uma não funciona",
        "Tenho 4 bocas no fogão, mas uso só 3",
        "Tenho 4 bocas no fogão, mas só 2 funcionam",
        "Tenho 4 bocas no fogão, mas uma é fraquinha",
        "Tenho 4 bocas no fogão e todas funcionam, mas uso só uma",
        "Tenho 4 bocas no fogão, mas uso só uma porque para essa panela as outras não prestam",
        "Tenho 4 bocas no fogão. Mas é velho e queima tudo",
        "Tenho 4 bocas no fogão. Mas não sei se dá certo",
        "Tenho 4 bocas no fogão. Mas ligar todas eu não sei se dá certo",
        "Tenho 4 bocas no fogão. Mas a chama para a carne eu não sei se dá certo",
        "Tenho 4 bocas no fogão. Mas a carne nas 4 bocas eu não sei se dá certo",
        "Tenho 4 bocas no fogão. Mas parar e religar a carne eu não sei se dá certo, uma boca apaga",
        "Tenho 4 bocas, mas esquentar tudo junto não sei se dá certo",
        "Tenho 4 bocas, mas esquentar nas quatro de uma vez não sei se dá certo",
        "Tenho 4 bocas. Mas dividir as quatro não sei se dá certo",
        "Tenho 4 bocas. Mas desligar uma eu não sei se dá certo",
        "Tenho 4 bocas, mas esquentar várias panelas não sei se dá certo",
        "Tenho 4 bocas, mas esquentar ambas não sei se dá certo",
        "Tenho 4 bocas, mas esquentar na de trás não sei se dá certo",
        "Tenho 4 bocas, mas esquentar na grande não sei se dá certo",
        "Tenho 4 bocas, mas religar não sei se dá certo",
        "Tenho 4 bocas, mas parar a de trás não sei se dá certo",
        "Tenho 4 bocas e todas funcionam, mas só uso duas para comida, as outras são do café",
        "Tenho 4 bocas e todas funcionam, mas uso só duas pra panela, as outras estão ocupadas",
        "Tenho 4 bocas e todas funcionam, mas uso só duas pra essa panela, as outras estão ocupadas",
    ],
)
def test_a_mas_about_the_stove_still_counts(asked, said):
    assert burners(said, 4, asked)


GAS = "O gás e a luz dão conta de cozinhar mais esta semana?"


def gas_lasts(said: str, quote: str = ""):
    answer = confirms(heard(said, GAS, quote), catalog.subject("gas", "gás"), "yes", None)
    return answer if isinstance(answer, Refusal) else None


@pytest.mark.parametrize(
    "said",
    [
        "O gás está cheio e a luz aguenta, então cozinhar essa semana não é problema.",
        "O gás está cheio, cozinhar não vai ser problema",
    ],
)
def test_not_a_problem_is_not_a_problem(said):
    assert gas_lasts(said, said.split(" e a luz")[0].split(",")[0]) is None


@pytest.mark.parametrize(
    "said",
    [
        "O gás está cheio, mas cozinhar essa semana é problema",
        "O gás está cheio, a luz não é problema, mas o gás está acabando",
        "O gás está cheio, o problema não é a luz, é o gás que vaza",
        "O gás está cheio, não é problema se acabar",
        "O gás está cheio, não vai ser problema se a gente trocar",
        "O gás está cheio, não é problema a gente trocar amanhã",
        "O gás está cheio, não é problema mesmo que acabe",
    ],
)
def test_a_real_problem_with_the_gas_still_counts(said):
    assert gas_lasts(said, "O gás está cheio")


# ------------------------------------------------------------ "acho um preço justo para o pote de bolo", and a kWh explained
CAKE = "Bolo de pote de chocolate com cobertura"
WHICH_CAKE = (
    "Com R$ 8,90 você lucra R$ 3,01. Com R$ 9,90, R$ 3,91. Com R$ 10,90, R$ 4,81.\n\n"
    "Quer colocar o Bolo de pote de chocolate com cobertura no cardápio, e por qual desses preços?"
)


@pytest.mark.parametrize(
    "whom",
    ["para o pote de bolo com cobertura", "para o bolo", "pro bolo", "pra esse prato", "para este bolo de pote", "pra mim"],
)
def test_a_fair_price_for_this_dish_is_praise_and_goes_to_the_second_reading(whom):
    """The first one is what she said in a recorded conversation, where a clear yes was refused for good."""
    order = heard(f"Pode ser R$ 8,90, minha filha. Acho um preço justo {whom}. Coloca aí no cardápio.", WHICH_CAKE)
    refusal = accepts(order, CAKE)
    assert refusal is None or refusal.soft
    assert chose_price(order, Decimal("8.90"), CAKE) is None


@pytest.mark.parametrize(
    "said",
    [
        "Acho um preço justo para quem tem dinheiro. Coloca aí no cardápio.",
        "Acho um preço justo para o strogonoff. Coloca aí no cardápio.",
        "Acho um preço justo para outro prato. Coloca aí no cardápio.",
        "Acho um preço justo para vender no centro. Coloca aí no cardápio.",
        "Acho um preço justo para o bolo, mas vou pensar.",
        "Não acho um preço justo para o bolo. Coloca aí no cardápio.",
        "Acho um preço justo para o bolo, não sei se quero.",
        "Acho um preço justo para o bolo.",
    ],
)
def test_a_fair_price_for_something_else_or_beside_a_doubt_stays_refused(said):
    refusal = accepts(heard(said, WHICH_CAKE), CAKE)
    assert refusal is not None and not refusal.soft


def test_the_energy_question_says_what_a_kwh_is():
    """She was asked for "os kWh" and nobody told her what that is."""
    from sabor import overheads

    assert "o consumo do mês, um número que vem escrito na conta" in overheads._ASK[overheads.ENERGY]
    skill = " ".join((ROOT / "skills/precificacao-delivery/SKILL.md").read_text(encoding="utf-8").split())
    assert "diga que kWh é o consumo do mês, um número que vem escrito na conta" in skill


PANCAKE = "Panqueca de carne"
PANCAKE_PRICE = "Então fica R$ 10,90. Posso colocar a panqueca de carne no cardápio?"
CLOSED_PRICE = "Posso deixar o preço da porção fechado em R$ 10,90?"
YES_AND_PACKAGING = (
    "Pode colocar sim, moça. R$ 10,90 está bom. Então é isso, a panqueca de carne no cardápio. "
    "Ah, e eu vou ver aqui as embalagens e o gás pra não ficar no prejuízo."
)
YES_AND_BILL_LATER = "Pode deixar fechado, moça, R$ 10,90 por porção. Depois eu vejo a conta da embalagem e do gás com você."


@pytest.mark.parametrize(
    "said, asked",
    [
        (YES_AND_PACKAGING, PANCAKE_PRICE),
        (YES_AND_BILL_LATER, CLOSED_PRICE),
        ("Pode ser R$ 10,90. Depois vejo a luz.", CLOSED_PRICE),
        ("Vou ver a conta do gás depois. Fechado em R$ 10,90.", CLOSED_PRICE),
    ],
)
def test_packaging_and_gas_left_for_later_do_not_undo_the_price_she_chose(said, asked):
    """The first two are what she said in a recorded conversation, where the price was refused four times."""
    assert chose_price(heard(said, asked), Decimal("10.90"), PANCAKE) is None


@pytest.mark.parametrize(
    "said",
    [
        "R$ 10,90 está bom. Mas depois eu vejo.",
        "R$ 10,90 está bom. Depois eu vejo o preço.",
        "R$ 10,90 está bom. Depois eu vejo isso com você.",
        "R$ 10,90 está bom. Vou ver o gás e te falo o preço.",
        "R$ 10,90 está bom. Primeiro vou ver a embalagem.",
        "R$ 10,90 está bom. Antes vou ver a conta do gás.",
        "R$ 10,90 está bom. Mas vou ver a embalagem.",
        "R$ 10,90 está bom. Vou ver a embalagem e o gás e depois decido.",
        "R$ 10,90 está bom. Vou ver se a embalagem cabe nesse valor.",
        "R$ 10,90 está bom, vou ver a embalagem.",
        "R$ 10,90. Depois eu vejo a conta da embalagem.",
        "Depois eu vejo a conta da embalagem e do gás.",
        "Pode ser R$ 10,90. Vou pensar. Depois eu vejo a embalagem.",
        "Pode ser R$ 10,90. Calma, vou ver a conta da embalagem agora.",
        "Pode ser R$ 10,90. Calma aí, moça, vou ver a conta do gás.",
        "Pode ser R$ 10,90. Vou ver a conta do gás.",
        "R$ 10,90 pode dar prejuízo. Depois eu vejo a conta do gás.",
        "Pode ser R$ 10,90 se a conta fechar. Depois eu vejo a conta do gás.",
        "Sim, a embalagem custa R$ 10,90. Depois eu vejo a conta do gás.",
    ],
)
def test_a_price_still_open_is_not_chosen(said):
    assert isinstance(chose_price(heard(said, CLOSED_PRICE), Decimal("10.90"), PANCAKE), Refusal)


# ------------------------------------------------------------ the oven and the burners asked together

OVEN_AND_BURNERS = "Você tem forno que funcione bem?\n\nQuantas bocas do fogão acendem?"


def has_oven(said: str, asked: str = OVEN_AND_BURNERS):
    answer = confirms(heard(said, asked), catalog.subject("forno", "forno"), "yes", None)
    return answer if isinstance(answer, Refusal) else None


@pytest.mark.parametrize(
    "said",
    [
        "Tenho 4", "Só uso 2", "Tenho só uma", "4", "Quatro", "Tenho duas funcionando", "4, isso mesmo", "Tenho uma que acende",
        "Tenho uma boa", "4, tenho certeza", "Uso 4, posso usar todas", "Só 2, dá certo",
    ],
)  # fmt: skip
def test_a_number_answers_the_burners_and_not_the_oven(said):
    assert has_oven(said)


@pytest.mark.parametrize(
    "said", ["Sim", "Tenho sim", "Sim, tenho 4", "Tenho um bom", "Tenho, 4", "Funciona bem, uso 4", "Tenho um, uso 4"]
)
def test_a_yes_beside_the_number_still_answers_the_oven(said):
    assert has_oven(said) is None


@pytest.mark.parametrize(
    "said", ["Tenho um, funciona bem", "Tenho um só, funciona bem", "Tenho só um", "Tenho um velho mas funciona"]
)
def test_one_in_the_masculine_is_the_oven_and_never_a_burner(said):
    assert has_oven(said) is None
    burners = confirms(heard(said, OVEN_AND_BURNERS), catalog.subject("bocas", "bocas do fogão"), "yes", 1)
    assert isinstance(burners, Refusal)


def test_a_number_still_answers_the_oven_when_no_count_was_asked():
    assert has_oven("Tenho um", "Você tem forno que funcione bem?") is None


def test_how_many_portions_is_not_a_question_about_the_burners():
    asked = "Você faz algum prato no fogão?\n\nQuantas porções rende? E tem forno que funcione?"
    assert has_oven("Tenho, 4", asked) is None
    assert has_oven("Rende 4. O forno funciona bem", asked) is None


# ------------------------------------------------------------ "creme de leite" has only common words, and it is still another item


SHRIMP = "camarão limpo"
LESS = "Dá para comprar menos de 1 kg de camarão limpo?"
SHRIMP_PRICE = ("Quanto custa o quilo do camarão limpo?", "O quilo do camarão limpo tá R$ 89,90")
SHE_CAN = (LESS, "Dá sim, eles pesam na hora")
CREAM = ("Quanto de creme de leite vai na receita, em gramas ou ml?", "São 2 caixinhas de 200 g cada, então dá 400 g no total")


def shrimp(*talk, name=SHRIMP, others=("camarão limpo", "moranga", "creme de leite", "cebola")):
    at = talk.index(SHRIMP_PRICE)
    return weighed.said_how_sold(list(talk), at, Decimal(1000), "g", (), name, others, Decimal("89.90"))


def test_the_boxes_of_cream_are_not_packages_of_shrimp():
    refusal = shrimp(CREAM, SHRIMP_PRICE)
    assert "ainda não disse" in refusal.problem and "pacote de" not in refusal.problem
    assert shrimp(CREAM, SHRIMP_PRICE, SHE_CAN) is None


CREAM_FIRST = (  # word for word from a battery of 2026-12-25
    "As 2 caixinhas de creme de leite dão 400 g no total, certo?\n\nE o camarão limpo: qual é o preço e o tamanho que estão na etiqueta onde você compra?",
    "Isso, são 2 caixinhas de 200 g, dá 400 g no total. O camarão limpo custa R$ 89,90 o quilo.",
)
WEIGHED = (
    "Onde você compra, dá para levar só 500 g de camarão?",
    "Dá sim, moça! No meu peixeiro eu peço 500 g de camarão limpo, ele pesa na hora.",
)


def after_the_cream(first, *later):
    return weighed.said_how_sold(
        [first, *later], 0, Decimal(1000), "g", (), SHRIMP, ("moranga", "creme de leite", "cebola"), Decimal("89.90")
    )


def test_she_answers_about_the_cream_first():
    refusal = after_the_cream(CREAM_FIRST)
    assert "ainda não disse" in refusal.problem and "pacote de" not in refusal.problem
    assert after_the_cream(CREAM_FIRST, WEIGHED) is None
    assert after_the_cream(CREAM_FIRST, SHE_CAN) is None


@pytest.mark.parametrize(
    "asked, said, size",
    [
        (CREAM_FIRST[0], "São 2 caixinhas de 200 g. O camarão limpo custa R$ 89,90 o quilo, em pacote fechado de 400 g", "400"),
        (CREAM_FIRST[0], "São 2 caixinhas. Vem em pacote fechado de 500 g. O camarão limpo custa R$ 89,90 o quilo", "500"),
        (CREAM_FIRST[0], "Pacote fechado de 500 g, e são 2 caixinhas de 200 g. O camarão limpo custa R$ 89,90 o quilo", "500"),
        (
            "Qual é o preço do camarão limpo? E as caixinhas de creme de leite?",
            "Vem em caixa de 800 g. O camarão limpo custa R$ 89,90 o quilo",
            "800",
        ),
        (
            "Qual é o preço do camarão limpo e como ele vem?",
            "Vem em caixa de 800 g. O camarão limpo custa R$ 89,90 o quilo",
            "800",
        ),
    ],
)
def test_her_package_of_shrimp_is_still_heard_beside_that(asked, said, size):
    assert f"{size} g" in after_the_cream((asked, said)).problem
    assert after_the_cream((asked, said), ("ok", "certo")) is not None


@pytest.mark.parametrize(
    "asked, said",
    [
        WEIGHED,
        (LESS, WEIGHED[1]),
        (
            "Seu peixeiro pesa exatamente os 500 g que você pede, sem pacote fechado?",
            "Não, moça, ele não manda pacote fechado. No meu peixeiro eu peço 500 g de camarão limpo e ele pesa na hora, na minha frente.",
        ),
    ],
)
def test_what_she_asks_for_at_the_counter_is_not_a_package(asked, said):
    refusal = shrimp(SHRIMP_PRICE, (asked, said))
    assert refusal is None or "pacote de 500 g" not in refusal.problem


@pytest.mark.parametrize(
    "said, words",
    [
        ("Eu peço o pacote de 500 g de camarão limpo", "pacote de 500 g"),
        ("Eu peço 500 g de camarão limpo, que vem em pacote fechado de 500 g", "pacote de 500 g"),
        ("Eu peço no mínimo 500 g de camarão limpo", "pacote de 500 g"),
        ("Eu peço 500 g de camarão limpo", "ainda não disse"),
    ],
)
def test_but_a_package_or_a_minimum_that_she_asks_for_still_counts(said, words):
    assert words in shrimp(SHRIMP_PRICE, ("Como o camarão limpo é vendido?", said)).problem


def test_each_one_with_its_own_package():
    refusal = shrimp(SHRIMP_PRICE, ("ok", "O creme de leite vem em caixinha de 200 g. O camarão vem em pacote fechado de 400 g"))
    assert "pacote de 400 g" in refusal.problem and "200" not in refusal.problem


@pytest.mark.parametrize(
    "asked, said",
    [
        ("O camarão e o creme de leite vêm em pacote de quantos gramas?", "Pacotes de 400 g"),
        ("Usa creme de leite. O camarão vem em pacote de quantos gramas?", "400 g, fechado"),
        ("Quanto de creme de leite tem a caixinha, em gramas? E o camarão, vem em pacote?", "Vem em pacote de 400 g"),
        ("ok", "Vem em pacote fechado de 400 g"),
        (LESS, "Não, só vem em pacote fechado de 400 g"),
    ],
)
def test_the_package_of_shrimp_still_counts_beside_the_cream(asked, said):
    assert "pacote de 400 g" in shrimp(CREAM, SHRIMP_PRICE, SHE_CAN, (asked, said)).problem


def test_a_yes_about_the_cream_is_not_about_the_shrimp():
    about_cream = ("Dá para comprar menos de 1 kg de creme de leite?", "Dá sim, eles pesam na hora")
    assert shrimp(SHRIMP_PRICE, about_cream) is not None


# ------------------------------------------------------------ the second review of 2026-12-24
GAINS = "R$ 14,90 lucra R$ 4,11.\nR$ 17,90 lucra R$ 6,81.\n\n"


@pytest.mark.parametrize(
    "asked, said",
    [
        (GAINS + "Por quanto você quer vender?\nR$ ____", "Pode ser R$ 14,90"),
        ("R$ quanto você quer cobrar?\nEu iria de R$ 14,90 ou R$ 17,90.", "R$ 14,90"),
        ("R$ 14,90 ou R$ 17,90?\nOutro valor? Me diga:\nR$", "14,90"),
    ],
)
def test_a_line_with_the_money_sign_and_no_amount_is_not_a_price(asked, said):
    assert chose_price(heard(said, asked), Decimal("14.90"), DISH) is None
    chose_price(heard("A mais barata", asked), Decimal("14.90"), DISH)  # must not raise
    accepts(heard("A mais barata", asked), DISH)


@pytest.mark.parametrize(
    "asked, price",
    [
        ("Que tal R$ 14,90 para você começar?", "14.90"),
        ("Já com a taxa, R$ 14,90 ou R$ 17,90." + WHICH, "17.90"),
        ("Já contando a taxa: R$ 14,90, R$ 17,90 ou R$ 20,90." + WHICH, "17.90"),
        ("Para o cliente, a marmita custaria R$ 14,90 ou R$ 17,90." + WHICH, "17.90"),
        ("A marmita custa R$ 14,90 ou R$ 17,90 para o cliente." + WHICH, "14.90"),
        ("Eu sugiro R$ 14,90 para você começar, ou R$ 17,90 se quiser mais folga." + WHICH, "14.90"),
        ("Com R$ 17,90 você lucra R$ 6,81 e R$ 14,90 deixa R$ 4,11." + WHICH, "14.90"),
        ("R$ 17,90, R$ 14,90 ou R$ 12,90 no almoço\nR$ 20,90 ou R$ 19,90 no jantar\n" + WHICH, "14.90"),
        ("| | R$ 14,90 | R$ 17,90 |\n|---|---|---|\n| Lucro | R$ 4,11 | R$ 6,81 |\n\n" + WHICH, "17.90"),
    ],
)
def test_a_price_beside_words_about_her_or_the_fee_is_still_a_price(asked, price):
    said = f"Pode ser R$ {price.replace('.', ',')}"
    assert chose_price(heard(said, asked), Decimal(price), DISH) is None


@pytest.mark.parametrize(
    "shown, profits",
    [
        ("- R$ 14,90 → R$ 4,11\n- R$ 17,90 → R$ 6,81\n\n", ("4,11", "6,81")),
        ("- R$ 14,90: R$ 4,11\n- R$ 17,90: R$ 6,81\n\n", ("4,11", "6,81")),
        ("- R$ 14,90 - R$ 4,11\n- R$ 17,90 - R$ 6,81\n\n", ("4,11", "6,81")),
        ("Com R$ 14,90, fica R$ 4,11 pra você. Com R$ 17,90, fica R$ 6,81.", ("4,11", "6,81")),
        ("R$ 14,90 rende R$ 4,11 por porção e R$ 17,90 rende R$ 6,81.", ("4,11", "6,81")),
        ("Com R$ 14,90 você fica com R$ 4,11 para você, e com R$ 17,90 são R$ 6,81 para você.", ("4,11", "6,81")),
        ("| | R$ 14,90 | R$ 17,90 |\n|---|---|---|\n| Lucro | R$ 4,11 | R$ 6,81 |\n\n", ("4,11", "6,81")),
        ("| | Opção 1 | Opção 2 |\n|---|---|---|\n| Preço | R$ 14,90 | R$ 17,90 |\n| Lucro | R$ 4,11 | R$ 6,81 |\n\n", ("4,11", "6,81")),
        ("| Preço | Lucro |\n|---|---|\n| R$ 14,90 | R$ 4,11 |\n\n", ("4,11",)),
        ("Com R$ 14,90, tirando os ingredientes e a taxa, R$ 4,11.", ("4,11",)),
    ],
)  # fmt: skip
def test_a_profit_told_with_an_arrow_or_a_sideways_table_is_not_a_price(shown, profits):
    for profit in profits:
        for said in (profit, f"Pode ser R$ {profit}"):
            assert chose_price(heard(said, shown + WHICH), Decimal(profit.replace(",", ".")), DISH), said
    assert chose_price(heard("14,90", shown + WHICH), Decimal("14.90"), DISH) is None


def test_the_cheapest_of_a_sideways_table_is_the_cheapest_price():
    asked = "| | R$ 14,90 | R$ 17,90 |\n|---|---|---|\n| Lucro | R$ 4,11 | R$ 6,81 |\n\n" + WHICH
    assert chose_price(heard("A mais barata", asked), Decimal("14.90"), DISH) is None
    assert chose_price(heard("A mais barata", asked), Decimal("4.11"), DISH)


PAN = "Você tem panela de pressão e se sente tranquila usando?\n\nQuantas bocas do fogão você pode usar ao mesmo tempo?"
FRYER = "Você tem air fryer?\n\nQuantas bocas do fogão você pode usar ao mesmo tempo?"


def has_tool(said: str, asked: str, key: str):
    answer = confirms(heard(said, asked), catalog.subject(key, key), "yes", None)
    return answer if isinstance(answer, Refusal) else None


def uses_burners(said: str, asked: str, count: int):
    answer = confirms(heard(said, asked), catalog.subject("bocas", "bocas do fogão"), "yes", count)
    return answer if isinstance(answer, Refusal) else None


@pytest.mark.parametrize("asked, key", [(PAN, "panela_de_pressao"), (FRYER, "air_fryer")])
@pytest.mark.parametrize("said", ["Tenho uma, funciona bem", "Tenho uma sim", "Tenho uma sim, uso sempre", "Tenho uma"])
def test_one_in_the_feminine_is_the_tool_when_the_tool_is_feminine(asked, key, said):
    assert has_tool(said, asked, key) is None
    assert uses_burners(said, asked, 1)


def test_the_burners_told_after_the_tool_still_count():
    assert has_tool("Tenho uma sim, uso 4", PAN, "panela_de_pressao") is None
    assert uses_burners("Tenho uma sim, uso 4", PAN, 4) is None


@pytest.mark.parametrize("said", ["Tenho só uma", "Só tenho uma"])
def test_only_one_could_be_the_tool_or_the_burner_and_proves_neither(said):
    assert has_tool(said, PAN, "panela_de_pressao")
    assert uses_burners(said, PAN, 1)


def test_one_that_lights_is_a_burner_and_a_bare_one_answers_the_count():
    for said in ("Tenho uma que acende", "Uma"):
        assert has_tool(said, PAN, "panela_de_pressao")
        assert uses_burners(said, PAN, 1) is None
    assert uses_burners("Tenho uma", OVEN_AND_BURNERS, 1) is None


@pytest.mark.parametrize(
    "said",
    ["Tenho e funciona bem, uso 4", "Tenho e funciona, 4", "Tá funcionando, uso 4", "Funciona muito bem, uso 4", "É novo, uso 4"],
)
def test_a_yes_in_more_words_before_the_number_answers_the_oven(said):
    assert has_oven(said) is None
    assert uses_burners(said, OVEN_AND_BURNERS, 4) is None


@pytest.mark.parametrize(
    ("said", "asked", "most"),
    [
        ("Tenho, 4", OVEN_AND_BURNERS, 4),
        ("Tenho 4 que acendem", OVEN_AND_BURNERS, 4),
        ("Tenho uma que pega", PAN, 1),
        ("Tenho 4, uma não acende", OVEN_AND_BURNERS, 3),
        ("Tenho 4 bocas, uma apagou", OVEN_AND_BURNERS, 3),
        ("Tenho uma, as outras 3 queimaram", PAN, 1),  # "as outras" says the one is a burner, not the pan
        ("Tenho 3 que não acendem", OVEN_AND_BURNERS, 0),
    ],
)
def test_the_most_burners_a_short_answer_proves(said, asked, most):
    assert uses_burners(said, asked, most + 1)
    if most:
        assert uses_burners(said, asked, most) is None


OFFER = "Quer colocar o bife acebolado no cardápio?"


@pytest.mark.parametrize("said", ["Quero esse, deixa a lasanha pra lá", "Aceito. Deixei as dúvidas pra lá"])
def test_leaving_something_else_does_not_undo_her_yes(said):
    assert accepts(heard(said, OFFER), DISH) is None


@pytest.mark.parametrize("said", ["Pode colocar, moça. A conta do gás deixa pra lá.", "Sim, deixa o medo pra lá"])
def test_leaving_something_else_is_never_a_hard_no(said):
    refusal = accepts(heard(said, OFFER), DISH)
    assert refusal is None or refusal.soft


@pytest.mark.parametrize(
    "said",
    [
        "Deixa pra lá", "Sim, não, deixa pra lá", "Sim... deixa isso pra lá", "Quero, deixa esse prato pra lá", "Sim, deixa o bife pra lá",
        "Quero. Deixa essa ideia pra lá", "Sim, mas deixa o cardápio pra lá", "Pode, deixa ele pra lá", "O bife deixa pra lá",
    ],
)  # fmt: skip
def test_leaving_this_dish_is_a_hard_no(said):
    refusal = accepts(heard(said, OFFER), DISH)
    assert refusal and not refusal.soft


@pytest.mark.parametrize("said", ["Deixa 14,90 pra lá", "14,90 deixa pra lá", "Deixa pra lá 14,90"])
def test_leaving_the_price_is_a_hard_no_in_any_order(said):
    refusal = accepts(heard(said, OPEN_YES), DISH)
    assert refusal and not refusal.soft


GAS_ONLY = "O gás dá conta de cozinhar mais esta semana?"


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, não é problema o gás acabar", "Dá sim, não é problema pedir outro", "Dá sim, não é problema pra trocar",
        "Dá sim, não é problema comprar outro", "Dá sim, não é problema chamar o moço do gás",
    ],
)  # fmt: skip
def test_not_a_problem_to_get_more_gas_does_not_say_it_lasts(said):
    assert isinstance(confirms(heard(said, GAS_ONLY), catalog.subject("gas", "gás"), "yes", None), Refusal)


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, não é problema",
        "Dá sim, não é problema nenhum",
        "Dá sim, não é problema pra mim",
        "Dá sim, não é problema cozinhar",
    ],
)
def test_not_a_problem_alone_still_says_it_lasts(said):
    assert not isinstance(confirms(heard(said, GAS_ONLY), catalog.subject("gas", "gás"), "yes", None), Refusal)


@pytest.mark.parametrize(
    "name, asked, said",
    [
        ("peixe", "Dá para comprar menos de 1 kg do peixe, para o molho com creme de leite?", "Não, só pacote fechado de 400 g"),
        ("peixe", "o peixe e o creme de leite vêm em pacote de quantos gramas?", "Pacotes de 400 g"),
        (SHRIMP, "ok", "Olhei lá: o camarão limpo e o creme de leite vêm em pacote fechado de 400 g"),
        (SHRIMP, "ok", "Já tenho o creme de leite, e lá só vem em pacote fechado de 400 g"),
        (SHRIMP, "Para pôr com o creme de leite, vem em pacote de quantos gramas?", "400 g, fechado"),
    ],
)
def test_the_closed_package_counts_when_the_cream_is_in_the_sentence(name, asked, said):
    price = (f"Quanto custa o quilo do {name}?", f"O quilo do {name} tá R$ 89,90")
    can = (f"Dá para comprar menos de 1 kg do {name}?", "Dá sim, eles pesam na hora")
    others = (name, "creme de leite", "arroz")
    assert weighed.said_how_sold([price, can], 0, Decimal(1000), "g", (), name, others, Decimal("89.90")) is None
    refusal = weighed.said_how_sold([price, can, (asked, said)], 0, Decimal(1000), "g", (), name, others, Decimal("89.90"))
    assert refusal and "400 g" in refusal.problem


def test_the_box_of_cream_after_the_shrimp_is_bought_is_not_of_the_shrimp():
    said = "Já comprei o camarão limpo e o creme de leite vem em caixinha fechada de 200 g"
    assert shrimp(SHRIMP_PRICE, SHE_CAN, ("ok", said)) is None


@pytest.mark.parametrize(
    "asked, said, right, wrong",
    [
        ("O pacote é R$ 5,00 e 50 centavos é a tampa, certo?", "Certo, sim", "5.00", "5.50"),
        ("E o pacote, quanto custa?", "R$ 15,00 e 50 centavos", "15.50", "15.00"),
        ("O pacote é R$ 15,00 e 50 centavos, certo?", "Certo, sim", "15.50", "15.00"),
        ("E o pacote, quanto custa?", "R$ 15,00 e 50 centavos da sacola", "15.00", "15.50"),
    ],
)
def test_the_cents_of_something_else_are_not_part_of_the_price(asked, said, right, wrong):
    heard = Heard("s1", 0, said, said, asked)
    assert said_price(heard, Decimal(right)) is None
    assert said_price(heard, Decimal(wrong)) is not None


# ------------------------------------------------------------ the last review: rules made narrower

BURNERS_ONLY = "Quantas bocas do fogão você pode usar ao mesmo tempo?"


@pytest.mark.parametrize(
    "said, count",
    [
        ("Tenho 4 que acendem mal", 4),
        ("Tenho 4 que pegam mal", 4),
        ("Tenho 4 que acendem com dificuldade", 4),
        ("Tenho 4 que acendem quando querem", 4),
        ("Tenho 4 que acendem às vezes", 4),
        ("Tenho 4 que acendiam", 4),
        ("Tenho 2 que acendem de 4", 4),
        ("Queimaram, 2", 2),
        ("Falharam, 2", 2),
        ("Pifaram, 2", 2),
        ("Pararam, 2", 2),
        ("Faltam, 2", 2),
    ],
)
def test_burners_that_light_badly_or_burned_out_are_not_counted(said, count):
    assert uses_burners(said, BURNERS_ONLY, count)


@pytest.mark.parametrize(
    "said", ["Tenho 4 que acendem", "Tenho 4 que acendem bem", "Tenho 4 que pegam direitinho", "Tenho, 4", "Sim, 4"]
)
def test_burners_that_light_well_are_counted(said):
    assert uses_burners(said, BURNERS_ONLY, 4) is None


@pytest.mark.parametrize("name", [SHRIMP, "peixe", "carne moída", "queijo"])
@pytest.mark.parametrize(
    "said",
    [
        "Dá sim. O creme de leite que não, só caixinha fechada de 200 g",
        "Dá sim. O creme de leite que não, só pacote fechado de 200 g",
        "Dá, com o creme de leite não dá",
    ],
)
def test_a_yes_about_the_item_and_a_no_about_the_cream_is_a_yes(name, said):
    price = (f"Quanto custa o quilo do {name}?", f"O quilo do {name} tá R$ 89,90")
    talk = [price, (f"Dá para comprar menos de 1 kg de {name}?", said)]
    others = (name, "creme de leite", "arroz")
    assert weighed.said_how_sold(talk, 0, Decimal(1000), "g", (), name, others, Decimal("89.90")) is None


@pytest.mark.parametrize("name", [SHRIMP, "peixe", "carne moída", "queijo"])
@pytest.mark.parametrize(
    "said",
    [
        "Do creme de leite, só tem caixinha fechada de 200 g",
        "Do creme de leite, só tem pacote fechado de 200 g",
        "O creme de leite eu vi lá, vem em caixinha fechada de 200 g",
        "Creme de leite é em caixinha: não vendem menos que 200 g",
        "Já olhei o creme de leite, a caixa inteira tem 200 g",
    ],
)
def test_the_closed_box_of_the_cream_stays_with_the_cream(name, said):
    price = (f"Quanto custa o quilo do {name}?", f"O quilo do {name} tá R$ 89,90")
    can = (f"Dá para comprar menos de 1 kg do {name}?", "Dá sim, eles pesam na hora")
    others = (name, "creme de leite", "arroz")
    assert weighed.said_how_sold([price, can, ("ok", said)], 0, Decimal(1000), "g", (), name, others, Decimal("89.90")) is None


@pytest.mark.parametrize(
    "said",
    [
        "Já tenho o creme de leite, só vem em pacote fechado de 400 g",
        "Já vi o creme de leite, e lá só vem em pacote fechado de 400 g",
        "Já comprei o creme de leite. Só vendem pacote fechado de 400 g",
    ],
)
def test_a_new_statement_after_the_cream_is_of_the_item(said):
    refusal = shrimp(SHRIMP_PRICE, SHE_CAN, ("ok", said))
    assert refusal and "400 g" in refusal.problem


@pytest.mark.parametrize(
    "asked, price",
    [
        ("O escondidinho custaria R$ 14,90 ou R$ 17,90." + WHICH, "17.90"),
        ("Contando a taxa e os ingredientes, R$ 14,90 ou R$ 17,90." + WHICH, "17.90"),
        ("Já contando os ingredientes, R$ 14,90 ou R$ 17,90." + WHICH, "17.90"),
        ("Pagando os ingredientes, o gás e a taxa, R$ 14,90 ou R$ 17,90." + WHICH, "17.90"),
        ("A marmita custa R$ 14,90 para quem compra." + WHICH, "14.90"),
        ("R$ 17,90 deixa mais lucro, R$ 14,90 deixa menos." + WHICH, "14.90"),
        ("De R$ 20,90 → R$ 17,90 na estreia." + WHICH, "17.90"),
        ("- R$ 17,90 - R$ 14,90 se for no almoço\n- R$ 20,90 - R$ 19,90 se for no almoço\n" + WHICH, "14.90"),
        ("| Opção | Valor | Sobra |\n|---|---|---|\n| Entrada | R$ 14,90 | R$ 4,11 |\n| Mais lucro | R$ 17,90 | R$ 6,81 |\n\n" + WHICH, "17.90"),
        (
            "| Opção | O cliente paga | Você recebe | Lucro |\n|---|---|---|---|\n| Entrada | R$ 14,90 | R$ 13,41 | R$ 4,11 |\n"
            "| Lucro maior | R$ 17,90 | R$ 16,11 | R$ 6,81 |\n\n" + WHICH,
            "17.90",
        ),
    ],
)  # fmt: skip
def test_a_clear_price_in_these_words_is_saved(asked, price):
    for said in (price.replace(".", ","), f"Pode ser R$ {price.replace('.', ',')}"):
        assert chose_price(heard(said, asked), Decimal(price), DISH) is None, said


@pytest.mark.parametrize(
    "asked, amount",
    [
        ("O cliente paga R$ 14,90 e cada porção custa R$ 9,30." + WHICH, "9.30"),
        ("O cliente gosta e a marmita custa R$ 9,30, com preço de R$ 14,90." + WHICH, "9.30"),
        ("A marmita custa R$ 9,30 e o cliente paga R$ 14,90." + WHICH, "9.30"),
        ("O escondidinho custa R$ 9,30 e sai por R$ 14,90." + WHICH, "9.30"),
        ("O escondidinho custaria R$ 9,30 para fazer. O preço seria R$ 14,90." + WHICH, "9.30"),
        ("O escondidinho te custaria R$ 9,30. O preço seria R$ 14,90." + WHICH, "9.30"),
        ("Descontando a taxa, R$ 13,41. O preço seria R$ 14,90." + WHICH, "13.41"),
        ("São R$ 4,11 para você investir em cada marmita de R$ 14,90." + WHICH, "4.11"),
        ("| Opção | Valor | Sobra |\n|---|---|---|\n| Entrada | R$ 14,90 | R$ 4,11 |\n| Mais lucro | R$ 17,90 | R$ 6,81 |\n\n" + WHICH, "4.11"),
    ],
)  # fmt: skip
def test_a_cost_or_what_is_left_is_not_saved_as_the_price(asked, amount):
    for said in (amount.replace(".", ","), f"Pode ser R$ {amount.replace('.', ',')}"):
        assert chose_price(heard(said, asked), Decimal(amount), DISH), said


@pytest.mark.parametrize(
    "said, value",
    [
        ("R$ 4,00 e 50 centavos a caixinha", "4.50"),
        ("R$ 4,00 e 50 centavos o pacote", "4.50"),
        ("R$ 4,00 e 50 centavos o quilo", "4.50"),
        ("R$ 4,00 e 50 centavos pelo pacote", "4.50"),
        ("R$ 65,00 e 10 centavos dos seus R$ 80,00", "65.10"),
        ("R$ 65,00 e 10 centavos de folga", "65.10"),
        ("R$ 65,00 e 10 centavos do seu orçamento", "65.10"),
    ],
)
def test_the_cents_before_the_package_or_the_budget_are_of_the_same_amount(said, value):
    assert Decimal(value) in money_in(said)


@pytest.mark.parametrize("said", ["R$ 5,00 e 50 centavos é a tampa", "R$ 15,00 e 50 centavos da sacola"])
def test_the_cents_of_another_thing_stay_apart(said):
    assert not {Decimal("5.50"), Decimal("15.50")} & money_in(said)


@pytest.mark.parametrize(
    "rest",
    [
        "botar outro", "mandar trazer", "resolver", "repor", "conseguir outro", "o bujão acabar", "algum comprar outro",
        "nenhum botar outro", "pra mim comprar outro",
    ],
)  # fmt: skip
def test_not_a_problem_to_do_something_about_the_gas_does_not_say_it_lasts(rest):
    said = f"Dá sim, não é problema {rest}"
    assert isinstance(confirms(heard(said, GAS_ONLY), catalog.subject("gas", "gás"), "yes", None), Refusal)


@pytest.mark.parametrize(
    "said", ["Tenho uma, as outras queimaram", "Tenho uma, as outras 3 queimaram", "Tenho uma só", "Tenho uma apenas"]
)
def test_one_beside_the_others_is_not_the_pressure_cooker(said):
    assert has_tool(said, PAN, "panela_de_pressao")


def test_not_a_problem_at_the_end_of_a_sentence_is_no_denial():
    said = "O forno assa bem. O fogão tem 4 bocas, então umas duas ao mesmo tempo não é problema nenhum. Me manda a lista então."
    assert not isinstance(confirms(heard(said, "Seu forno funciona?"), catalog.subject("forno", "forno"), "yes", None), Refusal)
    assert not isinstance(
        confirms(heard("Dá sim, não é problema. Me manda a lista", GAS_ONLY), catalog.subject("gas", "gás"), "yes", None), Refusal
    )


@pytest.mark.parametrize("start", ["Não é problema", "Tenho, não é problema", "Não é problema nenhum", "Sem problema"])
@pytest.mark.parametrize("rest", ["nenhuma das duas funciona", "nenhuma funciona"])
def test_none_of_them_after_not_a_problem_is_a_no(start, rest):
    asked = "Você tem panela de pressão que funcione?"
    said = f"{start}, {rest}"
    pan = catalog.subject("panela_de_pressao", "panela de pressão")
    assert isinstance(confirms(heard(said, asked), pan, "yes", None), Refusal)


@pytest.mark.parametrize("rest", ["nenhum desses eu quero", "nenhum dos dois eu quero"])
@pytest.mark.parametrize("start", ["Não é problema nenhum", "Não é problema", "Sem problema"])
def test_none_of_the_dishes_after_not_a_problem_is_not_accepted(start, rest):
    assert accepts(heard(f"{start}, {rest}", "Quer colocar o escondidinho no cardápio?"), DISH)


def test_no_oven_works_is_no_oven():
    assert has_oven("Não é problema, nenhum forno aqui funciona", "Você tem forno que funcione bem?")


@pytest.mark.parametrize(
    "said",
    [
        "Comprei 1 caixinha de creme de leite. Na peixaria só vende pacote fechado de 400 g",
        "Comprei a caixinha de creme de leite, e lá só vem em pacote fechado de 400 g",
        "O creme de leite já tá aqui, e só vem em pacote fechado de 400 g",
        "Comprei 1 creme de leite. Na peixaria só vende pacote fechado de 400 g",
        "Tenho 2 caixinhas de creme de leite. Só vendem pacote fechado de 400 g",
        "O creme de leite é caixinha, mas na peixaria só vende pacote fechado de 400 g",
        "A caixinha de creme de leite tá R$ 4,50. Na peixaria só vende pacote fechado de 400 g",
        "O creme de leite é de caixinha. Na peixaria só tem pacote fechado de 400 g",
        "Vi a caixinha de creme de leite no mercado. Na peixaria só vende pacote fechado de 400 g",
        "O creme de leite é caixinha, mas o peixeiro só vende pacote fechado de 400 g",
        "O creme de leite tá R$ 4,50, mas o peixeiro só vende pacote fechado de 400 g",
        "O creme de leite tá R$ 4,50. Na peixaria só vende caixa fechada de 400 g",
        "O creme de leite é caixinha, mas no supermercado só vende pacote fechado de 400 g",
        "A caixinha de creme de leite tá R$ 4,50, e o resto só vem em pacote fechado de 400 g",
        "O creme de leite é caixinha. Já na peixaria só vende pacote fechado de 400 g",
        "O creme de leite é caixinha, mas na peixaria é caixa fechada de 400 g",
        "O creme de leite tá R$ 4,50, e na banca do Zé só tem pacote fechado de 400 g",
        "O creme de leite tá R$ 4,50, só que eles só vendem pacote fechado de 400 g",
    ],
)
def test_the_box_of_cream_she_has_does_not_hide_the_package_of_the_item(said):
    refusal = shrimp(SHRIMP_PRICE, SHE_CAN, ("ok", said))
    assert refusal and "pacote" in refusal.problem


@pytest.mark.parametrize(
    "asked, said",
    [
        ("Já comprou tudo?", "Só o creme de leite. Na peixaria só vende pacote fechado de 400 g"),
        ("Já comprou tudo?", "Só o creme de leite. O peixeiro só vende caixa fechada de 2 kg"),
        ("O que falta comprar?", "O creme de leite. E na peixaria só vende pacote fechado de 400 g"),
        ("O que você já tem em casa?", "O creme de leite. Na peixaria só vende o quilo fechado"),
        ("Já comprou tudo?", "O creme de leite não, mas na peixaria só vende pacote fechado de 400 g"),
    ],
)
def test_the_name_of_the_cream_alone_does_not_hide_the_package_of_the_shop(asked, said):
    refusal = shrimp(SHRIMP_PRICE, SHE_CAN, (asked, said))
    assert refusal and "pacote" in refusal.problem


@pytest.mark.parametrize(
    "said",
    [
        "Do creme de leite, só tem caixinha fechada de 200 g",
        "Do creme de leite, só tem caixinha fechada de 200g",
        "Já o creme de leite não, vem em caixinha fechada",
    ],
)
def test_the_box_of_the_cream_is_still_of_the_cream(said):
    assert not shrimp(SHRIMP_PRICE, SHE_CAN, ("ok", said))


def test_a_very_long_number_does_not_stop_the_agent():
    start = time.monotonic()
    assert not weighed._STILL_THE_CREAM.fullmatch("1" * 60 + " x")
    assert time.monotonic() - start < 1


@pytest.mark.parametrize(
    "asked, price",
    [
        ("O preço seria R$ 14,90 para você atrair clientes, ou R$ 17,90 para lucrar mais." + WHICH, "14.90"),
        ("Ficaria R$ 14,90 para você oferecer no almoço." + WHICH, "14.90"),
        ("Eu colocaria R$ 14,90 para você ganhar freguesia." + WHICH, "14.90"),
        ("O preço seria R$ 14,90 para você colocar no iFood." + WHICH, "14.90"),
        ("Já descontando a taxa, R$ 14,90 ou R$ 17,90." + WHICH, "17.90"),
        ("Já descontando a taxa, R$ 14,90 ou R$ 17,90. O preço de R$ 17,90 deixa mais folga." + WHICH, "14.90"),
        ("Já com a taxa, R$ 14,90 ou R$ 17,90. O preço mínimo é R$ 10,33." + WHICH, "14.90"),
        ("Para o cliente, a porção custaria R$ 14,90 ou R$ 17,90." + WHICH, "17.90"),
        ("Já com a taxa, R$ 14,90 ou R$ 17,90. O preço da concorrência é R$ 22,90." + WHICH, "14.90"),
        ("Contando a taxa, R$ 14,90. Se quiser mais folga, o preço seria R$ 17,90." + WHICH, "14.90"),
        ("Na estreia, de R$ 20,90 → R$ 17,90." + WHICH, "17.90"),
        ("O escondidinho sai de R$ 20,90 → R$ 17,90." + WHICH, "17.90"),
    ],
)
def test_a_price_with_what_it_is_for_is_saved(asked, price):
    for said in (price.replace(".", ","), f"Pode ser R$ {price.replace('.', ',')}"):
        assert chose_price(heard(said, asked), Decimal(price), DISH) is None, said


@pytest.mark.parametrize(
    "asked, amount",
    [
        ("- Preço de R$ 14,90 → R$ 4,11\n- Preço de R$ 17,90 → R$ 6,81\n" + WHICH, "4.11"),
        ("O escondidinho custaria R$ 9,30. O preço seria R$ 14,90." + WHICH, "9.30"),
        ("Contando os ingredientes, R$ 9,30. O preço seria R$ 14,90." + WHICH, "9.30"),
        ("R$ 17,90 dá mais lucro, R$ 6,81 fica com você." + WHICH, "6.81"),
        ("Descontando a taxa, R$ 13,41. O preço seria R$ 14,90." + WHICH, "13.41"),
        ("Contando os ingredientes e a taxa, R$ 9,30. O preço seria R$ 14,90." + WHICH, "9.30"),
        ("- Na estreia, preço de R$ 14,90 → R$ 4,11" + WHICH, "4.11"),
        ("- A partir de R$ 14,90 → R$ 4,11\n- A partir de R$ 17,90 → R$ 6,81\n" + WHICH, "4.11"),
        ("- R$ 14,90 → R$ 4,11 no almoço\n- R$ 17,90 → R$ 6,81 no almoço\n" + WHICH, "4.11"),
    ],
)
def test_a_cost_is_not_the_price_when_the_price_is_told_too(asked, amount):
    for said in (amount.replace(".", ","), f"Pode ser R$ {amount.replace('.', ',')}"):
        assert chose_price(heard(said, asked), Decimal(amount), DISH), said


@pytest.mark.parametrize("package", ["a garrafa", "a bandeja", "o saco", "o maço", "a peça", "o kg"])
def test_the_cents_before_any_package_are_of_its_price(package):
    assert Decimal("4.50") in money_in(f"R$ 4,00 e 50 centavos {package}")


@pytest.mark.parametrize("said", ["R$ 65,00 e 10 centavos do dinheiro", "R$ 65,00 e 10 centavos a menos"])
def test_the_cents_of_the_money_left_are_of_the_same_amount(said):
    assert Decimal("65.10") in money_in(said)


@pytest.mark.parametrize("other", ["da caixa", "do pacote de sacola"])
def test_the_cents_of_another_package_stay_apart(other):
    assert Decimal("15.50") not in money_in(f"R$ 15,00 e 50 centavos {other}")


# ------------------------------------------------------------ "então as 2 da panqueca cabem": what the dish takes, on a stove with four


@pytest.mark.parametrize(
    "said",
    [
        "Posso deixar as 4 bocas acesas ao mesmo tempo, então as 2 da panqueca não são problema nenhum",
        "Posso deixar as 4 bocas acesas ao mesmo tempo, então as 2 bocas da panqueca não são problema",
        "Posso usar as 4 bocas ao mesmo tempo, então as 2 da panqueca cabem",
        "Posso usar as 4 bocas ao mesmo tempo, então as duas do escondidinho cabem tranquilo",
    ],
)
def test_the_burners_of_the_dish_that_fit_do_not_limit_the_stove(said):
    assert burners(said, 4) is None
    assert burners(said, 5)


@pytest.mark.parametrize(
    "said",
    [
        "Posso deixar as 4 bocas acesas ao mesmo tempo, mas as 2 da frente são fracas",
        "O fogão tem 4 bocas, mas as 2 da panqueca não funcionam",
        "O fogão tem 4 bocas, então as 2 da frente não são problema",
        "O fogão tem 4 bocas, só 2 funcionam, então as 2 da panqueca cabem",
        "O fogão tem 4 bocas, uma queimou, então as 2 da panqueca cabem",
        "O fogão tem 4 bocas, então as 2 da panqueca cabem, mas uma não acende",
        "Acho que posso usar as 4 bocas, então as 2 da panqueca cabem",
        "As 2 da panqueca cabem",
    ],
)
def test_a_weak_or_broken_burner_still_counts_beside_the_dish(said):
    assert burners(said, 4)


def quoted_burners(said: str, quote: str, value: int):
    answer = confirms(heard(said, BURNERS, quote), catalog.subject("bocas", "bocas do fogão"), "yes", value)
    return answer if isinstance(answer, Refusal) else None


def test_the_words_the_agent_quoted_from_a_long_answer_are_enough():
    said = (
        "Funciona sim! Tenho batedor de arame e peneira. Eu mesma bato a massa à mão, sem problema. E posso deixar as 4 bocas "
        "acesas ao mesmo tempo, então as 2 da panqueca não são problema nenhum. Quanto custa a panqueca por porção?"
    )
    assert quoted_burners(said, "posso deixar as 4 bocas acesas ao mesmo tempo", 4) is None
    assert quoted_burners(said, "posso deixar as 4 bocas acesas ao mesmo tempo", 5)
    weak = "Posso deixar as 4 bocas acesas ao mesmo tempo, mas as 2 da frente são fracas."
    assert quoted_burners(weak, "Posso deixar as 4 bocas acesas ao mesmo tempo", 4)


@pytest.mark.parametrize(
    "said",
    [
        "Tenho 4 bocas, então as 2 da panqueca cabem. As outras duas não acendem.",
        "Tenho 4 bocas, então as 2 da panqueca não são problema, mais que isso não dá",
        "Tenho 4 bocas, então as 2 da panqueca não são problema, as outras duas estão quebradas",
        "Tenho 4 bocas, então as 2 da panqueca cabem, mais de 2 o gás não aguenta",
        "Tenho 4 bocas, só não dá pra usar todas juntas, então as 2 da panqueca cabem",
        "Tenho 4 bocas, então as 2 da panqueca cabem, as outras ficam pro almoço",
        "O fogão tem 4 bocas, então as 2 da ponta não são problema",
        "Meu fogão tem 4 bocas, então as 2 do cooktop não são problema",
    ],
)
def test_only_a_plain_number_at_the_same_time_sets_the_dish_aside(said):
    assert burners(said, 4)


ALL_FOUR = "Posso usar as 4 bocas ao mesmo tempo"


@pytest.mark.parametrize("quote", [ALL_FOUR, "então as 2 da panqueca cabem"])
@pytest.mark.parametrize(
    "then",
    [
        "Mas só uso 2 por vez.",
        "Quer dizer, só duas acendem.",
        "Falei errado, são 2.",
        "As outras duas não acendem.",
        "Mais que isso não dá.",
        "Na verdade só uso 2 por vez.",
        "Hoje só 2.",
        "Não tenho certeza.",
        "Mas todas juntas não.",
        "Só duas acendem, sabia?",
        "Quanto custa a panqueca? Mas as outras não acendem, tá?",
    ],
)
def test_what_she_says_next_can_take_the_number_back(then, quote):
    told = heard(f"{ALL_FOUR}, então as 2 da panqueca cabem. {then}", BURNERS, quote)
    assert isinstance(confirms(told, catalog.subject("bocas", "bocas do fogão"), "yes", 4), Refusal)


def test_a_later_message_can_take_the_number_back():
    said = f"{ALL_FOUR}, então as 2 da panqueca cabem"
    told = Heard("s1", 1, ALL_FOUR, said, asked=BURNERS, later=("As outras duas não acendem",))
    assert isinstance(confirms(told, catalog.subject("bocas", "bocas do fogão"), "yes", 4), Refusal)


def test_asking_the_price_next_takes_nothing_back():
    said = f"{ALL_FOUR}, então as 2 da panqueca cabem. Quanto custa a panqueca por porção, pelo que você está vendo?"
    assert confirms(heard(said, BURNERS, ALL_FOUR), catalog.subject("bocas", "bocas do fogão"), "yes", 4) is False


def test_the_refused_number_is_asked_again():
    assert "pergunte o número" in burners("tenho fogão sim, somos 3 em casa", 4).fix


# ------------------------------------------------------------ one refused fact takes the whole call with it, and the agent is told

BLENDER = {"fact": "liquidificador", "status": "no", "quote": "Não tenho liquidificador"}
STOVE = {"fact": "bocas do fogão", "status": "yes", "value": 4, "quote": "tenho fogão sim"}


def test_the_refusal_says_that_the_other_facts_were_not_saved(table):
    table.says("Não tenho liquidificador. E tenho fogão sim.")
    with pytest.raises(SaborError) as error:
        table.agent.kitchen_confirm("s1", [BLENDER, STOVE])
    assert table.store.read()["kitchen"] == {}
    assert error.value.payload["fato_recusado"] == "bocas do fogão"
    assert (
        "nada desta chamada foi guardado: envie os outros de novo, sem “bocas do fogão”" in error.value.payload["como_resolver"]
    )
    assert table.agent.kitchen_confirm("s1", [BLENDER])["ok"]
    assert table.store.read()["kitchen"]["liquidificador"]["status"] == "no"


def test_a_refused_workaround_also_says_that_the_facts_were_not_saved(table):
    table.escondidinho()
    table.says("Não tenho liquidificador.")
    way = {"dish_id": "escondidinho", "fact": "forno", "note": "gratinar na frigideira", "quote": "gratino na frigideira"}
    with pytest.raises(SaborError) as error:
        table.agent.kitchen_confirm("s1", [BLENDER], way)
    assert "nada desta chamada foi guardado" in error.value.payload["como_resolver"]
    assert "fato_recusado" not in error.value.payload  # the oven itself was not refused


def test_a_fact_refused_alone_keeps_the_plain_refusal(table):
    table.says("tenho fogão sim")
    with pytest.raises(SaborError) as error:
        table.agent.kitchen_confirm("s1", [STOVE])
    assert "nada desta chamada" not in error.value.payload["como_resolver"]
    assert "fato_recusado" not in error.value.payload
