"""What the second review found: a "no" or a number that reached the wrong purchase, and everyday words that were read backwards."""

import random
from decimal import Decimal

import pytest

from sabor import purchases, verifier
from sabor.consultant import SaborError

from .test_purchases import CHICKEN, DISH, FROM, SHOP, _act, bought, chicken, count, money, price, shopping, withdraw  # noqa: F401
from .test_purchases_review import CREAM, cooks, second_dish

MORE = "Além do que você já tinha me contado, você comprou mais creme de leite: 1 embalagem(ns), R$ 4,50?"


def purchases_of(table, item=None):
    rows = table.store.read().get("purchases", [])
    return [(r["packs"], r["total"]) for r in rows if item is None or r["name"].lower().endswith(item)]


def two_dishes_one_cooked(table):
    """R$ 4,50 paid for the cooked dish, and R$ 4,50 still to buy for the next one."""
    cooks(table)
    second_dish(table)
    assert money(table) == "R$ 9,00"


def with_shrimp(table):
    price(table, "camarão", 20)
    second_dish(table, "Moqueca", "camarão", 1000)
    assert money(table) == "R$ 24,50"


def old_file(table, **run):
    """A file of an earlier version, with the purchase inside the dish."""
    with table.store.change("old", {}) as state:
        state["dishes"][DISH] |= {"bought": {CREAM: {**state["offers"][CREAM], "packs": "1"}}, **run}


# ------------------------------------------------------------- the money of a cooked dish


@pytest.mark.parametrize("words, item", [("hoje não comprei nada ainda", None), ("ainda não comprei o creme de leite", CREAM)])
def test_a_no_about_the_list_keeps_what_the_cooked_dish_cost(accepted, words, item):
    two_dishes_one_cooked(accepted)
    bought(accepted, words, item, yes=False)
    assert money(accepted) == "R$ 9,00" and shopping(accepted) == {"creme de leite": "R$ 4,50"}
    bought(accepted, "agora sim, comprei o creme de leite", CREAM)
    assert money(accepted) == "R$ 9,00" and shopping(accepted) == {}


def test_a_no_about_the_list_keeps_the_cooked_money_after_the_next_dish_leaves(chicken):  # noqa: F811
    price(chicken, CHICKEN, 10)
    cooks(chicken)
    second_dish(chicken, "Canja", CHICKEN, 2000)
    assert money(chicken) == "R$ 50,00"
    bought(chicken, "ainda não comprei nada", yes=False)
    assert money(chicken) == "R$ 50,00"
    withdraw(chicken, "desisti da canja", "canja")
    assert money(chicken) in ("R$ 30,00", "R$ 50,00")  # the second value while she is asked about it


def test_the_next_purchase_does_not_replace_the_one_of_the_cooked_dish(accepted):
    two_dishes_one_cooked(accepted)
    bought(accepted, "comprei o creme de leite por 5 reais", CREAM, paid=5)
    assert money(accepted) == "R$ 9,50" and shopping(accepted) == {}


def test_a_number_for_the_next_dish_does_not_replace_the_cooked_one(accepted):
    two_dishes_one_cooked(accepted)
    bought(accepted, "comprei 1 caixinha de creme de leite", CREAM, packs=1)
    assert money(accepted) == "R$ 9,00" and shopping(accepted) == {} and len(purchases_of(accepted)) == 2


def test_a_dearer_purchase_for_the_next_dish_adds_to_the_cooked_one(chicken):  # noqa: F811
    price(chicken, CHICKEN, 10)
    cooks(chicken)
    second_dish(chicken, "Canja", CHICKEN, 2000)
    bought(chicken, "comprei 2 pacotes de frango por 22 reais", CHICKEN, packs=2, paid=22)
    assert money(chicken) == "R$ 52,00" and shopping(chicken) == {}


# ------------------------------------------------------------- one more, or a correction


