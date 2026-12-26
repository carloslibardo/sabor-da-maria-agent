"""A question about her purchases stays open until she answers it, and only a yes to the total that she read changes the account."""

import pytest

from sabor import confirm, proof, shopping_talk
from sabor.consultant import SaborError

from .test_purchases import CHICKEN, chicken, money, price, tells, withdraw  # noqa: F401
from .test_purchases_review import CREAM, cooks, ribs, second_dish  # noqa: F401
from .test_purchases_second_review import purchases_of
from .test_purchases_third_review import told  # noqa: F401

RIBS = "costela"


def reply(table, words, *names, yes=True, **extra) -> str:
    """One turn: the tool's question is asked. Returns that question, or nothing when it was saved and nothing is open."""
    try:
        result = tells(table, words, *names, yes=yes, **extra)
        ask = result.get("pergunte", "")
    except SaborError as refused:
        fix = refused.payload["como_resolver"]
        ask = fix.split("“")[1].split("”")[0] if "“" in fix else fix
    if ask:
        table.asks(ask)
    return ask


def packs(table, item="frango"):
    return sum(count for count, _ in purchases_of(table, item))


# ------------------------------------------------------------- an answer that is not a yes never writes


@pytest.mark.parametrize(
    ("first", "words", "fields", "expected"),
    [
        (1, "não, foram 2", {"packs": 2}, "com 2 de agora, você comprou 5 embalagens de peito de frango e pagou R$ 100,00"),
        (1, "foram 2", {"packs": 2}, "com 2 de agora, você comprou 5 embalagens de peito de frango e pagou R$ 100,00"),
        (1, "sim, mas foram 2", {"packs": 2}, "com 2 de agora, você comprou 5 embalagens de peito de frango e pagou R$ 100,00"),
        (1, "não, só 1", {"packs": 1}, "quantas embalagens"),
        (1, "não, comprei só 1", {"packs": 1}, "quantas embalagens"),
        (2, "não, foi 1 só", {"packs": 1}, "com 1 de agora, você comprou 4 embalagens de peito de frango e pagou R$ 80,00"),
        (2, "não, foram 3", {"packs": 3}, "com 3 de agora, você comprou 6 embalagens de peito de frango e pagou R$ 120,00"),
        (2, "não, paguei 50 nos 2", {"packs": 2, "paid": 50}, "você comprou 5 embalagens de peito de frango e pagou R$ 110,00"),
        (2, "não, os 2 custaram 50", {"packs": 2, "paid": 50}, "você comprou 5 embalagens de peito de frango e pagou R$ 110,00"),
        (1, "não, no total foram 5", {"packs": 5}, "você comprou 5 embalagens de peito de frango e pagou R$ 100,00"),
        (1, "sim, mas paguei 85", {"paid": 85}, "você comprou 4 embalagens de peito de frango e pagou R$ 85,00"),
        (1, "não, paguei 85 no total", {"paid": 85}, "você comprou 4 embalagens de peito de frango e pagou R$ 85,00"),
        (1, "quase, foi 85 reais", {"paid": 85}, "você comprou 4 embalagens de peito de frango e pagou R$ 85,00"),
        (1, "não, foi 22 reais", {"paid": 22}, "você comprou 4 embalagens de peito de frango e pagou R$ 82,00"),
        (1, "não, o de agora foi 22", {"paid": 22}, "você comprou 4 embalagens de peito de frango e pagou R$ 82,00"),
        (1, "acho que sim", {}, "você comprou 4 embalagens de peito de frango e pagou R$ 80,00"),
        (1, "sim, vou fazer amanhã", {}, "você comprou 4 embalagens de peito de frango e pagou R$ 80,00"),
        (1, "não", {}, "quantas embalagens"),
    ],
)
def test_a_correction_of_the_total_is_read_back_again(told, first, words, fields, expected):  # noqa: F811
    asked = reply(told, f"comprei mais {first} pacotes de frango", CHICKEN, packs=first)
    assert f"com {first} de agora" in asked
    assert expected in reply(told, words, CHICKEN, **fields)
    assert money(told) == "R$ 60,00" and packs(told) == 3


