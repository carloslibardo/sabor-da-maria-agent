"""What she already paid for stays out of the R$ 80.00, whatever happens to the dish."""

import random
from decimal import Decimal

import pytest

from sabor import purchases
from sabor.consultant import SaborError
from sabor.text import norm

DISH = "escondidinho-de-frango"
CHICKEN = "peito de frango"


def money(table):
    return table.agent.menu_summary()["orcamento"]["comprometido"]


def shopping(table):
    return {i["item"]: i["total"] for i in table.agent.menu_summary()["lista_de_compras"]}


def withdraw(table, words="desisti do escondidinho", dish=DISH):
    table.says(words)
    return table.agent.dish_decide("s1", dish, "withdraw", words)


def tells(table, words, *names, yes=True, **extra):
    """She says it once, and the agent calls the tool."""
    table.says(words)
    return table.agent.purchase_done("s1", yes, words, [{"ingredient": n, **extra} for n in names] or None)


def question_of(refusal) -> str:
    """What the tool tells the agent to ask."""
    payload = refusal if isinstance(refusal, dict) else refusal.payload
    fix = payload["como_resolver"]
    return fix.split("“")[1].split("”")[0] if "“" in fix else ""


def agrees(table, ask):
    """She reads the numbers of the question and says yes."""
    table.asks(ask)
    return tells(table, "sim", yes="nenhuma" not in ask)


def bought(table, words, *names, yes=True, **extra):
    """The same, and she says yes when the agent asks if the account that it is about to write is right."""
    try:
        result = tells(table, words, *names, yes=yes, **extra)
    except SaborError as refused:
        if not question_of(refused).endswith("certo?"):
            raise
        return agrees(table, question_of(refused))
    for ask in [question_of(r) for r in result.get("nao_guardei", [])]:
        if ask.endswith("certo?"):
            result = agrees(table, ask)
    return result


def price(table, name, reais, pack=1, unit="kg"):
    words = f"{name} de {pack} {unit} custa {reais} reais"
    table.says(words)
    offer = {"ingredient": name, "pack_quantity": pack, "pack_unit": unit, "price": reais, "source": "maria", "quote": words}
    return table.agent.purchase_quote("s1", [offer])


def count(table, item, quantity, unit, words, **extra):
    table.says(words)
    return table.agent.pantry_update("s1", item, unit, words, stock_quantity=quantity, **extra)


@pytest.fixture
def chicken(table):
    """5 kg in the dish and 2 kg at home: 3 packages of 1 kg, R$ 60.00."""
    table.kitchen_is_ready()
    table.escondidinho(ingredients=[{"name": CHICKEN, "quantity": 5, "unit": "kg"}])
    price(table, CHICKEN, 20)
    table.accepts()
    return table


@pytest.fixture
def pepper(table):
    table.kitchen_is_ready()
    seasoning = {"name": "pimenta-do-reino", "to_taste": True, "source_text": "pimenta-do-reino a gosto"}
    table.escondidinho(ingredients=[{"name": CHICKEN, "quantity": 600, "unit": "g"}, seasoning])
    price(table, "pimenta-do-reino", 6, 50, "g")
    table.accepts()
    return table


# ---------------------------------------------------------------- she gives the dish up after buying


def test_what_she_bought_stays_spent_when_she_gives_up_the_dish(accepted):
    bought(accepted, "comprei o creme de leite", "creme de leite")
    withdraw(accepted)
    assert money(accepted) == "R$ 4,50"


def test_what_she_counted_after_buying_stays_spent_too(chicken):
    count(chicken, CHICKEN, 5, "kg", "comprei o frango, agora tenho 5 kg de frango")
    withdraw(chicken)
    assert money(chicken) == "R$ 60,00"
    assert chicken.agent.pantry_view(search="frango")["itens"][0]["sobra"] == "5 kg"


def test_she_says_in_the_same_message_that_she_had_bought(accepted):
    result = withdraw(accepted, "já comprei o creme de leite, mas desisti do escondidinho")
    assert result["orcamento"]["comprometido"] == "R$ 4,50" and result["alertas"] == []


def test_what_she_told_before_and_nobody_saved_is_asked_about(accepted):
    """An older message may be about a purchase that is already in the account, so it does not charge her on its own."""
    accepted.says("comprei o creme de leite")
    accepted.asks(withdraw(accepted)["pergunte"])
    result = bought(accepted, "sim")
    assert result["orcamento"]["comprometido"] == "R$ 4,50" and result["alertas"] == []


