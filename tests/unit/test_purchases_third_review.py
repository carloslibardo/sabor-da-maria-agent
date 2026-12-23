"""What the third review found. With a purchase in the account, a message that is not fully understood becomes a question about the total."""

import pytest

from sabor.consultant import SaborError

from .test_purchases import CHICKEN, bought, chicken, count, money, price, shopping, withdraw  # noqa: F401
from .test_purchases_review import CREAM, cooks, ribs, second_dish  # noqa: F401
from .test_purchases_second_review import purchases_of, two_dishes_one_cooked, with_shrimp


def asked(refused) -> str:
    return refused.value.payload["como_resolver"].split("“")[1].split("”")[0]


def asks_the_total(table, words, item, *, yes=True, **numbers) -> None:
    """Nothing changes, and the next thing the agent says is the question about the total."""
    before = table.store.read().get("purchases", []), money(table)
    with pytest.raises(SaborError) as refused:
        bought(table, words, item, yes=yes, **numbers)
    assert (table.store.read().get("purchases", []), money(table)) == before
    assert "quanto pagou" in asked(refused)
    table.asks(asked(refused))


@pytest.fixture
def told(chicken):  # noqa: F811
    """3 packages of 1 kg, R$ 60.00."""
    bought(chicken, "comprei 3 pacotes de frango", CHICKEN, packs=3)
    return chicken


# ------------------------------------------------------------- the price of one, or of all


@pytest.mark.parametrize(
    "words, packs, paid",
    [
        ("comprei 3 pacotes de frango de 1 kg cada por 57 reais", 3, 57),
        ("comprei 3 pacotes de frango de 1 kg cada um e paguei 57 reais", 3, 57),
        ("comprei 3 pacotes de frango a 18 reais o pacote", 3, 54),
        ("comprei 3 pacotes de frango, 18 reais por pacote", 3, 54),
        ("comprei 3 pacotes de frango a 18 cada", 3, 54),
        ("comprei 3 pacotes de frango, cada um por 18 reais", 3, 54),
    ],
)
def test_the_price_of_each_package_is_known_by_its_place(chicken, words, packs, paid):  # noqa: F811
    bought(chicken, words, CHICKEN, packs=packs, paid=paid)
    assert purchases_of(chicken, "frango") == [(packs, str(paid))]


@pytest.mark.parametrize(
    "words", ["comprei 3 pacotes de frango a 18 reais o pacote", "comprei 3 pacotes de frango, 18 reais por pacote"]
)
def test_the_price_of_one_package_is_not_the_total(chicken, words):  # noqa: F811
    with pytest.raises(SaborError, match="cada"):
        bought(chicken, words, CHICKEN, packs=3, paid=18)


def test_the_price_of_each_belongs_to_its_item(accepted):
    with_shrimp(accepted)
    words = "comprei 2 caixinhas de creme de leite por 9 reais e 2 pacotes de camarão a 19 cada um"
    accepted.says(words)
    items = [{"ingredient": CREAM, "packs": 2, "paid": 9}, {"ingredient": "camarão", "packs": 2, "paid": 38}]
    accepted.agent.purchase_done("s1", True, words, items)
    assert money(accepted) == "R$ 47,00"


@pytest.mark.parametrize(
    "words",
    ["paguei 19 em cada pacote de frango", "paguei 19 no pacote de frango", "paguei 19 reais em cada um dos pacotes de frango"],
)
def test_the_price_of_each_is_known_also_when_she_does_not_count_them(told, words):
    with pytest.raises(SaborError, match="cada"):
        bought(told, words, CHICKEN, paid=19)
    assert money(told) == "R$ 60,00"
    bought(told, words, CHICKEN, paid=57)
    assert purchases_of(told, "frango") == [(3, "57")]


def test_the_price_of_a_kilo_is_not_the_total(ribs):  # noqa: F811
    words = "comprei 2 kg de costela a 40 reais cada quilo"
    with pytest.raises(SaborError, match="cada"):
        bought(ribs, words, "costela", amount=2, unit="kg", paid=40)
    bought(ribs, words, "costela", amount=2, unit="kg", paid=80)
    assert money(ribs) == "R$ 80,00"


# ------------------------------------------------------------- one more, or the total


@pytest.mark.parametrize(
    "words",
    [
        "comprei mais creme de leite, no total são 3 caixinhas",
        "comprei mais creme de leite, agora são 3 caixinhas no total",
        "comprei mais creme de leite, ao todo foram 3 caixinhas",
    ],
)
def test_the_total_is_not_added_to_the_first(accepted, words):
    bought(accepted, "comprei o creme de leite", CREAM)
    try:
        bought(accepted, words, CREAM, packs=3)
    except SaborError:
        accepted.asks("No total, quantas embalagens de creme de leite você comprou, e quanto pagou?")
        bought(accepted, "3", CREAM, packs=3)
    assert money(accepted) == "R$ 13,50"