@pytest.mark.parametrize(
    "words, packs, total",
    [
        ("na verdade comprei mais 1 caixinha de creme de leite", 1, "R$ 9,00"),
        ("comprei mais 2 caixinhas de creme de leite, agora no total são 3", 2, "R$ 13,50"),
        ("comprei mais 2 caixinhas de creme de leite, agora no total são 3", 3, "R$ 13,50"),
        ("na verdade comprei 2 caixinhas de creme de leite", 2, "R$ 9,00"),
    ],
)
def test_one_more_is_added_whatever_else_she_corrects(accepted, words, packs, total):
    bought(accepted, "comprei o creme de leite", CREAM)
    bought(accepted, words, CREAM, packs=packs)
    assert money(accepted) == total


@pytest.mark.parametrize("words", ["não, comprei só 1 caixinha", "não, comprei só uma", "não, só comprei 1 caixinha"])
@pytest.mark.parametrize("yes, packs", [(True, 1), (True, None), (False, None)])
def test_only_that_one_is_not_a_second_package(accepted, words, yes, packs):
    count(accepted, CREAM, 400, "g", "comprei o creme de leite, agora tenho 400 g de creme de leite")
    accepted.asks(MORE)
    result = bought(accepted, words, CREAM, yes=yes, **({"packs": packs} if packs else {}))
    assert money(accepted) == "R$ 4,50" and result["alertas"] == []


def test_only_that_cream_is_not_a_second_package(accepted):
    count(accepted, CREAM, 400, "g", "comprei o creme de leite, agora tenho 400 g de creme de leite")
    accepted.asks(MORE)
    bought(accepted, "não, só comprei aquele creme de leite", CREAM)
    assert money(accepted) == "R$ 4,50"


@pytest.mark.parametrize(
    "words, packs",
    [
        ("devolvi 1 pacote de frango", None),
        ("devolvi 1 pacote de frango", 1),
        ("me enganei, 1 pacote de frango eu não comprei", 1),
    ],
)
@pytest.mark.parametrize("gone", [False, True])
def test_giving_one_back_does_not_erase_the_others(chicken, words, packs, gone):  # noqa: F811
    bought(chicken, "comprei 3 pacotes de frango", CHICKEN, packs=3)
    if gone:
        withdraw(chicken)
    with pytest.raises(SaborError) as refused:
        bought(chicken, words, CHICKEN, yes=False, **({"packs": packs} if packs else {}))
    assert money(chicken) == "R$ 60,00" and "No total" in refused.value.payload["como_resolver"]
    chicken.asks("No total, quantas embalagens de Peito de frango ficaram com você, e quanto pagou por elas?")
    bought(chicken, "2", CHICKEN, packs=2)
    assert purchases_of(chicken, "frango") == [(2, "40")]


def test_giving_everything_back_returns_the_money(chicken):  # noqa: F811
    bought(chicken, "comprei 3 pacotes de frango", CHICKEN, packs=3)
    withdraw(chicken)
    bought(chicken, "devolvi os 3 pacotes de frango", CHICKEN, yes=False)
    assert money(chicken) == "R$ 0,00"


@pytest.mark.parametrize(
    "words",
    [
        "na verdade foram 2 pacotes de frango",
        "me enganei, foram só 2 pacotes de frango",
        "eram 2 pacotes de frango, e não 3",
        "me enganei, não comprei 3 pacotes de frango, comprei 2",
    ],
)
def test_the_right_number_replaces_the_wrong_one(chicken, words):  # noqa: F811
    bought(chicken, "comprei 3 pacotes de frango", CHICKEN, packs=3)
    bought(chicken, words, CHICKEN, packs=2)
    assert purchases_of(chicken, "frango") == [(2, "40")]


