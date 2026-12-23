"""What an independent review found in the purchases: a "no" that erased too much, words read backwards, food and money counted twice."""

import pytest

from sabor.consultant import SaborError

from .test_purchases import CHICKEN, DISH, bought, chicken, count, marmita, money, price, shopping, withdraw  # noqa: F401

CREAM = "creme de leite"


def at_home(table, item):
    return table.agent.pantry_view(search=item)["itens"][0]["sobra"]


def second_dish(table, name="Strogonoff", item=CREAM, grams=200):
    """Another accepted dish that needs its own package."""
    table.escondidinho(name=name, ingredients=[{"name": item, "quantity": grams, "unit": "g"}])
    table.kitchen_is_ready()
    table.accepts(name.lower())


def cooks(table, dish="o escondidinho", key=DISH):
    table.says(f"fiz {dish} ontem, rendeu 6 porções")
    table.agent.dish_feedback("s1", key, "rendeu 6 porções", portions=6)


@pytest.fixture
def ribs(table):
    """Sold by weight: 1 kg at R$ 40.00."""
    table.kitchen_is_ready()
    table.escondidinho(ingredients=[{"name": "costela", "quantity": 1, "unit": "kg"}])
    words = "costela é 40 reais o kg, e dá pra comprar menos"
    table.says(words)
    offer = {"ingredient": "costela", "pack_quantity": 1, "pack_unit": "kg", "price": 40, "source": "maria", "quote": words}
    table.agent.purchase_quote("s1", [offer | {"by_weight": True}])
    table.accepts()
    assert money(table) == "R$ 40,00"
    return table


# ------------------------------------------------------------- a "no" closes only what was open


def test_a_no_about_the_extra_package_keeps_the_first(accepted):
    count(accepted, CREAM, 400, "g", "comprei o creme de leite, agora tenho 400 g de creme de leite")
    accepted.asks("Além do que você já tinha me contado, você comprou mais creme de leite?")
    result = bought(accepted, "não", CREAM, yes=False)
    assert result["orcamento"]["comprometido"] == "R$ 4,50" and result["alertas"] == [] and shopping(accepted) == {}


def test_a_no_about_the_second_dish_keeps_what_was_bought_for_the_first(accepted):
    bought(accepted, "comprei o creme de leite", CREAM)
    second_dish(accepted)
    accepted.new_session()
    question = withdraw(accepted, "desisti do strogonoff", "strogonoff")["pergunte"]
    assert "Além do que" in question
    accepted.asks(question)
    bought(accepted, "não", CREAM, yes=False)
    assert money(accepted) == "R$ 4,50" and shopping(accepted) == {}


def test_nothing_bought_today_says_nothing_about_an_older_purchase(accepted):
    bought(accepted, "comprei o creme de leite", CREAM)
    price(accepted, "camarão", 20)
    second_dish(accepted, "Moqueca", "camarão", 1000)
    accepted.new_session()
    result = bought(accepted, "hoje não comprei nada ainda", yes=False)
    assert (
        result["ela_nao_comprou"] == ["camarão"]
        and money(accepted) == "R$ 24,50"
        and shopping(accepted) == {"camarão": "R$ 20,00"}
    )


def test_with_nothing_open_a_loose_no_erases_nothing(accepted):
    bought(accepted, "comprei o creme de leite", CREAM)
    with pytest.raises(SaborError):
        bought(accepted, "não comprei nada", yes=False)
    assert money(accepted) == "R$ 4,50" and shopping(accepted) == {}


def test_a_cooked_dish_made_with_what_she_had_gives_the_money_back(accepted):
    before = accepted.agent.dish_check("s1", DISH)["custo_ingredientes"]
    cooks(accepted)
    assert money(accepted) == "R$ 4,50"
    result = bought(accepted, "não comprei o creme de leite, eu já tinha em casa", CREAM, yes=False)
    assert result["orcamento"]["comprometido"] == "R$ 0,00" and shopping(accepted) == {}
    assert accepted.agent.dish_check("s1", DISH)["custo_ingredientes"] == before
    withdraw(accepted)
    assert money(accepted) == "R$ 0,00"


