"""She says yes and goes on talking: she repeats the numbers, complains, or asks how much is left. It is still a yes, and nothing else is."""

import pytest

from sabor import asides
from sabor.consultant import SaborError

from .test_purchases import CHICKEN, chicken, money  # noqa: F401
from .test_purchases_open_question import ALL, packs, pair, reply, turn  # noqa: F401
from .test_purchases_review import CREAM
from .test_purchases_second_review import purchases_of
from .test_purchases_third_review import told  # noqa: F401

# ------------------------------------------------------------- the account has 3 for R$ 60, and she reads "5 for R$ 100"


@pytest.mark.parametrize(
    "words",
    [
        "Isso mesmo, moça! São 5 pacotes, no total R$ 100,00. Eu tinha 80 reais para gastar. Quanto sobra agora?",
        "Isso mesmo, são 5 pacotes e deu R$ 100,00. Mas você ainda não me disse quanto sobra dos 80 reais, moça. Pode me falar?",
        "Sim, moça! Comprei 5 pacotes e paguei R$ 100,00 no total. Agora me diz quanto sobra dos 80.",
        "Moça, já falei sim duas vezes! Comprei 5 pacotes de frango e paguei R$ 100,00. Não precisa perguntar de novo. Quanto sobra?",
        "Já falei, moça! São 5 pacotes de frango e deu R$ 100,00. Agora me diz quanto sobra dos 80 reais.",
        "Moça, eu já disse: são 5 pacotes e deu R$ 100,00 no total. Agora me fala logo, quanto sobra dos 80 reais?",
        "Sim! Quanto sobra?",
        "sim, quanto eu ainda tenho dos 80?",
        "Isso. E quanto ainda posso gastar?",
        "sim, sobra quanto?",
        "sim, moça. Sobra quanto?",
        "já falei que sim! sobra quanto agora?",
        "sim, qual o saldo?",
        "sim! ainda sobra dinheiro?",
        "isso mesmo, quanto dinheiro ainda tem?",
        "isso, quanto falta gastar?",
        "sim quanto sobra",
        "sim, dá pra comprar o arroz ainda?",
        "sim, ainda tenho dinheiro pro arroz?",
        "sim, gastei 100 reais no total",
        "isso, gastei 100 reais em 5 pacotes",
        "Sim, moça. E quanto eu gastei até agora?",
        "sim, comprei 5 pacotes e gastei 100, quanto sobra pra eu gastar?",
        "sim, vamos continuar",
        "sim, e agora?",
        "são 5 pacotes e deu 100 reais",
        "sim, no total 5",
        "sim, no total 100 reais",
        "sim, no total deu 100 reais",
        "sim, fiquei com 5",
        "sim, 5 pacotes de peito de frango por 100 reais",
        "sim, quanto que sobra?",
        "sim, quanto sobrou pra mim?",
        "sim, sobrou alguma coisa?",
        "sim, já gastei tudo?",
        "sim, passei dos 80?",
        "sim, quanto falta pra 80?",
        "sim, quanto falta pra chegar nos 80?",
        "sim, tá certo. e agora, quanto sobra pro próximo prato?",
    ],
)
def test_a_yes_with_talk_around_it_is_a_yes(told, words):  # noqa: F811
    assert "você comprou 5 embalagens" in reply(told, "comprei mais 2 pacotes de frango", CHICKEN, packs=2)
    assert reply(told, words, CHICKEN, packs=5, paid=100) == ""
    assert packs(told) == 5 and money(told) == "R$ 100,00"