def test_giving_up_before_shopping_gives_the_money_back(accepted):
    result = withdraw(accepted, "não comprei nada ainda, e desisti do escondidinho")
    assert result["orcamento"]["comprometido"] == "R$ 0,00" and result["alertas"] == []


def test_nobody_knows_if_she_bought_so_she_is_asked_until_she_says(accepted):
    result = withdraw(accepted)
    assert "já comprou" in result["pergunte"] and "creme de leite" in result["pergunte"] and "R$ 4,50" in result["pergunte"]
    assert "creme de leite" in accepted.agent.menu_summary()["alertas"][0]
    accepted.new_session()
    assert "creme de leite" in accepted.agent.context()
    accepted.asks("Você já comprou o creme de leite?")
    result = bought(accepted, "sim, já comprei", "creme de leite")
    assert result["orcamento"]["comprometido"] == "R$ 4,50" and result["alertas"] == []


def test_a_no_to_that_question_closes_it(accepted):
    withdraw(accepted)
    accepted.asks("Você já comprou o creme de leite?")
    result = bought(accepted, "não", "creme de leite", yes=False)
    assert result["orcamento"]["comprometido"] == "R$ 0,00" and result["alertas"] == []


def test_the_same_dish_accepted_again_buys_nothing_twice(accepted):
    bought(accepted, "comprei o creme de leite", "creme de leite")
    withdraw(accepted)
    accepted.accepts()
    assert money(accepted) == "R$ 4,50" and shopping(accepted) == {}


def test_a_dish_that_buys_the_same_thing_answers_the_doubt(accepted):
    withdraw(accepted)
    accepted.accepts()
    summary = accepted.agent.menu_summary()
    assert summary["orcamento"]["comprometido"] == "R$ 4,50" and summary["alertas"] == []


def test_money_in_doubt_is_not_spent_on_another_dish(chicken):
    """R$ 60.00 may be gone. A dish of R$ 50.00 waits for her answer, and one of R$ 20.00 does not."""
    withdraw(chicken)
    shrimp = [{"name": "camarão", "quantity": 1, "unit": "kg"}]
    chicken.escondidinho(name="Moqueca", ingredients=shrimp)
    price(chicken, "camarão", 50)
    chicken.kitchen_is_ready()
    with pytest.raises(SaborError) as error:
        chicken.accepts("moqueca")
    pending = error.value.payload["pendencias"]
    assert [b["tipo"] for b in pending] == ["compra_em_duvida"] and "peito de frango" in pending[0]["pergunta"]
    price(chicken, "camarão", 20)
    assert chicken.accepts("moqueca")["ok"]


def test_a_purchase_saved_by_the_old_version_survives_the_withdrawal(accepted):
    with accepted.store.change("old", {}) as state:
        state["dishes"][DISH]["bought"] = {"creme de leite": {**state["offers"]["creme de leite"], "packs": 1}}
    withdraw(accepted)
    assert money(accepted) == "R$ 4,50" and accepted.agent.menu_summary()["alertas"] == []


# ------------------------------------------------------------------- she says what she bought


def test_what_is_bought_leaves_the_list_and_not_the_budget(accepted):
    assert shopping(accepted) == {"creme de leite": "R$ 4,50"}
    before = accepted.agent.dish_check("s1", DISH)["custo_ingredientes"]
    result = bought(accepted, "comprei tudo")
    assert shopping(accepted) == {} and money(accepted) == "R$ 4,50"
    assert result["orcamento"]["ja_comprado"] == ["creme de leite: 1 embalagem(ns), R$ 4,50"]
    assert accepted.agent.dish_check("s1", DISH)["custo_ingredientes"] == before


def test_the_model_knows_what_was_bought_in_another_conversation(accepted):
    bought(accepted, "comprei tudo")
    accepted.new_session()
    assert "Já comprou: creme de leite" in accepted.agent.context()


def test_saying_it_twice_is_one_purchase(accepted):
    for words in ("comprei o creme de leite", "comprei o creme de leite", "já comprei o creme de leite, viu"):
        assert bought(accepted, words, "creme de leite")["ok"]
    assert money(accepted) == "R$ 4,50"