def test_a_no_about_packaging_goes_to_its_own_tool(accepted):
    marmita(accepted, units=5)
    result = withdraw(accepted, "não comprei nada, desisti do escondidinho")
    assert "marmita" in result["embalagem"]
    with pytest.raises(SaborError) as refused:
        bought(accepted, "não comprei a marmita", "marmita", yes=False)
    assert "kitchen_costs" in refused.value.payload["como_resolver"]


# ------------------------------------------------------------- one purchase is charged once


def test_words_that_already_paid_for_one_package_do_not_pay_for_another(accepted):
    bought(accepted, "comprei o creme de leite", CREAM)
    second_dish(accepted)
    result = withdraw(accepted, "desisti do strogonoff", "strogonoff")
    assert money(accepted) == "R$ 4,50" and CREAM in result["pergunte"]


def doubt_and_plan(table):
    table.new_session()
    withdraw(table)
    second_dish(table, "Canja", CHICKEN, 3000)
    return table.agent.menu_summary()["alertas"]


@pytest.mark.parametrize("named", [True, False])
def test_a_doubt_and_a_new_plan_for_the_same_item_ask_how_many(chicken, named):  # noqa: F811
    alerts = doubt_and_plan(chicken)
    assert any("Quantas embalagens" in a for a in alerts)
    chicken.asks("Quantas embalagens de peito de frango você já comprou?")
    with pytest.raises(SaborError, match="quant"):
        bought(chicken, "sim, já comprei", *([CHICKEN] if named else []))
    chicken.asks("Quantas embalagens de peito de frango você já comprou?")
    result = bought(chicken, "3", CHICKEN, packs=3)
    assert result["orcamento"]["comprometido"] == "R$ 60,00" and shopping(chicken) == {} and result["alertas"] == []


def test_none_is_an_answer_to_how_many(chicken):  # noqa: F811
    doubt_and_plan(chicken)
    chicken.asks("Quantas embalagens de peito de frango você já comprou?")
    result = bought(chicken, "nenhuma", CHICKEN, yes=False)
    assert money(chicken) == "R$ 20,00" and result["alertas"] == []


def test_not_wanting_any_more_is_not_buying_more(accepted):
    words = "não quero mais fazer o escondidinho, mas já comprei 1 caixinha de creme de leite"
    withdraw(accepted, words)
    accepted.agent.purchase_done("s1", True, words, [{"ingredient": CREAM, "packs": 1}])
    assert money(accepted) == "R$ 4,50" and accepted.agent.menu_summary()["alertas"] == []


def test_the_same_message_saved_twice_is_one_purchase(accepted):
    words = "não quero mais ir ao mercado, comprei 2 caixinhas de creme de leite"
    accepted.says(words)
    for _ in range(2):
        accepted.agent.purchase_done("s1", True, words, [{"ingredient": CREAM, "packs": 2}])
    assert money(accepted) == "R$ 9,00"


def test_an_answer_with_more_words_closes_the_doubt(accepted):
    accepted.asks(withdraw(accepted)["pergunte"])
    bought(accepted, "sim, não quero mais fazer mas comprei 1 caixinha de creme de leite", CREAM, packs=1)
    assert money(accepted) == "R$ 4,50" and accepted.agent.menu_summary()["alertas"] == []


def test_the_total_replaces_what_was_told_before(chicken):  # noqa: F811
    bought(chicken, "comprei 1 pacote de frango", CHICKEN, packs=1)
    bought(chicken, "no total comprei 3 pacotes de frango", CHICKEN, packs=3)
    assert money(chicken) == "R$ 60,00" and shopping(chicken) == {}


def test_a_correction_after_cooking_replaces_the_purchase(accepted):
    second_dish(accepted)
    bought(accepted, "comprei tudo")
    cooks(accepted)
    bought(accepted, "me enganei, comprei só 1 caixinha de creme de leite", CREAM, packs=1)
    assert money(accepted) == "R$ 9,00" and shopping(accepted) == {CREAM: "R$ 4,50"}  # one paid, one still to buy