def test_only_two_is_asked_about_when_it_may_be_two_more(chicken):  # noqa: F811
    bought(chicken, "comprei 3 pacotes de frango", CHICKEN, packs=3)
    chicken.asks("Além do que você já tinha me contado, quantas embalagens de Peito de frango você comprou?")
    with pytest.raises(SaborError) as refused:  # two more, or two in all
        bought(chicken, "só 2 mesmo", CHICKEN, packs=2)
    chicken.asks(refused.value.payload["como_resolver"].split("“")[1].split("”")[0])
    bought(chicken, "2", CHICKEN, packs=2)
    assert purchases_of(chicken, "frango") == [(2, "40")]


def test_a_no_that_carries_the_right_number_erases_nothing(chicken):  # noqa: F811
    bought(chicken, "comprei 3 pacotes de frango", CHICKEN, packs=3)
    with pytest.raises(SaborError):
        bought(chicken, "me enganei, não comprei 3 pacotes de frango, comprei 2", CHICKEN, yes=False)
    assert money(chicken) == "R$ 60,00"


# ------------------------------------------------------------- a "no" said the everyday way

WITHDRAWS_WITHOUT_BUYING = [
    "o creme de leite ainda não foi comprado, e desisti do escondidinho",
    "o creme de leite não tá comprado ainda, e desisti do escondidinho",
    "meu marido não comprou o creme de leite, então desisti do escondidinho",
    "a gente não comprou o creme de leite, e desisti do escondidinho",
]


@pytest.mark.parametrize("words", WITHDRAWS_WITHOUT_BUYING)
def test_a_no_with_another_subject_is_a_no(accepted, words):
    withdraw(accepted, words)
    assert money(accepted) == "R$ 0,00"


@pytest.mark.parametrize("words", [w.partition(", ")[0] for w in WITHDRAWS_WITHOUT_BUYING])
def test_a_no_with_another_subject_is_never_a_yes(accepted, words):
    with pytest.raises(SaborError):
        bought(accepted, words, CREAM)
    bought(accepted, words, CREAM, yes=False)
    assert shopping(accepted) == {"creme de leite": "R$ 4,50"}


@pytest.mark.parametrize("verb", ["achei", "comprei", "trouxe", "tinha"])
def test_everything_except_the_one_she_did_not_find(accepted, verb):
    with_shrimp(accepted)
    result = bought(accepted, f"comprei tudo, só não {verb} o creme de leite")
    assert result["ela_comprou"] == ["camarão"] and shopping(accepted) == {"creme de leite": "R$ 4,50"}


def test_not_finding_one_thing_does_not_buy_it(accepted):
    with_shrimp(accepted)
    bought(accepted, "comprei o camarão, só não achei o creme de leite", CREAM, yes=False)
    assert "creme de leite" in shopping(accepted)


@pytest.mark.parametrize(
    "words",
    [
        "não esqueci o creme de leite, mas desisti do escondidinho",
        "desisti do escondidinho. não esqueci de comprar o creme de leite, já tá aqui",
    ],
)
def test_not_forgetting_is_not_a_no(accepted, words):
    result = withdraw(accepted, words)
    assert "creme de leite" in result["pergunte"] and "R$ 4,50" in result["alertas"][0]


@pytest.mark.parametrize("tail", ["compro amanhã", "acabou no mercado", "tava caro demais", "deixei pra sábado"])
def test_the_verb_of_one_item_does_not_reach_the_next(accepted, tail):
    with_shrimp(accepted)
    result = bought(accepted, f"comprei o creme de leite, o camarão {tail}")
    assert result["ela_comprou"] == ["creme de leite"] and shopping(accepted) == {"camarão": "R$ 20,00"}


def test_one_verb_still_covers_a_plain_list(accepted):
    with_shrimp(accepted)
    result = bought(accepted, "comprei o creme de leite, 1 pacote de camarão também")
    assert set(result["ela_comprou"]) == {"creme de leite", "camarão"}


