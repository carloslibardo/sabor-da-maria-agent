"""What the account already has changes only after she reads the new total and says yes. A wrong reading is a question, and never lost money."""

import pytest

from sabor import purchases
from sabor.consultant import SaborError

from .test_purchases import (  # noqa: F401
    CHICKEN,
    agrees,
    bought,
    chicken,
    count,
    money,
    price,
    question_of,
    shopping,
    tells,
    withdraw,
)
from .test_purchases_review import CREAM, cooks, ribs, second_dish  # noqa: F401
from .test_purchases_second_review import purchases_of
from .test_purchases_third_review import told  # noqa: F401

FOUR = "No total, com 1 de agora, você comprou 4 embalagens de peito de frango e pagou R$ 80,00, certo?"
NONE = "No total, você não ficou com nenhuma embalagem de peito de frango, e R$ 60,00 saem da conta, certo?"


def refuses(table, words, *names, **extra) -> str:
    """Nothing changes, and there is a question."""
    before = table.store.read().get("purchases", []), money(table)
    with pytest.raises(SaborError) as refused:
        tells(table, words, *names, **extra)
    assert (table.store.read().get("purchases", []), money(table)) == before
    return question_of(refused.value)


@pytest.fixture
def two_buys(told):  # noqa: F811
    """3 packages of R$ 20.00, and 2 more for R$ 50.00."""
    bought(told, "comprei mais 2 pacotes de frango por 50 reais", CHICKEN, packs=2, paid=50)
    assert money(told) == "R$ 110,00"
    return told


# ------------------------------------------------------------- she reads the total before it is written


def test_one_more_is_written_only_after_her_yes(told):  # noqa: F811
    assert refuses(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1) == FOUR
    agrees(told, FOUR)
    assert sum(p for p, _ in purchases_of(told, "frango")) == 4 and money(told) == "R$ 80,00"