@pytest.mark.parametrize(
    ("words", "fields", "count", "total"),
    [
        ("acho que sim", {}, 4, "R$ 80,00"),
        ("não, foi 22 reais", {"paid": 22}, 4, "R$ 82,00"),
        ("não, foram 2", {"packs": 2}, 5, "R$ 100,00"),
        ("sim, mas paguei 85", {"paid": 85}, 4, "R$ 85,00"),
    ],
)
def test_following_the_questions_saves_the_purchase(told, words, fields, count, total):  # noqa: F811
    reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    reply(told, words, CHICKEN, **fields)
    assert reply(told, "sim", CHICKEN) == ""
    assert (packs(told), money(told)) == (count, total)


def test_a_yes_to_the_wrong_question_does_not_close_the_right_one(told):  # noqa: F811
    """The agent asked with its own words. The new package is still open, so the answer is not "ok"."""
    asked = reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    told.asks("Você já comprou peito de frango?")
    assert reply(told, "sim", CHICKEN) == asked
    assert money(told) == "R$ 60,00"


def test_by_weight_the_new_amount_is_not_the_total(ribs):  # noqa: F811
    tells(ribs, "comprei 1 kg de costela", RIBS, amount=1, unit="kg")
    assert "com 500 g de agora" in reply(ribs, "comprei mais 500 g de costela", RIBS, amount=500, unit="g")
    asked = reply(ribs, "não, 600 g de agora", RIBS, amount=600, unit="g")
    assert "com 600 g de agora, você comprou 1,6 kg de costela e pagou R$ 64,00" in asked and money(ribs) == "R$ 40,00"


def test_no_to_giving_everything_back_asks_what_stayed(told):  # noqa: F811
    assert "não ficou com nenhuma" in reply(told, "devolvi o frango", CHICKEN, yes=False)
    for yes in (True, False):
        assert "ficaram com você" in reply(told, "não, só um", CHICKEN, yes=yes, packs=1)
        told.asks("No total, você não ficou com nenhuma embalagem de peito de frango, e R$ 60,00 saem da conta, certo?")
    assert money(told) == "R$ 60,00"


@pytest.mark.parametrize(
    "yes", ["sim, comprei", "sim, paguei 80", "isso, comprei mais 1", "sim, foram 4", "isso, 4 pacotes, 80 reais"]
)
def test_a_yes_that_repeats_the_question_is_a_yes(told, yes):  # noqa: F811
    asked = reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    assert asked
    assert reply(told, yes, CHICKEN) == "" and (packs(told), money(told)) == (4, "R$ 80,00")


def test_the_first_message_again_after_her_yes_is_the_same_purchase(told):  # noqa: F811
    words = "comprei mais 1 pacote de frango"
    reply(told, words, CHICKEN, packs=1)
    reply(told, "sim", CHICKEN)
    told.agent.purchase_done("s1", True, words, [{"ingredient": CHICKEN, "packs": 1}])
    assert money(told) == "R$ 80,00"


# ------------------------------------------------------------- the question stays open


def test_a_question_without_an_answer_is_still_there(told):  # noqa: F811
    asked = reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    told.says("me dá uma ideia de sobremesa?")
    told.new_session()
    assert any(asked in alert for alert in told.agent.menu_summary()["alertas"])
    told.asks(asked)
    assert reply(told, "sim", CHICKEN) == "" and money(told) == "R$ 80,00"
    assert not any("certo?" in alert for alert in told.agent.menu_summary()["alertas"])


def test_no_other_purchase_ends_the_question(told):  # noqa: F811
    reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    assert reply(told, "não comprei mais nenhum pacote de frango", CHICKEN, yes=False) == ""
    assert money(told) == "R$ 60,00" and not any("certo?" in a for a in told.agent.menu_summary()["alertas"])


def test_a_dish_that_needs_the_money_in_question_waits(told):  # noqa: F811
    """R$ 60 are spent, and R$ 15 more wait for her yes: a dish of R$ 10 fits only if she did not spend them."""
    reply(told, "comprei mais 1 pacote de frango por 15 reais", CHICKEN, packs=1, paid=15)
    price(told, "camarão", 10)
    with pytest.raises(SaborError):
        second_dish(told, "Moqueca", "camarão", 1000)


def test_the_question_follows_the_account_when_the_dish_is_cooked(told):  # noqa: F811
    reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    cooks(told)
    asked = next(a for a in told.agent.menu_summary()["alertas"] if "certo?" in a)
    told.asks(asked.split("“")[1].split("”")[0])
    assert reply(told, "sim", CHICKEN) == "" and money(told) == "R$ 80,00" and packs(told) == 4


# ------------------------------------------------------------- two items in one message