@pytest.mark.parametrize(
    "words",
    [
        "comprei mais creme de leite, agora tenho 3 caixinhas",
        "comprei mais algumas caixinhas de creme de leite, no total tenho 3",
        "comprei mais 1 caixinha de creme de leite, no total são 3",
    ],
)
def test_numbers_that_do_not_add_up_are_asked_about(accepted, words):
    bought(accepted, "comprei o creme de leite", CREAM)
    asks_the_total(accepted, words, CREAM, packs=3) if "mais 1" not in words else asks_the_total(accepted, words, CREAM, packs=1)
    bought(accepted, "3", CREAM, packs=3)
    assert money(accepted) == "R$ 13,50"


@pytest.fixture
def asked_for_another(told):
    """The dish that needed one more package is gone, and the agent asks if she bought that one."""
    second_dish(told, "Canja", CHICKEN, 1000)
    told.asks(withdraw(told, "desisti da canja", "canja")["pergunte"])
    return told


@pytest.mark.parametrize("words", ["comprei só 1 pacote", "comprei 1 só"])
def test_only_one_more_does_not_replace_the_three(asked_for_another, words):
    asks_the_total(asked_for_another, words, CHICKEN, packs=1)
    bought(asked_for_another, "4", CHICKEN, packs=4)
    assert purchases_of(asked_for_another, "frango") == [(4, "80")]


@pytest.mark.parametrize("yes, words", [(True, "comprei 1 só"), (False, "não, comprei 1 só"), (False, "não, comprei só uma")])
def test_a_count_that_the_account_does_not_have_is_asked_about_also_without_the_field(asked_for_another, yes, words):
    asks_the_total(asked_for_another, words, CHICKEN, yes=yes)


@pytest.mark.parametrize("words", ["sim, mas comprei só 1 pacote", "sim, só comprei 1"])
def test_yes_but_only_one_is_one_more(asked_for_another, words):
    bought(asked_for_another, words, CHICKEN, packs=1)
    assert money(asked_for_another) == "R$ 80,00"


@pytest.mark.parametrize(
    "words",
    [
        "comprei 3 pacotes de frango mais o camarão",
        "sim, comprei 3 pacotes de frango mais 1 de camarão",
        "comprei 3 pacotes de frango no outro mercado",
    ],
)
def test_mais_that_means_and_is_not_another_purchase(chicken, words):  # noqa: F811
    price(chicken, CHICKEN, 10)
    price(chicken, "camarão", 20)
    second_dish(chicken, "Moqueca", "camarão", 1000)
    count(chicken, CHICKEN, 5, "kg", "agora tenho 5 kg de frango")
    try:
        bought(chicken, words, CHICKEN, packs=3)
    except SaborError as refused:
        chicken.asks(refused.payload["como_resolver"].split("“")[1].split("”")[0])
        bought(chicken, "3", CHICKEN, packs=3)
    assert purchases_of(chicken, "frango") == [(3, "30")] and money(chicken) == "R$ 50,00"


@pytest.mark.parametrize(
    "words",
    [
        "me enganei no preço do frango, foi 57. Comprei 2 caixinhas de creme de leite",
        "devolvi o camarão. Comprei 2 caixinhas de creme de leite",
        "me enganei no preço do frango, foi 57. E comprei mais 2 caixinhas de creme de leite",
    ],
)
def test_a_correction_of_one_item_does_not_reach_another(accepted, words):
    price(accepted, "camarão", 20)
    bought(accepted, "comprei o creme de leite", CREAM)
    second_dish(accepted, "Strogonoff", CREAM, 400)
    assert money(accepted) == "R$ 13,50"
    asks_the_total(accepted, words, CREAM, packs=2)
    bought(accepted, "3", CREAM, packs=3)
    assert money(accepted) == "R$ 13,50" and shopping(accepted) == {}


def test_one_is_not_the_two_that_the_list_asks(accepted):
    bought(accepted, "comprei o creme de leite", CREAM)
    second_dish(accepted, "Strogonoff", CREAM, 400)
    with pytest.raises(SaborError, match="não sei quantas compras"):
        bought(accepted, "meu marido comprou 1 creme de leite", CREAM, packs=1)
    assert purchases_of(accepted) == [(1, "4.50")]


# ------------------------------------------------------------- giving back a part


@pytest.mark.parametrize("gone", [False, True])
@pytest.mark.parametrize(
    "words",
    [
        "devolvi 1 kg de frango",
        "devolvi um quilo de frango",
        "me enganei, 1 kg de frango eu não comprei",
        "devolvi metade do frango",
        "devolvi uma parte do frango",
        "devolvi quase todo o frango",
        "me enganei, não comprei todos os pacotes de frango",
    ],
)
def test_a_part_is_never_everything(told, words, gone):
    if gone:
        withdraw(told)
    asks_the_total(told, words, CHICKEN, yes=False)
    bought(told, "2", CHICKEN, packs=2)
    assert purchases_of(told, "frango") == [(2, "40")]