@pytest.mark.parametrize("as_list", [True, False])
def test_a_file_of_the_old_version_is_not_charged_twice(accepted, as_list):
    with accepted.store.change("old", {}) as state:
        old = {**state["offers"][CREAM], "packs": 1}
        state["dishes"][DISH]["bought"] = {CREAM: [old] if as_list else old}
    bought(accepted, "comprei 1 caixinha de creme de leite", CREAM, packs=1)
    assert money(accepted) == "R$ 4,50"
    bought(accepted, "na verdade paguei 6 reais no creme de leite", CREAM, paid=6)
    assert money(accepted) == "R$ 6,00"


# ------------------------------------------------------------- one purchase comes home once


def test_counted_and_told_in_one_message(chicken):  # noqa: F811
    words = "comprei 3 pacotes de frango, agora tenho 5 kg de frango"
    count(chicken, CHICKEN, 5, "kg", words)
    chicken.agent.purchase_done("s1", True, words, [{"ingredient": CHICKEN, "packs": 3}])
    withdraw(chicken)
    assert at_home(chicken, "frango") == "5 kg" and money(chicken) == "R$ 60,00"


def test_paid_and_counted_in_one_message(chicken):  # noqa: F811
    words = "comprei o frango por 57 reais, agora tenho 5 kg de frango"
    count(chicken, CHICKEN, 5, "kg", words)
    chicken.agent.purchase_done("s1", True, words, [{"ingredient": CHICKEN, "paid": 57}])
    withdraw(chicken)
    assert at_home(chicken, "frango") == "5 kg" and money(chicken) == "R$ 57,00"


def test_a_guess_confirmed_with_a_number(chicken):  # noqa: F811
    count(chicken, CHICKEN, 5, "kg", "agora tenho 5 kg de frango")
    chicken.asks("Você já comprou o frango?")
    bought(chicken, "sim, comprei 3 pacotes de frango", CHICKEN, packs=3)
    withdraw(chicken)
    assert at_home(chicken, "frango") == "5 kg" and money(chicken) == "R$ 60,00"


def test_a_doubt_that_was_already_in_the_count(chicken):  # noqa: F811
    question = withdraw(chicken)["pergunte"]
    count(chicken, CHICKEN, 5, "kg", "tenho 5 kg de frango")
    chicken.asks(question)
    bought(chicken, "sim", CHICKEN)
    assert at_home(chicken, "frango") == "5 kg" and money(chicken) == "R$ 60,00"


def test_the_extra_package_was_in_the_count(accepted):
    accepted.asks(count(accepted, CREAM, 400, "g", "comprei o creme de leite, agora tenho 400 g de creme de leite")["pergunte"])
    bought(accepted, "sim", CREAM)
    assert money(accepted) == "R$ 9,00"
    second_dish(accepted, grams=300)
    assert shopping(accepted) == {CREAM: "R$ 4,50"}  # 200 g are left, and not 400


def test_a_new_amount_after_the_food_is_gone_brings_nothing_back(accepted):
    bought(accepted, "comprei o creme de leite", CREAM)
    cooks(accepted)
    count(accepted, CREAM, 0, "g", "acabou o creme de leite")
    bought(accepted, "na verdade paguei 6 reais no creme de leite", CREAM, paid=6)
    second_dish(accepted)
    assert shopping(accepted) == {CREAM: "R$ 4,50"} and money(accepted) == "R$ 10,50"


# ------------------------------------------------------------- her words