@pytest.fixture
def pair(table):
    """1 cream of R$ 4.50 and 1 butter of R$ 10.00, both told."""
    table.kitchen_is_ready()
    table.escondidinho(
        ingredients=[{"name": CREAM, "quantity": 200, "unit": "g"}, {"name": "requeijão", "quantity": 200, "unit": "g"}]
    )
    price(table, CREAM, "4.50", 200, "g")
    price(table, "requeijão", 10, 200, "g")
    table.accepts()
    tells(table, "comprei tudo")
    assert money(table) == "R$ 14,50"
    return table


def test_the_second_question_is_not_lost(pair):
    words = "comprei mais 1 caixinha de creme de leite e mais 1 pote de requeijão"
    pair.says(words)
    with pytest.raises(SaborError):
        pair.agent.purchase_done("s1", True, words, [{"ingredient": n, "packs": 1} for n in (CREAM, "requeijão")])
    for _ in range(2):
        asked = next(a for a in pair.agent.menu_summary()["alertas"] if "certo?" in a)
        pair.asks(asked.split("“")[1].split("”")[0])
        tells(pair, "sim", CREAM if CREAM in asked else "requeijão")
    assert money(pair) == "R$ 29,00"


@pytest.mark.parametrize("named", (True, False))
def test_giving_back_two_things_takes_both_out(pair, named):
    words = "devolvi o creme de leite e o requeijão" if named else "devolvi tudo"
    pair.says(words)
    items = [{"ingredient": n} for n in (CREAM, "requeijão")] if named else None
    with pytest.raises(SaborError) as refused:
        pair.agent.purchase_done("s1", False, words, items)
    asked = [
        p["como_resolver"].split("“")[1].split("”")[0] for p in (refused.value.payload, *refused.value.payload["nao_guardei"])
    ]
    pair.asks(" ".join(asked))
    result = tells(pair, "sim", yes=False)
    assert not pair.store.read()["purchases"] and "R$ 14,50" in result["saiu_da_conta"]


# ------------------------------------------------------------- a part of what was in doubt


@pytest.fixture
def in_doubt(chicken):  # noqa: F811
    chicken.asks(withdraw(chicken)["pergunte"])
    return chicken


@pytest.mark.parametrize("words", ["não, só um", "não, só 2", "não, um só", "não, dois", "não, foi 1", "não, foram só 2"])
def test_only_a_part_does_not_close_the_doubt(in_doubt, words):
    assert "quantas" in reply(in_doubt, words, CHICKEN, yes=False).lower()


@pytest.mark.parametrize(
    ("words", "count"), [("não, só um", 1), ("só um", 1), ("não, só 1 pacote", 1), ("não, foram só 2", 2), ("só 2", 2)]
)
def test_only_a_part_is_bought(in_doubt, words, count):
    assert reply(in_doubt, words, CHICKEN, packs=count) == ""
    assert packs(in_doubt) == count and money(in_doubt) == f"R$ {20 * count},00"


# ------------------------------------------------------------- the price of each


@pytest.mark.parametrize(
    ("words", "amount", "right", "each"),
    [
        ("comprei 1,5 kg de costela a 40 reais", 1.5, 60, 40),
        ("comprei 1,5 kg de costela a 40", 1.5, 60, 40),
        ("comprei 1,3 kg de costela a 40 reais", 1.3, 52, 40),
    ],
)
def test_a_price_after_a_is_of_each_kilo(ribs, words, amount, right, each):  # noqa: F811
    """The right total is saved, and the price of one kilo sent as the total is read back."""
    asked = reply(ribs, words, RIBS, amount=amount, unit="kg", paid=each)
    assert "R$ 40,00, certo?" in asked and money(ribs) == "R$ 40,00" and not purchases_of(ribs, RIBS)
    ribs.asks("Oi!")
    assert reply(ribs, words, RIBS, amount=amount, unit="kg", paid=right) == "" and money(ribs) == f"R$ {right},00"


@pytest.mark.parametrize(
    "words",
    ["comprei 2 pacotes de frango a 25 reais", "comprei 2 frangos, 25 reais o frango", "comprei 2 pacotes de frango, 25 a peça"],
)
def test_a_price_after_a_is_of_each_package(chicken, words):  # noqa: F811
    assert "R$ 25,00, certo?" in reply(chicken, words, CHICKEN, packs=2, paid=25)
    chicken.asks("Oi!")
    assert reply(chicken, words, CHICKEN, packs=2, paid=50) == "" and packs(chicken) == 2