def test_one_more_package_is_one_more_expense(accepted):
    bought(accepted, "comprei o creme de leite", "creme de leite")
    bought(accepted, "comprei mais 2 caixinhas de creme de leite", "creme de leite", packs=2)
    assert money(accepted) == "R$ 13,50"


def test_buying_more_says_nothing_about_the_package_in_doubt(accepted):
    withdraw(accepted)
    result = bought(accepted, "comprei mais 1 caixinha de creme de leite", "creme de leite", packs=1)
    assert result["orcamento"]["comprometido"] == "R$ 4,50" and "creme de leite" in result["pergunte"]


def test_what_she_really_paid_counts_and_not_the_plan(accepted):
    bought(accepted, "comprei o creme de leite, paguei 6 reais", "creme de leite", paid=6)
    assert money(accepted) == "R$ 6,00"


def test_an_amount_she_never_said_is_refused(accepted):
    with pytest.raises(SaborError, match="não disse R"):
        bought(accepted, "comprei o creme de leite", "creme de leite", paid=2)
    with pytest.raises(SaborError, match="não disse o número 3"):
        bought(accepted, "comprei o creme de leite", "creme de leite", packs=3)
    assert money(accepted) == "R$ 4,50" and shopping(accepted)


def test_a_new_price_does_not_change_what_was_paid(accepted):
    bought(accepted, "comprei o creme de leite", "creme de leite")
    accepted.cream_costs("3,00")
    assert money(accepted) == "R$ 4,50"


def test_something_that_no_dish_uses_takes_the_money_too(accepted):
    price(accepted, "palmito", 20, 300, "g")
    bought(accepted, "comprei 1 vidro de palmito", "palmito", packs=1)
    assert money(accepted) == "R$ 24,50"


def test_what_has_no_price_yet_asks_for_one(accepted):
    with pytest.raises(SaborError) as error:
        bought(accepted, "comprei 1 vidro de palmito", "palmito", packs=1)
    assert "purchase_quote" in error.value.payload["como_resolver"]


def test_a_purchase_that_did_not_happen_gives_the_money_back(accepted):
    bought(accepted, "comprei o creme de leite", "creme de leite")
    bought(accepted, "me enganei, não comprei o creme de leite", "creme de leite", yes=False)
    assert money(accepted) == "R$ 4,50" and shopping(accepted) == {"creme de leite": "R$ 4,50"}  # back on the list
    withdraw(accepted, "não comprei nada, desisti do escondidinho")
    assert money(accepted) == "R$ 0,00"


@pytest.mark.parametrize(
    ("asked", "words", "yes"),
    [
        ("", "vou comprar o creme de leite", True),
        ("", "não comprei o creme de leite", True),
        ("", "comprei o creme de leite?", True),
        ("", "se eu comprar o creme de leite amanhã, dá?", True),
        ("", "ainda não comprei o creme de leite", True),
        ("", "comprei o frango", True),
        ("", "comprei tudo, menos o creme de leite", True),
        ("Você quer fazer o escondidinho?", "sim", True),
        ("Você ainda vai comprar o creme de leite?", "sim", True),
        ("Você já comprou a manteiga?", "sim", True),
        ("", "comprei o creme de leite", False),
        ("Já escolheu o preço?", "ainda não", False),
        ("Você já comprou o creme de leite?", "sim", False),
        ("", "não comprei a manteiga", False),
        ("", "não gosto de creme de leite", False),
    ],
)
def test_words_that_do_not_say_it(accepted, asked, words, yes):
    accepted.asks(asked)
    with pytest.raises(SaborError):
        bought(accepted, words, "creme de leite", yes=yes)


@pytest.mark.parametrize(
    ("asked", "words", "yes"),
    [
        ("", "já comprei o creme de leite", True),
        ("", "Fui no mercado e trouxe o creme de leite", True),
        ("", "peguei o creme de leite ontem no mercado", True),
        ("", "o creme de leite já tá comprado", True),
        ("", "fiz as compras", True),
        ("", "voltei do mercado, comprei tudo da lista", True),
        ("", "não achei palmito, mas comprei o creme de leite", True),
        ("Você já comprou o creme de leite?", "sim", True),
        ("Você já comprou o creme de leite?", "já", True),
        ("Já foi ao mercado?", "já fui sim, comprei", True),
        ("", "ainda não comprei o creme de leite", False),
        ("", "não comprei nada", False),
        ("", "não fui no mercado ainda", False),
        ("", "devolvi o creme de leite", False),
        ("Você já comprou o creme de leite?", "ainda não", False),
        ("Você já comprou o creme de leite?", "não", False),
    ],
)
def test_words_that_say_it(accepted, asked, words, yes):
    accepted.asks(asked)
    assert bought(accepted, words, "creme de leite", yes=yes)["ok"]