@pytest.mark.parametrize(
    ("asked", "words", "yes"),
    [
        ("", "comprei nada", False),
        ("", "comprei nada ainda", False),
        ("Você já comprou o creme de leite?", "comprei não", False),
        ("Você já comprou o creme de leite?", "não, eu já tinha em casa", False),
        ("Você já comprou o creme de leite?", "não cheguei a comprar", False),
        ("Você já comprou o creme de leite?", "não, vou comprar amanhã", False),
        ("", "não consegui comprar o creme de leite", False),
        ("", "esqueci de comprar o creme de leite", False),
        ("", "esqueci de te contar que já comprei o creme de leite", True),
        ("Você já comprou o creme de leite?", "sim, ontem", True),
        ("Você já comprou o creme de leite?", "sim, comprei 1 caixinha", True),
        ("Você já comprou o creme de leite?", "sim, paguei 4,50", True),
        ("", "meu marido já comprou o creme de leite", True),
        ("", "acabei de comprar o creme de leite", True),
        ("", "já fiz a feira, tá tudo aqui", True),
        ("", "tá tudo comprado", True),
        ("", "não achei a batata, só o creme de leite", True),
    ],
)
def test_words_that_say_it(accepted, asked, words, yes):
    accepted.asks(asked)
    assert bought(accepted, words, CREAM, yes=yes)["ok"]
    accepted.asks(asked)
    with pytest.raises(SaborError):
        bought(accepted, words, CREAM, yes=not yes)


@pytest.mark.parametrize("words", ["não lembro", "não sei", "acho que sim", "sim, vou comprar amanhã", "sim, comprei o frango"])
def test_answers_that_settle_nothing(accepted, words):
    for yes in (True, False):
        accepted.asks("Você já comprou o creme de leite?")
        with pytest.raises(SaborError):
            bought(accepted, words, CREAM, yes=yes)


@pytest.mark.parametrize(
    "words",
    [
        "comprei leite condensado",
        "comprei leite pras crianças",
        "da última vez paguei 4,50 no creme de leite",
        "peguei a receita do creme de leite na internet",
        "não tinha creme de leite em casa",
        "ainda não comprei nada",
        "esqueci de te contar uma coisa do creme de leite",
    ],
)
def test_loose_words_before_giving_up_leave_a_question(accepted, words):
    accepted.says(words)
    result = withdraw(accepted)
    assert CREAM in result["pergunte"] and money(accepted) == "R$ 0,00"


@pytest.mark.parametrize("words", ["comprei nada, e desisti do escondidinho", "não comprei, e desisti do escondidinho"])
def test_giving_up_without_buying(accepted, words):
    result = withdraw(accepted, words)
    assert money(accepted) == "R$ 0,00" and "pergunte" not in result


def test_giving_up_after_telling_late(accepted):
    result = withdraw(accepted, "esqueci de te contar que já comprei o creme de leite, mas desisti do escondidinho")
    assert money(accepted) == "R$ 4,50" or CREAM in result["pergunte"]


# ------------------------------------------------------------- how many, and how much


@pytest.mark.parametrize(
    "words", ["comprei creme de leite de novo hoje", "comprei mais creme de leite", "comprei o creme de leite"]
)
def test_another_purchase_without_a_number_is_asked_about(accepted, words):
    """The first one is paid and its dish is cooked, so this may be another. It is never dropped in silence."""
    bought(accepted, "comprei o creme de leite", CREAM)
    cooks(accepted)
    with pytest.raises(SaborError) as refused:
        bought(accepted, words, CREAM)
    assert "quant" in refused.value.payload["como_resolver"]
    bought(accepted, "comprei mais 1 caixinha de creme de leite", CREAM, packs=1)
    assert money(accepted) == "R$ 9,00"


def test_a_number_she_said_is_not_replaced_by_the_list(chicken):  # noqa: F811
    with pytest.raises(SaborError) as refused:
        bought(chicken, "comprei 2 pacotes de frango", CHICKEN)
    assert "packs" in refused.value.payload["como_resolver"]
    with pytest.raises(SaborError, match="não disse o número 1"):
        bought(chicken, "comprei o frango", CHICKEN, packs=1)
    bought(chicken, "comprei 2 pacotes de frango", CHICKEN, packs=2)
    assert money(chicken) == "R$ 60,00" and shopping(chicken) == {CHICKEN: "R$ 20,00"}