# ------------------------------------------------------------- what she bought now


@pytest.mark.parametrize("words", ["agora comprei 2", "dessa vez 2", "não, hoje comprei 2", "não, comprei 2 pacotes hoje"])
def test_what_she_bought_now_is_added_to_the_total(told, words):  # noqa: F811
    told.asks("No total, quantas embalagens de peito de frango você comprou, e quanto pagou?")
    assert "com 2 de agora, você comprou 5 embalagens" in reply(told, words, CHICKEN, packs=2)


def test_two_numbers_that_make_the_total(told):  # noqa: F811
    told.asks("No total, quantas embalagens de peito de frango você comprou, e quanto pagou?")
    assert "você comprou 5 embalagens" in reply(told, "3 da primeira vez e mais 2 agora", CHICKEN, packs=5)


# ------------------------------------------------------------- a number that the model left out


@pytest.mark.parametrize(
    "words",
    ["comprei 3 pacotes de frango por 63 reais", "comprei 3 pacotes de frango, paguei 63", "comprei 3 frangos, deu R$ 63"],
)
def test_the_price_that_she_said_is_not_left_out(chicken, words):  # noqa: F811
    assert "paid" in reply(chicken, words, CHICKEN, packs=3) and not packs(chicken)


@pytest.mark.parametrize("words", ["comprei 3 pacotes de frango por 60 reais", "comprei 3 pacotes de frango e sobraram 63 reais"])
def test_a_price_that_changes_nothing_is_not_asked_for(chicken, words):  # noqa: F811
    assert reply(chicken, words, CHICKEN, packs=3) == "" and money(chicken) == "R$ 60,00"


def test_two_chickens_are_not_the_three_of_the_list(chicken):  # noqa: F811
    assert "packs 2" in chicken_refusal(chicken, "comprei 2 frangos") and not packs(chicken)
    assert reply(chicken, "comprei 2 frangos", CHICKEN, packs=2) == "" and money(chicken) == "R$ 60,00" and packs(chicken) == 2


def test_bought_now_with_the_same_number_is_asked_about(told):  # noqa: F811
    assert "quantas" in reply(told, "agora comprei 3 pacotes de frango", CHICKEN)


def chicken_refusal(table, words) -> str:
    with pytest.raises(SaborError) as refused:
        tells(table, words, CHICKEN)
    return refused.value.payload["como_resolver"]


# ------------------------------------------------------------- she gave a part back, and tells it in her own words


KEPT_TWO = "você comprou 2 embalagens de peito de frango e pagou R$ 40,00, certo?"
WHAT_STAYED = "quantas embalagens de peito de frango ficaram com você, e quanto pagou?"


@pytest.mark.parametrize("bought", [True, False])
@pytest.mark.parametrize(
    ("words", "fields", "expected"),
    [
        (
            "Já sim, comprei 3 pacotes de frango. Devolvi 1, então fiquei com 2. No total paguei R$ 40,00.",
            {"packs": 2, "paid": 40},
            KEPT_TWO,
        ),
        ("troquei 1 pacote, fiquei com 2 e gastei 40 reais no total", {"packs": 2, "paid": 40}, KEPT_TWO),
        ("Já sim, comprei 3 pacotes de frango. Devolvi 1, então fiquei com 2.", {"packs": 2}, WHAT_STAYED),
        (
            "Paguei R$ 60,00 no total pelos 3 pacotes de frango. Devolvi 1 e me devolveram R$ 20,00 desse.",
            {"packs": 2},
            WHAT_STAYED,
        ),
        ("Paguei R$ 60,00 pelos 3 pacotes e me devolveram R$ 20,00 de um", {"packs": 2, "paid": 40}, WHAT_STAYED),
        ("Devolvi 1 pacote de frango e me devolveram R$ 20,00", {"packs": 2}, WHAT_STAYED),
        ("o mercado me devolveu o dinheiro de um pacote de frango", {}, WHAT_STAYED),
    ],
)
def test_a_part_given_back_is_never_asked_as_you_already_bought(told, bought, words, fields, expected):  # noqa: F811
    asked = reply(told, words, CHICKEN, yes=bought, **fields)
    assert expected in asked and "Você já comprou" not in asked
    assert money(told) == "R$ 60,00" and packs(told) == 3
    if expected == WHAT_STAYED:
        reply(told, "fiquei com 2 e paguei 40 reais", CHICKEN, packs=2, paid=40)
    else:
        reply(told, "isso", CHICKEN)
    assert purchases_of(told, "frango") == [(2, "40")]