@pytest.mark.parametrize("words", ["não paguei o frango ainda", "ainda não paguei o frango"])
def test_what_she_still_owes_is_not_given_back(told, words):
    asks_the_total(told, words, CHICKEN, yes=False)
    assert money(told) == "R$ 60,00"


def test_a_piece_of_the_meat_is_not_all_of_it(ribs):  # noqa: F811
    bought(ribs, "comprei 1 kg de costela", "costela", amount=1, unit="kg")
    asks_the_total(ribs, "devolvi um pedaço da costela", "costela", yes=False)


@pytest.mark.parametrize("words", ["devolvi só 1", "devolvi 1, fiquei com 2", "2, devolvi só 1"])
def test_what_she_gave_back_is_not_what_stayed(told, words):
    asks_the_total(told, "devolvi 1 pacote de frango", CHICKEN, yes=False)
    with pytest.raises(SaborError):
        bought(told, words, CHICKEN, yes=False)
    assert purchases_of(told, "frango") == [(3, "60")]


@pytest.mark.parametrize("words", ["devolvi 1, fiquei com 2", "2, devolvi só 1", "fiquei com 2", "2"])
def test_what_stayed_is_saved(told, words):
    asks_the_total(told, "devolvi 1 pacote de frango", CHICKEN, yes=False)
    bought(told, words, CHICKEN, packs=2)
    assert purchases_of(told, "frango") == [(2, "40")]


def test_what_went_back_is_not_saved_as_what_stayed(told):
    asks_the_total(told, "devolvi 1 pacote de frango", CHICKEN, yes=False)
    with pytest.raises(SaborError):
        bought(told, "devolvi só 1", CHICKEN, packs=1)
    assert purchases_of(told, "frango") == [(3, "60")]


# ------------------------------------------------------------- a "no" that is not about what is in the account


@pytest.mark.parametrize(
    "words",
    [
        "hoje não comprei o creme de leite, não tinha aqui no mercadinho",
        "ainda não comprei o creme de leite, achei que já tinha em casa",
        "não comprei o creme de leite, já tinha acabado no mercado",
        "ainda não comprei o creme de leite, não tinha em casa e preciso comprar",
    ],
)
def test_the_cooked_purchase_stays_whatever_the_reason(accepted, words):
    two_dishes_one_cooked(accepted)
    bought(accepted, words, CREAM, yes=False)
    assert money(accepted) == "R$ 9,00" and shopping(accepted) == {"creme de leite": "R$ 4,50"}


@pytest.mark.parametrize("gone", [False, True])
@pytest.mark.parametrize(
    "words",
    [
        "me enganei, não comprei outro",
        "na verdade não comprei mais creme de leite",
        "ah, me enganei, não comprei mais não",
        "me enganei, não comprei mais nada",
        "na verdade eu não comprei nada mais",
    ],
)
def test_not_buying_another_keeps_the_first(accepted, words, gone):
    result = count(accepted, CREAM, 400, "g", "comprei o creme de leite, agora tenho 400 g de creme de leite")
    if gone:
        result = withdraw(accepted)
    accepted.asks(result["pergunte"])
    bought(accepted, words, CREAM, yes=False)
    assert purchases_of(accepted) == [(1, "4.50")] and money(accepted) == "R$ 4,50"


def test_i_was_wrong_alone_does_not_say_about_what(accepted):
    accepted.asks(count(accepted, CREAM, 400, "g", "comprei o creme de leite, agora tenho 400 g de creme de leite")["pergunte"])
    asks_the_total(accepted, "não, me enganei", CREAM, yes=False)


# ------------------------------------------------------------- what the result says


def test_paying_less_than_planned_is_not_money_that_left(accepted):
    assert "saiu_da_conta" not in bought(accepted, "comprei o creme de leite por 4 reais", CREAM, paid=4)


def test_a_purchase_taken_back_is_told_also_when_the_dish_needs_it_again(told):
    result = bought(told, "devolvi os 3 pacotes de frango", CHICKEN, yes=False)
    assert "R$ 60,00" in result["saiu_da_conta"] and money(told) == "R$ 60,00"


def test_an_answer_about_another_item_is_saved(accepted):
    with_shrimp(accepted)
    accepted.asks(count(accepted, CREAM, 400, "g", "comprei o creme de leite, agora tenho 400 g de creme de leite")["pergunte"])
    bought(accepted, "não, comprei só o camarão", "camarão")
    assert "camarão" not in shopping(accepted)


@pytest.mark.parametrize("tail", ["e nada de camarão", "e vi o camarão a 30 reais", "sem o camarão"])
def test_naming_a_thing_is_not_buying_it(accepted, tail):
    with_shrimp(accepted)
    result = bought(accepted, f"comprei o creme de leite {tail}")
    assert result["ela_comprou"] == ["creme de leite"] and shopping(accepted) == {"camarão": "R$ 20,00"}