# --------------------------------------------------------------------- counting the pantry


def test_a_package_a_little_lighter_is_bought(chicken):
    count(chicken, CHICKEN, 4.9, "kg", "comprei o frango, agora tenho 4,9 kg de frango")
    assert money(chicken) == "R$ 60,00" and shopping(chicken) == {}
    assert chicken.agent.dish_check("s1", DISH)["custo_ingredientes"] == "R$ 88,00"
    withdraw(chicken)
    assert money(chicken) == "R$ 60,00"


def test_part_of_the_list_leaves_the_rest_to_buy(chicken):
    count(chicken, CHICKEN, 4, "kg", "comprei 2 kg de frango, agora tenho 4 kg de frango")
    assert money(chicken) == "R$ 60,00" and shopping(chicken) == {CHICKEN: "R$ 20,00"}


def test_another_package_after_a_light_one_is_paid(chicken):
    count(chicken, CHICKEN, 4.9, "kg", "comprei o frango, agora tenho 4,9 kg de frango")
    count(chicken, CHICKEN, 5.9, "kg", "comprei mais um pacote de frango, agora tenho 5,9 kg de frango")
    assert money(chicken) == "R$ 80,00"


def test_finding_words_do_not_erase_a_purchase_that_she_told(chicken):
    count(chicken, CHICKEN, 5, "kg", "comprei o frango, agora tenho 5 kg de frango")
    count(chicken, CHICKEN, 5, "kg", "conferi, sobrou 5 kg de frango na geladeira")
    assert money(chicken) == "R$ 60,00"


def test_a_no_to_another_question_does_not_erase_a_purchase(chicken):
    words = "comprei o frango, agora tenho 5 kg de frango"
    count(chicken, CHICKEN, 5, "kg", words)
    chicken.asks("Já escolheu o preço?")
    chicken.says("ainda não")
    chicken.agent.pantry_update("s1", CHICKEN, "kg", words, stock_quantity=5)
    assert money(chicken) == "R$ 60,00"


def test_what_the_spreadsheet_does_not_list_is_counted_after_shopping(accepted):
    result = count(accepted, "creme de leite", 200, "g", "comprei o creme de leite, agora tenho 200 g de creme de leite")
    assert result["ok"] and money(accepted) == "R$ 4,50" and shopping(accepted) == {}


def test_more_at_home_than_the_list_explains_is_asked_about(accepted):
    result = count(accepted, "creme de leite", 400, "g", "comprei o creme de leite, agora tenho 400 g de creme de leite")
    assert "comprou mais" in result["pergunte"] and money(accepted) == "R$ 4,50"
    result = bought(accepted, "sim, comprei mais 1 caixinha de creme de leite", "creme de leite")
    assert result["orcamento"]["comprometido"] == "R$ 9,00" and result["alertas"] == []


# ------------------------------------------------------------------------- cooked dishes


def test_food_found_at_home_and_cooked_was_never_bought(chicken):
    """The count that explained the chicken is replaced by the one of what is left. It must not turn into a purchase."""
    count(chicken, CHICKEN, 5, "kg", "achei mais frango no freezer, são 5 kg de frango")
    assert money(chicken) == "R$ 0,00"
    count(chicken, CHICKEN, 0, "kg", "fiz o prato e acabou, tenho 0 kg de frango", cooked_dishes=[DISH])
    assert money(chicken) == "R$ 0,00"
    assert chicken.agent.pantry_view(search="frango")["itens"][0]["sobra"] == "0 g"


def test_a_seasoning_that_she_bought_stays_paid_once_it_is_at_home(pepper):
    words = "comprei a pimenta-do-reino, agora tenho pimenta-do-reino em casa"
    pepper.says(words)
    pepper.agent.pantry_update("s1", "pimenta-do-reino", quote=words, has_at_home=True)
    assert money(pepper) == "R$ 6,00"


def test_a_seasoning_on_the_list_that_is_at_home_is_asked_about(pepper):
    words = "tenho pimenta-do-reino em casa"
    pepper.says(words)
    result = pepper.agent.pantry_update("s1", "pimenta-do-reino", quote=words, has_at_home=True)
    assert "já comprou" in result["pergunte"] and money(pepper) == "R$ 0,00"