# ------------------------------------------------------------- one yes for each question, and one question for each purchase


def turn(table, words, items, yes=True) -> str:
    """One turn with several items. She reads only the first question, as the skill says."""
    table.says(words)
    try:
        result = table.agent.purchase_done("s1", yes, words, items)
        fixes = [r["como_resolver"] for r in result.get("nao_guardei", [])]
    except SaborError as refused:
        fixes = [r["como_resolver"] for r in (refused.payload, *refused.payload.get("nao_guardei", []))]
    if not fixes:
        return ""
    table.asks(fixes[0].split("“")[1].split("”")[0])
    return fixes[0]


@pytest.mark.parametrize("told_apart", (False, True))
def test_a_yes_sent_with_both_items_saves_the_one_that_was_asked(pair, told_apart):
    both = [{"ingredient": n} for n in (CREAM, "requeijão")]
    if told_apart:
        turn(pair, "comprei mais 1 caixinha de creme de leite", [both[0] | {"packs": 1}])
        pair.asks("Quer escolher o preço?")
        turn(pair, "comprei mais 1 pote de requeijão", [both[1] | {"packs": 1}])
    else:
        words = "comprei mais 1 caixinha de creme de leite e mais 1 pote de requeijão"
        assert "creme de leite" in turn(pair, words, [i | {"packs": 1} for i in both])
    assert turn(pair, "sim", both)
    assert turn(pair, "sim", both) == ""
    assert purchases_of(pair, "leite") == [(1, "4.50"), (1, "4.50")]
    assert purchases_of(pair, "requeijão") == [(1, "10"), (1, "10")]


def test_a_yes_sent_with_both_items_gives_both_back(pair):
    both = [{"ingredient": n} for n in (CREAM, "requeijão")]
    turn(pair, "devolvi o creme de leite e o requeijão", both, yes=False)
    turn(pair, "sim", both, yes=False)
    assert turn(pair, "sim", both, yes=False) == ""
    assert not pair.store.read()["purchases"]


ALL = "quantas embalagens de peito de frango"


@pytest.mark.parametrize(
    ("words", "count"),
    [("comprei mais 2 pacotes de frango", 2), ("sim, e hoje comprei mais 2", 2), ("sim, e comprei mais 1 depois", 1)],
)
def test_another_purchase_does_not_take_the_place_of_the_one_that_waits(told, words, count):  # noqa: F811
    reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    assert ALL in reply(told, words, CHICKEN, packs=count)
    total = 4 + count
    reply(told, f"{total}, paguei {total * 20} reais", CHICKEN, packs=total, paid=total * 20)
    assert packs(told) == total


def test_another_purchase_after_another_subject_does_not_either(told):  # noqa: F811
    reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    told.asks("Quer ver o preço do prato?")
    assert ALL in reply(told, "comprei mais 2 pacotes de frango", CHICKEN, packs=2)
    assert packs(told) == 3 and [q["money"] for q in told.store.read()["to_confirm"].values()] == ["60"]


@pytest.mark.parametrize("words", ["devolvi o frango", "devolvi tudo de frango", "devolvi todos os pacotes de frango"])
def test_a_return_told_instead_of_the_yes_is_heard(told, words):  # noqa: F811
    reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    assert "ficaram com você" in reply(told, words, CHICKEN, yes=False)
    reply(told, "nenhuma", CHICKEN, yes=False)
    assert packs(told) == 0


@pytest.mark.parametrize("words", ["sim, devolvi", "isso, devolvi tudo", "sim, devolvi todos"])
def test_yes_i_gave_it_back_is_a_yes(told, words):  # noqa: F811
    assert "nenhuma" in reply(told, "devolvi o frango", CHICKEN, yes=False)
    assert reply(told, words, CHICKEN, yes=False) == ""
    assert packs(told) == 0


@pytest.mark.parametrize(
    ("words", "fields"),
    [
        ("não, foram 3 e paguei 60", {"packs": 3, "paid": 60}),
        ("não, foram só 3", {"packs": 3}),
        ("não, comprei só 3", {"packs": 3}),
    ],
)
def test_the_numbers_of_the_account_are_not_a_new_purchase(told, words, fields):  # noqa: F811
    reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    assert ALL in reply(told, words, CHICKEN, **fields)
    assert reply(told, "3, paguei 60 reais", CHICKEN, packs=3, paid=60) == ""
    assert packs(told) == 3 and not told.store.read().get("to_confirm")