@pytest.mark.parametrize("yes", ["sim", "isso mesmo", "certo", "sim, 4 pacotes", "isso, 80 reais", "sim senhora"])
def test_ways_to_say_yes(told, yes):  # noqa: F811
    refuses(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    told.asks(FOUR)
    tells(told, yes, CHICKEN, packs=4, paid=80)
    assert money(told) == "R$ 80,00"


def test_the_numbers_come_from_what_she_read_and_not_from_the_fields(told):  # noqa: F811
    told.asks(FOUR)
    tells(told, "sim", CHICKEN, packs=1)
    assert money(told) == "R$ 80,00"


def test_the_same_yes_twice_is_one_change(told):  # noqa: F811
    agrees(told, FOUR)
    told.agent.purchase_done("s1", True, "sim", [{"ingredient": CHICKEN, "packs": 1}])
    assert money(told) == "R$ 80,00"


@pytest.mark.parametrize("no", ["não", "não, tá errado", "não sei", "sim, mas acho que foi menos"])
@pytest.mark.parametrize("yes", [True, False])
@pytest.mark.parametrize("ask", [FOUR, NONE])
def test_anything_but_a_yes_changes_nothing(told, no, yes, ask):  # noqa: F811
    told.asks(ask)
    with pytest.raises(SaborError):
        tells(told, no, CHICKEN, yes=yes)
    assert money(told) == "R$ 60,00"


def test_no_with_the_right_number_is_the_answer(told):  # noqa: F811
    told.asks(FOUR)
    assert "você comprou 5 embalagens" in refuses(told, "não, 5", CHICKEN, packs=5)
    told.asks(FOUR)
    bought(told, "não, 5", CHICKEN, packs=5)
    assert money(told) == "R$ 100,00"


def test_giving_all_back_is_written_only_after_her_yes(told):  # noqa: F811
    withdraw(told)
    assert refuses(told, "devolvi o frango", CHICKEN, yes=False) == NONE
    result = agrees(told, NONE)
    assert money(told) == "R$ 0,00" and "R$ 60,00" in result["saiu_da_conta"]


def test_a_yes_about_another_item_does_not_reach_this_one(told):  # noqa: F811
    told.asks("No total, com 1 de agora, você comprou 2 embalagens de creme de leite e pagou R$ 9,00, certo?")
    with pytest.raises(SaborError):
        tells(told, "sim", CHICKEN, packs=2, paid=9)
    assert money(told) == "R$ 60,00"


def test_two_questions_are_answered_by_one_yes(told):  # noqa: F811

    price(told, CREAM, 4.5, 200, "g")
    bought(told, "comprei 1 caixinha de creme de leite", CREAM, packs=1)
    told.asks(f"{FOUR} No total, com 1 de agora, você comprou 2 embalagens de creme de leite e pagou R$ 9,00, certo?")
    tells(told, "sim", CHICKEN, CREAM)
    assert money(told) == "R$ 89,00"


def test_a_question_about_something_else_after_it_takes_the_yes(told):  # noqa: F811
    told.asks(f"{FOUR} Quer fazer uma canja amanhã?")
    with pytest.raises(SaborError):
        tells(told, "sim", CHICKEN, packs=4, paid=80)
    assert money(told) == "R$ 60,00"


def test_what_she_counts_later_already_has_the_correction(chicken):  # noqa: F811
    """ "One more" makes the stock grow, and a correction of the count does not."""

    bought(chicken, "comprei 3 pacotes de frango", CHICKEN, packs=3)
    count(chicken, CHICKEN, 5, "kg", "agora tenho 5 kg de frango")
    bought(chicken, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    assert chicken.store.read()["pantry_updates"][CHICKEN]["stock"] in ("6000", "6000.0")


# ------------------------------------------------------------- giving back


@pytest.mark.parametrize(
    "words",
    [
        "devolvi um frango",
        "devolvi 1 frango",
        "devolvi só um frango",
        "devolvi dois peitos de frango",
        "devolvi os 2 frangos",
        "me enganei, não comprei um frango",
        "devolvi 1 pacote de frango e comprei o creme de leite",
        "devolvi o outro pacote de frango",
        "devolvi mais um pacote de frango",
    ],
)
def test_a_part_is_asked_about(told, words):  # noqa: F811
    assert "ficaram com você" in refuses(told, words, CHICKEN, yes=False)


@pytest.mark.parametrize(
    "words, extra", [("devolvi 1 pacote de frango", {"packs": 1}), ("devolvi os outros 2 pacotes de frango", {})]
)
def test_giving_back_from_two_purchases_asks_what_stayed(two_buys, words, extra):
    ask = refuses(two_buys, words, CHICKEN, yes=False, **extra)
    assert "ficaram com você" in ask
    two_buys.asks(ask)
    tells(two_buys, "4", CHICKEN, packs=4)
    assert money(two_buys) == "R$ 88,00"  # 4 of the 5, at what she really paid for each


def test_what_stayed_by_weight(ribs):  # noqa: F811
    bought(ribs, "comprei 1 kg de costela", "costela", amount=1, unit="kg")
    ribs.asks(refuses(ribs, "devolvi 200 g de costela", "costela", yes=False, amount=200, unit="g"))
    tells(ribs, "fiquei com 800 g", "costela", amount=800, unit="g")
    assert purchases_of(ribs, "costela") == [(1, "32.00")]


# ------------------------------------------------------------- how much, and for how much


@pytest.mark.parametrize("words", ["voltei no mercado e comprei frango por 22 reais", "trouxe frango por 22 reais"])
def test_a_price_alone_does_not_say_which_purchase(told, words):  # noqa: F811
    assert "quantas" in refuses(told, words, CHICKEN, paid=22)


def test_a_price_alone_after_cooking_is_another_purchase(accepted):
    bought(accepted, "comprei o creme de leite", CREAM)
    cooks(accepted)
    assert "quantas" in refuses(accepted, "voltei no mercado e comprei creme de leite por 5 reais", CREAM, paid=5)


@pytest.mark.parametrize("words", ["mais 2", "foram mais 2 pacotes", "mais dois", "outros 2"])
def test_more_is_more_also_as_the_answer_to_the_total(told, words):  # noqa: F811
    told.asks("No total, quantas embalagens de peito de frango você comprou, e quanto pagou?")
    try:
        bought(told, words, CHICKEN, packs=2)
    except SaborError:
        assert money(told) == "R$ 60,00"
    else:
        assert money(told) == "R$ 100,00"


@pytest.mark.parametrize("words", ["agora comprei 2", "dessa vez 2"])
def test_only_what_she_bought_now_is_not_the_total(told, words):  # noqa: F811
    told.asks("No total, quantas embalagens de peito de frango você comprou, e quanto pagou?")
    refuses(told, words, CHICKEN, packs=2)


@pytest.mark.parametrize(
    "tail",
    [
        "cada pacote custou 18 reais",
        "cada pacote 18 reais",
        "cada pacote saiu por 18 reais",
        "cada um deu 18 reais",
        "o pacote a 18 reais",
    ],
)
def test_the_price_of_each_in_any_order(chicken, tail):  # noqa: F811
    words = f"comprei 3 pacotes de frango, {tail}"
    assert money(chicken) == "R$ 60,00"
    refuses(chicken, words, CHICKEN, packs=3, paid=18)
    tells(chicken, words, CHICKEN, packs=3, paid=54)
    assert money(chicken) == "R$ 54,00"


def test_the_price_of_each_when_only_a_doubt_knows_how_many(chicken):  # noqa: F811
    chicken.asks(withdraw(chicken)["pergunte"])
    refuses(chicken, "sim, 18 cada", CHICKEN, paid=18)
    tells(chicken, "sim, 18 cada", CHICKEN, paid=54)
    assert purchases_of(chicken, "frango") == [(3, "54")]


def test_a_price_far_from_the_usual_is_read_back_to_her(chicken):  # noqa: F811
    """Whatever words she used for "each", 3 packages of R$ 20.00 for R$ 18.00 is worth a question."""
    ask = refuses(chicken, "comprei 3 pacotes de frango, paguei 18 a peça", CHICKEN, packs=3, paid=18)
    assert ask == "No total, você comprou 3 embalagens de peito de frango e pagou R$ 18,00, certo?"


def test_a_real_bargain_is_saved_after_her_yes(chicken):  # noqa: F811
    bought(chicken, "comprei 3 pacotes de frango por 20 reais", CHICKEN, packs=3, paid=20)
    assert purchases_of(chicken, "frango") == [(3, "20")]


def test_another_one_is_one_and_not_the_two_of_the_list(accepted):
    bought(accepted, "comprei o creme de leite", CREAM)
    second_dish(accepted, "Strogonoff", CREAM, 400)
    bought(accepted, "comprei outra caixinha de creme de leite", CREAM, packs=1)
    assert money(accepted) == "R$ 13,50" and shopping(accepted) == {"creme de leite": "R$ 4,50"}


def test_a_count_alone_keeps_what_she_really_paid(told):  # noqa: F811
    bought(told, "paguei 75 reais no frango", CHICKEN, paid=75)
    told.asks("No total, quantas embalagens de peito de frango você comprou, e quanto pagou?")
    tells(told, "4", CHICKEN, packs=4)
    assert money(told) == "R$ 95,00"


def test_the_same_message_twice_does_not_shorten_the_list(table):
    """The list asks for 4 packages, and she brought 3. The second call must not take the last one for a light package."""
    wants(table, CHICKEN, 5200, 20, 1000)  # 2 kg are at home
    first = tells(table, "comprei 3 pacotes de peito de frango", CHICKEN, packs=3)
    assert first["orcamento"]["comprometido"] == "R$ 80,00" and shopping(table) == {CHICKEN: "R$ 20,00"}
    table.agent.purchase_done("s1", True, "comprei 3 pacotes de peito de frango", [{"ingredient": CHICKEN, "packs": 3}])
    assert money(table) == "R$ 80,00" and shopping(table) == {CHICKEN: "R$ 20,00"}


@pytest.mark.parametrize("cooked", (False, True))
def test_a_new_purchase_does_not_close_a_bigger_doubt(table, cooked):
    """She counted 15 boxes with 2 on the list, so 13 are in doubt. "Comprei mais 2" does not say that the other ones were not bought."""
    wants(table, CREAM, 400, 2, 200)
    count(table, CREAM, 3000, "g", "comprei creme de leite, agora tenho 3000 g de creme de leite")
    assert money(table) == "R$ 4,00" and in_doubt(table) == 26
    if cooked:
        cooks(table)
    bought(table, "comprei mais 2 pacotes de creme de leite", CREAM, packs=2)
    assert money(table) == "R$ 8,00" and in_doubt(table) == 26


def test_the_answer_about_the_rest_closes_that_doubt(table):
    wants(table, CREAM, 400, 2, 200)
    count(table, CREAM, 3000, "g", "comprei creme de leite, agora tenho 3000 g de creme de leite")
    table.asks(purchases.question(table.agent.books().state, set()))
    bought(table, "comprei mais 2", CREAM, packs=2)
    assert money(table) == "R$ 8,00" and in_doubt(table) == 0


def test_a_new_yes_in_the_place_of_an_old_one_is_written(accepted):
    """A long conversation is summarised and the positions change, so another "sim" can have the place of the first."""
    for packs, total in ((2, "R$ 9,00"), (3, "R$ 13,50")):
        accepted.history.clear()
        tells(accepted, "comprei o creme de leite", CREAM) if packs == 2 else None
        accepted.history.clear()
        accepted.asks(f"No total, com 1 de agora, você comprou {packs} embalagens de creme de leite e pagou {total}, certo?")
        tells(accepted, "sim", CREAM)
        assert money(accepted) == total


def wants(table, item, grams, reais, pack):
    table.kitchen_is_ready()
    table.escondidinho(ingredients=[{"name": item, "quantity": grams, "unit": "g"}])
    price(table, item, reais, pack, "g")
    table.accepts()


def in_doubt(table):
    return purchases.at_risk(purchases.doubts(table.agent.books().state))