def test_a_seasoning_of_a_cooked_dish_stays_paid(pepper):
    pepper.says("fiz ontem, rendeu 6 porções")
    pepper.agent.dish_feedback("s1", DISH, "rendeu 6 porções", portions=6)
    pepper.says("tenho pimenta-do-reino em casa")
    pepper.agent.pantry_update("s1", "pimenta-do-reino", quote="tenho pimenta-do-reino em casa", has_at_home=True)
    assert money(pepper) == "R$ 6,00"


def test_a_seasoning_that_ran_out_is_bought_again(pepper):
    words = "comprei a pimenta-do-reino, agora tenho pimenta-do-reino em casa"
    pepper.says(words)
    pepper.agent.pantry_update("s1", "pimenta-do-reino", quote=words, has_at_home=True)
    count(pepper, "pimenta-do-reino", 0, "g", "acabou a pimenta-do-reino")
    assert money(pepper) == "R$ 12,00" and shopping(pepper) == {"pimenta-do-reino": "R$ 6,00"}


def test_packs_of_packaging_on_the_list_stay_when_the_menu_shrinks(accepted):
    """She may have bought the second pack that the bigger menu asked for, so it does not leave the account in silence."""
    with accepted.store.change("test", {}) as state:
        row = {"id": "c1", "pack": "marmita", "name": "marmita", "units": 5, "packs": 1, "price": "4", "off_plan": 0}
        state["kitchen_costs"] = {
            "embalagem": {"marmita": {"name": "marmita", "price": "4", "units": 5, "plan": 0, "enough": False}},
            "embalagem_paga": [row],
        }
    assert money(accepted) == "R$ 12,50"
    withdraw(accepted, "não comprei o creme de leite, e desisti do escondidinho")
    assert money(accepted) == "R$ 8,00" and shopping(accepted) == {"marmita": "R$ 4,00"}


def marmita(table, units, packs=1):
    with table.store.change("test", {}) as state:
        row = {"id": "c1", "pack": "marmita", "name": "marmita", "units": units, "packs": packs, "price": "4", "off_plan": 0}
        state["kitchen_costs"] = {
            "embalagem": {"marmita": {"name": "marmita", "price": "4", "units": units, "plan": 0, "enough": False}},
            "embalagem_paga": [row],
        }


def test_packs_of_packaging_on_the_list_stay_when_the_dish_yields_less(accepted):
    marmita(accepted, units=5)
    accepted.says("fiz ontem, rendeu 4 porções")
    accepted.agent.dish_feedback("s1", DISH, "rendeu 4 porções", portions=4)
    assert money(accepted) == "R$ 12,50"


def test_buying_everything_reminds_that_packaging_is_saved_elsewhere(accepted):
    marmita(accepted, units=5)
    assert "kitchen_costs" in bought(accepted, "comprei tudo")["embalagem"]
    assert "embalagem" not in bought(accepted, "comprei o creme de leite", "creme de leite")


def test_with_only_packaging_left_to_buy_the_refusal_says_where_it_goes(accepted):
    marmita(accepted, units=5)
    bought(accepted, "comprei o creme de leite", "creme de leite")
    withdraw(accepted)
    with accepted.store.change("test", {}) as state:
        state["purchases"] = []
    with pytest.raises(SaborError, match="embalagem") as refused:
        bought(accepted, "comprei tudo")
    assert "kitchen_costs" in str(refused.value.__dict__)


def test_a_bigger_pack_at_home_does_not_hide_what_she_may_have_bought(table):
    """The size she corrects leaves less to buy, and what she may have bought by the old list is asked about."""
    topping = "Cobertura de chocolate"
    table.kitchen_is_ready()
    table.says("tenho 2 potes de cobertura, cada um de 500 g")
    table.agent.pantry_update("s1", topping, "un", "tenho 2 potes de cobertura", stock_quantity=2)
    table.agent.pantry_update("s1", topping, "g", "cada um de 500 g", pack_quantity=500)
    table.escondidinho(ingredients=[{"name": topping, "quantity": 2, "unit": "kg"}])
    price(table, topping, 10, 500, "g")
    table.accepts()
    assert money(table) == "R$ 20,00"
    table.says("ih, errei, o pote de cobertura é de 1 kg")
    result = table.agent.pantry_update("s1", topping, "kg", "é de 1 kg", pack_quantity=1)
    assert money(table) == "R$ 0,00" and "já comprou" in result["pergunte"]
    assert bought(table, "sim, já comprei")["orcamento"]["comprometido"] == "R$ 20,00"