@pytest.mark.parametrize(
    "words",
    [
        "isso mesmo? não foram 4?",
        "sim, mas devolvi 1. Quanto sobra?",
        "sim. Comprei mais 3 pacotes. Quanto sobra?",
        "sim, e agora comprei 2 pacotes de frango",
        "sim, e comprei mais 2 pacotes de frango",
        "sim, e peguei 2 pacotes de frango. Quanto sobra?",
        "sim, fiquei com 2",
        "sim, já gastei tudo, foram 6 pacotes",
        "sim, passei dos 80, foram 120",
        "sim, faltou 1 pacote. Quanto sobra?",
        "sim, fiquei com 2 pacotes",
        "sim, no total 2",
        "sim, no total são 2 pacotes",
        "sim, são 6 pacotes e deu R$ 120,00. Quanto sobra?",
        "são 5 pacotes e deu R$ 90,00. Quanto sobra?",
        "comprei 5 pacotes. Quanto sobra?",
        "são 5 pacotes?",
        "quanto sobra dos 80?",
        "não. Quanto sobra?",
        "sim, quanto sobra, mas foram 4",
        "sim, quanto sobra, foram 4 na verdade",
        "sim, quanto sobra, já que foram só 4",
        "sim, quanto sobra, errei, eram 4",
        "sim, quanto sobra, porque um eu ganhei",
        "sim, quanto sobra tirando um que estragou",
        "sim, quanto sobra sem contar 1 que é da minha irmã",
        "sim quanto sobra foram 4",
        "sim, quanto sobra com os 4 que ficaram?",
        "sim, dá pra comprar arroz com o que sobrou dos 4?",
        "não quanto sobra",
        "não, quanto dinheiro ainda tenho?",
        "comprei 6, devolvi 2, fiquei com 5 e paguei 100 no total",
        "eu já disse que não",
        "sim, quanto sobra se eu devolver 1?",
    ],
)
def test_talk_that_changes_something_or_has_no_yes_is_not_a_yes(told, words):  # noqa: F811
    reply(told, "comprei mais 2 pacotes de frango", CHICKEN, packs=2)
    assert reply(told, words, CHICKEN)
    assert packs(told) == 3 and money(told) == "R$ 60,00"


def test_a_question_about_the_money_left_does_not_hide_what_she_has_at_home(told):  # noqa: F811
    reply(told, "comprei mais 2 pacotes de frango", CHICKEN, packs=2)
    assert reply(told, "sim, mas 1 eu já tinha em casa. Quanto sobra?", CHICKEN)
    assert packs(told) == 3


@pytest.mark.parametrize(
    "words",
    [
        "Já falei, moça! São 5 pacotes de frango e deu R$ 100,00. Agora me diz quanto sobra dos 80 reais.",
        "Moça, eu já disse: são 5 pacotes e deu R$ 100,00 no total. Agora me fala logo, quanto sobra dos 80 reais?",
        "comprei 5 pacotes e paguei 100 reais. Eu tinha 80 reais para gastar, quanto sobra?",
    ],
)
def test_the_total_that_was_asked_is_saved_with_talk_around_it(told, words):  # noqa: F811
    told.asks("No total, quantas embalagens de peito de frango você comprou, e quanto pagou?")
    assert reply(told, words, CHICKEN, packs=5, paid=100) == ""
    assert packs(told) == 5 and money(told) == "R$ 100,00"


@pytest.mark.parametrize(
    "words",
    [
        "Isso mesmo, moça! Comprei 3, devolvi 1, fiquei com 2 pacotes, e paguei R$ 40,00 no total. Agora, quanto sobra dos 80?",
        "Isso, comprei 3 e devolvi 1. Quanto sobra?",
        "sim, moça! Fiquei com 2 pacotes e paguei R$ 40,00 no total.",
    ],
)
def test_a_yes_that_tells_the_return_again_is_a_yes(told, words):  # noqa: F811
    told.asks("No total, você comprou 2 embalagens de peito de frango e pagou R$ 40,00, certo?")
    assert reply(told, words, CHICKEN, packs=2, paid=40) == ""
    assert purchases_of(told, "frango") == [(2, "40")]


@pytest.mark.parametrize("numbers", [{}, {"paid": 57}])
def test_a_price_after_the_question_about_the_money_is_heard(table, chicken, numbers):  # noqa: F811
    words = "comprei o frango, quanto sobra, foi 57 reais tudo"
    asked = reply(table, words, CHICKEN, **numbers)
    if numbers:
        assert asked == "" and purchases_of(table, "frango") == [(3, "57")]
    else:
        assert "paid" in asked and not purchases_of(table, "frango")


# ------------------------------------------------------------- an item that she names with her yes is never dropped

BOTH = [{"ingredient": CREAM}, {"ingredient": "requeijão"}]


@pytest.mark.parametrize(
    "words",
    [
        "sim, mais o requeijão",
        "sim, junto com o requeijão",
        "sim, com o requeijão",
        "sim, os dois",
        "isso, os dois",
        "sim, ambos",
        "sim, as duas coisas",
    ],
)
def test_the_other_return_is_asked_about(pair, words):  # noqa: F811
    turn(pair, "devolvi o creme de leite", BOTH[:1], yes=False)
    pair.says(words)
    asked = said(pair, words, yes=False)
    assert "requeijão ficaram com você" in asked
    assert "requeijao" in pair.store.read()["to_confirm"]