def test_a_question_that_she_said_no_to_is_not_asked_again(told):  # noqa: F811
    asked = reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    first = reply(told, "não, foram 3", CHICKEN, packs=3)
    assert first != asked
    assert ALL in reply(told, "não, foram 3", CHICKEN, packs=3)


@pytest.mark.parametrize(
    "words", ["fiquei com 1, 20 reais", "1, 20 reais", "fiquei com 1 pacote, 20 reais", "fiquei com um, vinte reais"]
)
def test_the_count_that_stayed_is_heard_when_the_list_asks_the_same(chicken, words):  # noqa: F811
    reply(chicken, "comprei 2 pacotes de frango", CHICKEN, packs=2)
    assert "ficaram com você" in reply(chicken, "devolvi 1 pacote de frango", CHICKEN, yes=False, packs=1)
    if ask := reply(chicken, words, CHICKEN, packs=1, paid=20):
        assert "comprou 1 embalagem" in ask
        reply(chicken, "sim", CHICKEN)
    assert purchases_of(chicken, "frango") == [(1, "20")]


def test_the_sum_of_two_purchases_answers_how_many_more(told):  # noqa: F811
    told.asks("Além do que você já tinha me contado, quantas embalagens de peito de frango você comprou?")
    asked = reply(told, "3 da primeira vez e mais 2 agora", CHICKEN, packs=5)
    assert "você comprou 5 embalagens de peito de frango e pagou R$ 100,00" in asked


def test_none_closes_the_question_of_how_many(table):
    table.kitchen_is_ready()
    price(table, CHICKEN, 20)
    table.escondidinho(ingredients=[{"name": CHICKEN, "quantity": 3, "unit": "kg"}])
    assert "Quantas" in reply(table, "comprei 1 pacote de frango, paguei 23 reais", CHICKEN)
    assert reply(table, "nenhum", CHICKEN, yes=False) == ""
    assert not table.store.read()["to_confirm"] and packs(table) == 0


def test_a_purchase_told_while_quantas_is_open_does_not_take_its_place(told):  # noqa: F811
    assert "Além do que" in reply(told, "agora comprei 1 pacote de frango por 18 reais", CHICKEN, packs=1, paid=18)
    asked = reply(told, "comprei mais 2 pacotes de frango", CHICKEN, packs=2)
    assert asked.startswith("No total") and packs(told) == 3


def test_bought_is_not_what_stayed(told):  # noqa: F811
    """She gave everything back and bought 3 again, by another price."""
    assert "ficaram com você" in reply(told, "devolvi um frango", CHICKEN, yes=False)
    assert "você comprou 3 embalagens de peito de frango e pagou R$ 60,00, certo?" in reply(
        told, "comprei 3 pacotes de frango", CHICKEN, packs=3
    )


@pytest.mark.parametrize(
    ("words", "mine", "other"),
    [
        ("comprei 3 frangos e comprei 3 pacotes de costela, paguei 63 reais", set(), {63}),
        ("comprei 2 pacotes de frango, paguei 43 reais e peguei mais 3 pacotes de costela", {43}, set()),
        ("comprei frango e costela, paguei 43 no frango e 60 na costela", {43}, {43, 60}),
        ("paguei 45 no frango", {45}, set()),
        ("comprei 1 pacote de frango, paguei 18", {18}, set()),
    ],
)
def test_a_price_belongs_to_the_item_that_she_named_before_it(words, mine, other):
    heard, names = proof.Heard("s1", 0, words, words), {CHICKEN, RIBS}
    assert shopping_talk.told_prices(heard, CHICKEN, names) == mine
    assert shopping_talk.told_prices(heard, RIBS, names) <= other


def test_the_answer_about_one_item_is_not_an_answer_about_the_other(pair):
    turn(pair, "devolvi 1 creme de leite", [{"ingredient": CREAM}], yes=False)
    pair.asks("No total, quantas embalagens de creme de leite ficaram com você, e quanto pagou?")
    turn(pair, "2, paguei 9 reais", [{"ingredient": CREAM, "packs": 2, "paid": 9}, {"ingredient": "requeijão"}])
    assert purchases_of(pair, "requeijão") == [(1, "10")] and purchases_of(pair, "leite") == [(2, "9")]