@pytest.mark.parametrize("words", ["não comprei mais creme de leite", "não comprei outro creme de leite"])
def test_buying_no_more_keeps_what_she_bought(accepted, words):
    bought(accepted, "comprei o creme de leite", CREAM)
    withdraw(accepted)
    accepted.new_session()
    try:
        bought(accepted, words, CREAM, yes=False)
    except SaborError:
        pass
    assert money(accepted) == "R$ 4,50"


# ------------------------------------------------------------- purchases that nobody confirmed yet


@pytest.mark.parametrize("cooked", [False, True])
def test_nothing_today_keeps_the_purchases_of_an_older_file(accepted, cooked):
    old_file(accepted, **({"cooked": 1} if cooked else {}))
    with_shrimp(accepted)
    accepted.new_session()
    result = bought(accepted, "hoje não comprei nada", yes=False)
    assert result["ela_nao_comprou"] == ["camarão"] and money(accepted) == "R$ 24,50"
    assert shopping(accepted) == {"camarão": "R$ 20,00"}


def test_nothing_today_keeps_what_an_earlier_count_showed(chicken):  # noqa: F811
    count(chicken, CHICKEN, 5, "kg", "agora tenho 5 kg de frango")
    assert money(chicken) == "R$ 60,00"
    chicken.new_session()
    with pytest.raises(SaborError):
        bought(chicken, "hoje não comprei nada", yes=False)
    assert money(chicken) == "R$ 60,00"


def test_nothing_today_leaves_an_older_doubt_open(accepted):
    withdraw(accepted)
    price(accepted, "camarão", 20)
    second_dish(accepted, "Moqueca", "camarão", 1000)
    accepted.new_session()
    result = bought(accepted, "hoje não comprei nada", yes=False)
    assert result["ela_nao_comprou"] == ["camarão"] and "creme de leite" in result["pergunte"]
    accepted.asks(result["pergunte"])
    bought(accepted, "sim", CREAM)
    assert money(accepted) == "R$ 24,50"


# ------------------------------------------------------------- answers to the questions of the tool


def cooked_with_a_known_purchase(table):
    bought(table, "comprei o creme de leite", CREAM)
    cooks(table)
    with pytest.raises(SaborError) as refused:
        bought(table, "não comprei o creme de leite", CREAM, yes=False)
    table.asks(refused.value.payload["como_resolver"].split("“")[1].split("”")[0])


@pytest.mark.parametrize("words", ["não", "não comprei", "não, eu não comprei"])
def test_her_no_settles_the_question_about_a_cooked_purchase(accepted, words):
    cooked_with_a_known_purchase(accepted)
    bought(accepted, words, CREAM, yes=False)
    assert money(accepted) == "R$ 0,00"


@pytest.mark.parametrize("words", ["sim", "comprei sim", "sim, eu comprei"])
def test_her_yes_keeps_the_cooked_purchase(accepted, words):
    cooked_with_a_known_purchase(accepted)
    bought(accepted, words, CREAM)
    assert money(accepted) == "R$ 4,50" and len(purchases_of(accepted)) == 1


@pytest.mark.parametrize("words", ["55 reais", "paguei 55", "55"])
def test_money_is_not_a_number_of_packages(chicken, words):  # noqa: F811
    bought(chicken, "comprei 1 pacote de frango", CHICKEN, packs=1)
    bought(chicken, "comprei mais 2 pacotes de frango", CHICKEN, packs=2)
    with pytest.raises(SaborError) as refused:
        bought(chicken, "me enganei, paguei 55 reais no frango", CHICKEN, paid=55)
    chicken.asks(refused.value.payload["como_resolver"].split("“")[1].split("”")[0])
    bought(chicken, words, CHICKEN, paid=55)
    assert purchases_of(chicken, "frango") == [(3, "55")]