@pytest.mark.parametrize(
    "words",
    [
        "sim, mais um pote de requeijão",
        "sim, mais requeijão",
        "sim, requeijão mais um pote",
        "sim, com mais 1 requeijão",
        "isso mesmo, mais o requeijão",
        "sim, fora o requeijão",
        "isso mesmo, com um requeijão a mais",
        "sim, os dois",
        "sim, comprei os dois",
    ],
)
def test_the_other_purchase_is_asked_about(pair, words):  # noqa: F811
    turn(pair, "comprei mais 1 caixinha de creme de leite", [BOTH[0] | {"packs": 1}])
    assert "requeijão" in said(pair, words)
    assert "requeijao" in pair.store.read()["to_confirm"]


@pytest.mark.parametrize(
    "words",
    [
        "Isso. Quanto sobra com o requeijão que levei também?",
        "sim, quanto sobra agora que gastei 10 no requeijão?",
        "sim, quanto sobra contando o requeijão que veio junto?",
        "sim, quanto ainda tenho depois do requeijão?",
    ],
)
def test_an_item_inside_the_question_about_the_money_is_not_lost(pair, words):  # noqa: F811
    turn(pair, "comprei mais 1 caixinha de creme de leite", [BOTH[0] | {"packs": 1}])
    pair.says(words)
    with pytest.raises(SaborError):
        pair.agent.purchase_done("s1", True, words, BOTH)
    assert money(pair) == "R$ 14,50"


def test_a_plain_yes_still_says_nothing_about_the_other_item(pair):  # noqa: F811
    turn(pair, "comprei mais 1 caixinha de creme de leite", [BOTH[0] | {"packs": 1}])
    assert "requeijão" not in said(pair, "sim")
    assert purchases_of(pair, "requeijão") == [(1, "10")] and "to_confirm" not in {k for k, v in pair.store.read().items() if v}


def test_an_and_before_the_price_does_not_speak_of_the_other_item(pair):  # noqa: F811
    turn(pair, "devolvi os dois", BOTH, yes=False)
    pair.asks("No total, quantas embalagens de requeijão você comprou, e quanto pagou?")
    pot = {"ingredient": "requeijão", "packs": 2, "paid": 21}
    asked = turn(pair, "são 2 potes e deu 21 reais", [pot, {"ingredient": "peito de frango"}])
    assert "frango" not in asked and purchases_of(pair, "requeijão") == [(2, "21")]


def test_the_question_about_one_more_without_a_verb_waits_for_her(pair):  # noqa: F811
    pot = [{"ingredient": "requeijão", "packs": 1}]
    assert "requeijão" in turn(pair, "mais 1 requeijão", pot)
    assert pair.store.read()["to_confirm"]["requeijao"]["money"]
    assert "quantas embalagens de requeijão" in turn(pair, "sim", pot)
    turn(pair, "2, paguei 20 reais", [{"ingredient": "requeijão", "packs": 2, "paid": 20}])
    assert purchases_of(pair, "requeijão") == [(2, "20")] and not pair.store.read()["to_confirm"]


def said(table, words, yes=True) -> str:
    """Everything that the tool tells the agent to ask, and what is still open afterwards."""
    turn(table, words, BOTH, yes=yes)
    return " ".join(table.agent.menu_summary()["alertas"])


@pytest.mark.parametrize(
    ("words", "kept"),
    [
        ("sim, agora gastei 80 e quanto sobra?", "sim, agora gastei 80."),
        ("gastei 80 reais no total, quanto ainda tenho?", "gastei 80 reais no total."),
        ("sim, já tenho 2", "sim, já tenho 2"),
        ("sim, tenho 80", "sim, tenho 80"),
        ("comprei 2, sobra 1", "comprei 2, sobra 1"),
        ("paguei 13,50, quanto sobra", "paguei 13,50"),
        ("não comprei, tenho em casa", "não comprei, tenho em casa"),
        ("já falei que não, quanto sobra", "não"),
        ("sim, dá frango", "sim, dá frango"),
        ("quanto sobra dos 80?", "quanto sobra dos 80?"),
        ("não me lembro quanto gastei", "não me lembro"),
        ("sim, quanto sobra dos 5?", "sim, quanto sobra dos 5?"),
        ("sim, dá pra comprar o requeijão que levei?", "sim, dá pra comprar o requeijão que levei?"),
    ],
)
def test_only_known_words_about_her_money_are_set_apart(words, kept):
    assert asides.without(words) == kept