# ------------------------------------------------------------------- any order of events

SHOP = {CHICKEN: (1, "kg", 6), "camarão": (1, "kg", 9), "creme de leite": (200, "g", 2)}
FROM = {"accept": "candidate", "withdraw": "accepted", "cook": "accepted"}


def _act(table, r, kind, item, dish):
    if kind == "accept":
        table.kitchen_is_ready()
        table.says("aceito esse prato")
        table.agent.dish_decide("s1", dish, "accept", "aceito esse prato")
    elif kind == "withdraw":
        if r.random() < 0.5:
            table.new_session()
        withdraw(table, f"desisti de {dish}", dish)
    elif kind == "bought":
        bought(table, f"comprei {item}", item)
        _tells_again(table, item)
    elif kind == "bought more":
        packs = r.randint(1, 3)
        bought(table, f"comprei mais {packs} pacotes de {item}", item, packs=packs)
        _tells_again(table, item, packs=packs)
    elif kind == "count":
        grams = r.choice([0, 400, 1100, 3000])
        shopped = r.choice([False, True])
        key = norm(item)
        in_doubt = purchases.at_risk(purchases.doubts(table.agent.books().state, key))
        count(table, item, grams, "g", f"{f'comprei {item}, ' if shopped else ''}agora tenho {grams} g de {item}")
        books = table.agent.books()
        if shopped and purchases.open_rows(books.state, key):
            _tells_again(table, item, may_ask=True)
            return in_doubt - purchases.at_risk(purchases.doubts(books.state, key))  # she has just said how much she bought
    elif kind == "cook":
        words = f"fiz {dish} ontem, rendeu 6 porções"
        table.says(words)
        table.agent.dish_feedback("s1", dish, words, portions=6)
    return 0


def _tells_again(table, item, may_ask=False, **numbers):
    """The model saves the same message twice: the money and the food stay as they are.

    ``may_ask``: a count that found nothing new saved no purchase, so what she bought is still a question.
    """

    def account():
        books = table.agent.books()
        return books.ledger.spent, purchases.at_risk(purchases.doubts(books.state)), books.ledger.available(item)

    before = account()
    try:
        table.agent.purchase_done("s1", True, table.history[-1]["content"], [{"ingredient": item, **numbers}])
    except SaborError as refused:
        if not (may_ask and "pergunte" in str(refused.__dict__)):
            raise AssertionError(f"{table.history[-1]}: {refused}") from refused
    assert account() == before, table.history[-1]


@pytest.mark.parametrize("seed", range(12))
def test_no_order_of_events_loses_money(table, seed):
    """She never says that she did not buy, so what was spent, with what is in doubt, never goes down."""
    r = random.Random(seed)
    table.kitchen_is_ready()
    for name, (pack, unit, reais) in SHOP.items():
        price(table, name, reais, pack, unit)
    for name in ("Moqueca", "Bobó"):
        amounts = [{"name": n, "quantity": r.choice([300, 1200, 2500]), "unit": "g"} for n in r.sample(list(SHOP), 2)]
        table.escondidinho(name=name, ingredients=amounts)
    done = []
    for _ in range(12):
        books = table.agent.books()
        before = books.ledger.spent + purchases.at_risk(purchases.doubts(books.state))
        fits = {k: [d for d, x in books.state["dishes"].items() if x["status"] == s] for k, s in FROM.items()}
        kind = r.choice([k for k in fits if fits[k]] * 2 + ["bought", "bought more", "count"])
        item, dish = r.choice(list(SHOP)), r.choice(fits.get(kind) or ["moqueca"])
        try:
            before -= max(0, _act(table, r, kind, item, dish))
        except SaborError as refused:
            done.append(f"{kind} {item} {dish}: refused, {refused}")
        else:
            done.append(f"{kind} {item} {dish}")
        books = table.agent.books()
        assert books.ledger.spent + purchases.at_risk(purchases.doubts(books.state)) >= before, done
        assert books.ledger.spent >= sum(Decimal(p["total"]) for p in books.state.get(purchases.PAID, [])), done