def test_nothing_in_all_takes_every_purchase_out(chicken):  # noqa: F811
    bought(chicken, "comprei 1 pacote de frango", CHICKEN, packs=1)
    bought(chicken, "comprei mais 2 pacotes de frango", CHICKEN, packs=2)
    with pytest.raises(SaborError) as refused:
        bought(chicken, "me enganei, não comprei frango nenhum", CHICKEN, yes=False)
    chicken.asks(refused.value.payload["como_resolver"].split("“")[1].split("”")[0])
    bought(chicken, "nada", CHICKEN, yes=False)
    assert purchases_of(chicken) == []


# ------------------------------------------------------------- everyday words


@pytest.mark.parametrize(
    "words",
    [
        "a gente comprou o creme de leite",
        "a gente já comprou tudo",
        "acabei comprando o creme de leite",
        "levei o creme de leite",
        "gastei 4,50 no creme de leite",
        "minha vizinha comprou o creme de leite pra mim",
    ],
)
def test_everyday_ways_to_say_that_she_bought(accepted, words):
    bought(accepted, words, CREAM)
    assert shopping(accepted) == {} and money(accepted) == "R$ 4,50"


@pytest.mark.parametrize("lifts", [True, False])
def test_finding_it_for_a_price_is_for_the_reader_to_say(accepted, lifts):
    """It may be what she paid, or only the price of the shelf."""
    accepted.agent.reader = lambda question: verifier.Verdict(verifier.YES if lifts else verifier.NO, "teste")
    try:
        bought(accepted, "achei o creme de leite por 4,50", CREAM)
    except SaborError:
        assert not lifts
    assert shopping(accepted) == ({} if lifts else {"creme de leite": "R$ 4,50"})


@pytest.mark.parametrize("words", ["acabei não comprando o creme de leite", "só faltou o creme de leite"])
def test_everyday_ways_to_say_that_she_did_not(accepted, words):
    bought(accepted, words, CREAM, yes=False)
    assert shopping(accepted) == {"creme de leite": "R$ 4,50"}
    with pytest.raises(SaborError):
        bought(accepted, words, CREAM)


@pytest.mark.parametrize("paid", [18, 54])
def test_a_price_for_each_is_multiplied(chicken, paid):  # noqa: F811
    words = "comprei 3 pacotes de frango, paguei 18 reais cada um"
    if paid == 18:
        with pytest.raises(SaborError, match="cada"):
            bought(chicken, words, CHICKEN, packs=3, paid=18)
        assert money(chicken) == "R$ 60,00"
    else:
        bought(chicken, words, CHICKEN, packs=3, paid=54)
        assert money(chicken) == "R$ 54,00"


# ------------------------------------------------------------- found while attacking the fixes


def test_the_total_counts_what_the_cooked_dish_used(accepted):
    two_dishes_one_cooked(accepted)
    bought(accepted, "no total comprei 2 caixinhas de creme de leite", CREAM, packs=2)
    assert money(accepted) == "R$ 9,00" and shopping(accepted) == {}


def test_one_of_the_packages_is_not_all_of_them(chicken):  # noqa: F811
    bought(chicken, "comprei 3 pacotes de frango", CHICKEN, packs=3)
    with pytest.raises(SaborError):
        bought(chicken, "um dos pacotes de frango eu não comprei", CHICKEN, yes=False)
    assert purchases_of(chicken, "frango") == [(3, "60")]


def test_taking_it_to_someone_is_not_buying_it(accepted):
    with pytest.raises(SaborError):
        bought(accepted, "levei o creme de leite pra minha mãe", CREAM)


def test_the_price_of_the_same_packages_is_not_another_purchase(chicken):  # noqa: F811
    bought(chicken, "comprei 3 pacotes de frango", CHICKEN, packs=3)
    bought(chicken, "paguei 57 reais nos 3 pacotes de frango", CHICKEN, packs=3, paid=57)
    assert purchases_of(chicken, "frango") == [(3, "57")]


def test_a_total_paid_beside_one_more_is_asked_about(accepted):
    """13 may be the price of the two new ones, or of the three."""
    bought(accepted, "comprei o creme de leite", CREAM)
    with pytest.raises(SaborError, match="de qual compra"):
        bought(accepted, "comprei mais 2 caixinhas de creme de leite, no total paguei 13", CREAM, packs=2, paid=13)
    assert money(accepted) == "R$ 4,50"