# ------------------------------------------------------------- nothing that she said is dropped without a word


@pytest.mark.parametrize(
    "words", ["sim, e comprei mais 1 pote também", "sim, e comprei 1 pote também", "sim, e mais 1 pote", "isso, e mais 1 pote"]
)
def test_the_item_that_was_not_understood_is_asked_about(pair, words):
    turn(pair, "comprei mais 1 caixinha de creme de leite", [{"ingredient": CREAM, "packs": 1}])
    asked = turn(pair, words, [{"ingredient": CREAM}, {"ingredient": "requeijão", "packs": 1}])
    assert "requeijão" in asked and "Você já comprou" not in asked
    assert "requeijao" in pair.store.read()["to_confirm"]
    turn(pair, "2, paguei 20 reais", [{"ingredient": "requeijão", "packs": 2, "paid": 20}])
    assert purchases_of(pair, "requeijão") == [(2, "20")] and len(purchases_of(pair, "leite")) == 2


def test_the_return_that_was_not_understood_is_asked_about(pair):
    turn(pair, "devolvi o creme de leite", [{"ingredient": CREAM}], yes=False)
    asked = turn(pair, "sim, e o pote também", [{"ingredient": CREAM}, {"ingredient": "requeijão"}], yes=False)
    assert "requeijão ficaram com você" in asked and not purchases_of(pair, "leite")


def test_one_more_without_a_verb_is_not_asked_as_you_already_bought(told):  # noqa: F811
    asked = reply(told, "mais 1 frango", CHICKEN, packs=1)
    assert asked.startswith("No total") and packs(told) == 3


@pytest.mark.parametrize(
    "words",
    [
        "sim, e hoje comprei 2",
        "comprei 2 pacotes de frango hoje",
        "sim, e ontem comprei 2 pacotes",
        "não, comprei mais 2 além desse",
    ],
)
def test_another_purchase_without_more_does_not_take_the_place_either(told, words):  # noqa: F811
    reply(told, "comprei mais 1 pacote de frango", CHICKEN, packs=1)
    assert ALL in reply(told, words, CHICKEN, packs=2)


def test_three_purchases_in_a_row_are_all_counted(told):  # noqa: F811
    for count in (1, 2, 1):
        asked = reply(told, f"comprei mais {count} pacote{'s' * (count > 1)} de frango", CHICKEN, packs=count)
    assert ALL in asked and [q["money"] for q in told.store.read()["to_confirm"].values()] == ["80"]


def test_one_answer_with_the_numbers_of_both_items_saves_both(pair):
    both = [{"ingredient": CREAM, "packs": 1, "paid": 5}, {"ingredient": "requeijão", "packs": 1, "paid": 12}]
    turn(pair, "comprei mais 1 creme de leite por 5 e mais 1 requeijão por 12", both)
    pair.asks("No total, quantas embalagens de creme de leite você comprou, e quanto pagou?")
    both = [{"ingredient": CREAM, "packs": 2, "paid": 9.5}, {"ingredient": "requeijão", "packs": 2, "paid": 22}]
    assert turn(pair, "2 de cada, 9,50 no creme de leite e 22 no requeijão", both) == ""
    assert purchases_of(pair, "requeijão") == [(2, "22")] and purchases_of(pair, "leite") == [(2, "9.50")]


@pytest.mark.parametrize(
    "words", ["sim, comprei dos R$ 80,00", "sim, paguei dos 80 reais", "sim, saiu dos meus 80 reais", "sim, tira dos 80 reais"]
)
def test_the_shopping_money_is_a_new_number_for_a_purchase_that_no_reader_hears(table, words, monkeypatch):
    """ "Dos" is a word of the item name, so nothing else in the answer looked unknown, and the total was saved by rule alone."""
    monkeypatch.setattr(confirm, "costs_may_be_yes", lambda *_: pytest.fail("the looser check is only for the kitchen costs"))
    name = "pão dos anjos"
    table.kitchen_is_ready()
    table.escondidinho(ingredients=[{"name": name, "quantity": 200, "unit": "g"}])
    price(table, name, "4.50", 200, "g")
    table.accepts()
    tells(table, f"comprei 3 pacotes de {name}", name, packs=3)
    assert "com 2 de agora" in reply(table, f"comprei mais 2 pacotes de {name}", name, packs=2)
    assert reply(table, words, name, packs=5)
    assert money(table) == "R$ 13,50"