def test_a_lower_price_by_weight_is_not_less_food(ribs):
    with pytest.raises(SaborError) as refused:
        bought(ribs, "comprei a costela, paguei 30 reais", "costela", paid=30)
    assert "amount" in refused.value.payload["como_resolver"]
    ribs.asks("Quanto pesou a costela?")
    bought(ribs, "comprei 1 kg de costela na promoção, paguei 30 reais", "costela", paid=30, amount=1, unit="kg")
    assert money(ribs) == "R$ 30,00" and shopping(ribs) == {}


def test_the_weight_of_the_list_needs_no_other_field(ribs):
    bought(ribs, "comprei 1 kg de costela na promoção, paguei 30 reais", "costela", paid=30)
    assert money(ribs) == "R$ 30,00" and shopping(ribs) == {}


def test_half_a_kilo_is_half_of_the_money(ribs):
    with pytest.raises(SaborError):
        bought(ribs, "comprei meio quilo de costela", "costela")
    bought(ribs, "comprei meio quilo de costela", "costela", amount=500, unit="g")
    assert money(ribs) == "R$ 40,00" and shopping(ribs) == {"costela": "R$ 20,00"}


# ------------------------------------------------------------- what a cooked dish had at home


def test_food_that_was_at_home_does_not_take_a_later_package(accepted):
    """The cooked dish used 200 g that she already had. The package she buys afterwards is whole for the next dish."""
    cooks(accepted)
    bought(accepted, "não comprei o creme de leite, eu já tinha em casa", CREAM, yes=False)
    second_dish(accepted)
    bought(accepted, "comprei 1 caixinha de creme de leite", CREAM, packs=1)
    assert money(accepted) == "R$ 4,50" and shopping(accepted) == {}


def test_only_the_guess_was_at_home_and_not_the_package_after_it(accepted):
    cooks(accepted)
    second_dish(accepted)
    bought(accepted, "comprei mais 1 caixinha de creme de leite", CREAM, packs=1)
    bought(accepted, "me enganei, a primeira eu não comprei o creme de leite, já tinha em casa", CREAM, yes=False)
    assert money(accepted) == "R$ 4,50" and shopping(accepted) == {}


def test_a_dish_cooked_with_a_light_package_does_not_eat_the_next_one(chicken):  # noqa: F811
    count(chicken, CHICKEN, 4.9, "kg", "comprei o frango, agora tenho 4,9 kg de frango")
    cooks(chicken)
    second_dish(chicken, "Canja", CHICKEN, 1000)
    bought(chicken, "comprei 1 pacote de frango", CHICKEN, packs=1)
    assert money(chicken) == "R$ 80,00" and shopping(chicken) == {}


def test_an_item_without_a_price_was_in_the_count_too(accepted):
    count(accepted, "manteiga", 1000, "g", "comprei manteiga, agora tenho 1000 g de manteiga")
    price(accepted, "manteiga", 12, 500, "g")
    bought(accepted, "comprei 1 pote de manteiga", "manteiga", packs=1)
    assert at_home(accepted, "manteiga") == "971,5 g" and accepted.agent.menu_summary()["alertas"] == []  # the dish takes 28.5 g


def test_the_same_item_twice_in_one_call_is_refused(accepted):
    words = "comprei 1 caixinha de creme de leite ontem e 2 caixinhas hoje"
    accepted.says(words)
    with pytest.raises(SaborError, match="duas vezes"):
        accepted.agent.purchase_done("s1", True, words, [{"ingredient": CREAM, "packs": 1}, {"ingredient": CREAM, "packs": 2}])


def test_what_is_clear_is_saved_and_the_rest_is_asked(chicken):  # noqa: F811
    price(chicken, CHICKEN, 10)
    price(chicken, "camarão", 5)
    doubt_and_plan(chicken)
    second_dish(chicken, "Moqueca", "camarão", 1000)
    result = bought(chicken, "comprei tudo")
    assert result["ela_comprou"] == ["camarão"] and "Quantas embalagens" in str(result["nao_guardei"])