# ------------------------------------------------------------- nothing leaves the account in silence


def test_money_that_leaves_is_told_to_her(accepted):
    bought(accepted, "comprei o creme de leite", CREAM)
    withdraw(accepted)
    result = bought(accepted, "me enganei, não comprei o creme de leite", CREAM, yes=False)
    assert money(accepted) == "R$ 0,00"
    assert "R$ 4,50" in result["saiu_da_conta"] and "R$ 0,00" in result["saiu_da_conta"]


def test_money_that_stays_says_nothing(accepted):
    assert "saiu_da_conta" not in bought(accepted, "comprei o creme de leite", CREAM)
    assert "saiu_da_conta" not in bought(accepted, "comprei mais 1 caixinha de creme de leite", CREAM, packs=1)


# ------------------------------------------------------------------- any order of events


def _says(table, r, kind, item) -> int:
    """What the first random test never says: a "no", and a purchase with its price. Returns the most that it may add to the account."""
    listed = purchases.on_the_list(table.agent.books().plans.values(), table.agent.books().state["offers"])
    if kind == "nothing today":
        bought(table, r.choice(["hoje não comprei nada", "hoje não comprei nada ainda"]), yes=False)
    elif kind == "not yet" and item in listed:
        bought(table, f"ainda não comprei {item}", item, yes=False)
    elif kind == "no more":
        bought(table, f"não comprei mais {item}", item, yes=False)
    elif kind == "with a price":
        packs, paid = r.randint(1, 3), r.randint(4, 15)
        bought(table, f"comprei {packs} pacotes de {item} por {paid} reais", item, packs=packs, paid=paid)
        return paid
    return 0


@pytest.mark.parametrize("seed", range(16))
def test_no_order_of_events_takes_out_a_purchase_she_did_not_deny(table, seed):
    """What she told, and what a cooked dish used while the list asks for more, stays as it is until she corrects it."""
    r = random.Random(seed)
    table.kitchen_is_ready()
    for name, (pack, unit, reais) in SHOP.items():
        price(table, name, reais, pack, unit)
    for name in ("Moqueca", "Bobó", "Canja"):
        amounts = [{"name": n, "quantity": r.choice([300, 1200, 2500]), "unit": "g"} for n in r.sample(list(SHOP), 2)]
        table.escondidinho(name=name, ingredients=amounts)
    done = []
    for _ in range(14):
        books = table.agent.books()
        listed = purchases.on_the_list(books.plans.values(), books.state["offers"])
        rows = books.state.get(purchases.PAID, [])
        safe = {p["id"]: p["total"] for p in rows if p.get("told") or (p.get("cooked") and p["item"] in listed)}
        fits = {k: [d for d, x in books.state["dishes"].items() if x["status"] == s] for k, s in FROM.items()}
        says = ["nothing today", "not yet", "no more", "with a price"]
        kind = r.choice([k for k in fits if fits[k]] * 2 + ["bought", "bought more"] + says)
        item, dish = r.choice(list(SHOP)), r.choice(fits.get(kind) or ["moqueca"])
        done.append(f"{kind} {item} {dish}")
        most = 0
        try:
            most = _says(table, r, kind, item) if kind in says else _act(table, r, kind, item, dish)
        except SaborError as refused:
            done[-1] += f": refused, {refused}"
        table.asks("Anotado.")  # without a reply in between, the same words twice are one message
        after = {p["id"]: p["total"] for p in table.agent.books().state.get(purchases.PAID, [])}
        assert safe.items() <= after.items(), done
        if kind in says:
            grew = sum(map(Decimal, after.values())) - sum(Decimal(p["total"]) for p in rows)
            assert grew <= most, done  # one purchase is charged once
