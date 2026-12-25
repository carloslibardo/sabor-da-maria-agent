"""The first message about a price fits on a phone: the short cost first, the full account only when she asks."""

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from sabor import catalog, views
from sabor.proof import Heard, Refusal, confirms

ROOT = Path(__file__).resolve().parents[2]
DISH = "escondidinho-de-frango"
SHORT = "Os ingredientes custam R$ 20,04 e dão 6 porções: R$ 3,34 cada. O que mais pesa: peito de frango (R$ 8,40) e batata (R$ 6,00)."


def skill(name: str) -> str:
    return " ".join((ROOT / f"skills/{name}/SKILL.md").read_text(encoding="utf-8").split())


def test_the_cost_also_comes_in_one_short_line(accepted):
    assert accepted.agent.price_scenarios("s1", DISH)["custo_em_uma_frase"] == SHORT
    assert accepted.agent.price_scenarios("s1", DISH, prices=[20])["custo_em_uma_frase"] == SHORT


def plan(*costs: str):
    lines = [
        SimpleNamespace(cost=Decimal(cost), need=SimpleNamespace(name=f"Item {n}", quantity=Decimal(1)))
        for n, cost in enumerate(costs, 1)
    ]
    return SimpleNamespace(lines=lines, cost=sum((line.cost for line in lines), Decimal(0)))


@pytest.mark.parametrize(
    ("costs", "servings", "line"),
    [
        (["2", "9", "5"], 4, "Os ingredientes custam R$ 16,00 e dão 4 porções: R$ 4,00 cada. O que mais pesa: item 2 (R$ 9,00) e item 3 (R$ 5,00)."),
        (["8"], 2, "Os ingredientes custam R$ 8,00 e dão 2 porções: R$ 4,00 cada. O que mais pesa: item 1 (R$ 8,00)."),
        (["8"], 1, "Os ingredientes custam R$ 8,00 e dão 1 porção: R$ 8,00 cada. O que mais pesa: item 1 (R$ 8,00)."),
        (["0"], 2, "Os ingredientes custam R$ 0,00 e dão 2 porções: R$ 0,00 cada."),
    ],
)  # fmt: skip
def test_the_short_line_names_the_two_heaviest_at_most(costs, servings, line):
    assert views.cost_line(plan(*costs), servings) == line


def test_after_the_yes_the_price_comes_before_the_shopping_list(ready):
    done = ready.accepts()
    assert done["compras"] is not None
    assert "price_scenarios" in done["proximo_passo"]
    assert "resumo" in done["proximo_passo"]
    assert "mostre a lista" not in done["proximo_passo"]


def test_the_skills_agree_on_the_short_price_message():
    pricing, menu = skill("precificacao-delivery"), skill("consultoria-cardapio")
    assert "copie `custo_em_uma_frase`" in pricing
    assert "Só se ela perguntar de onde vem o custo ou mostrar dúvida" in pricing
    assert "passe a lista de compras" not in menu
    assert "a lista de compras vai no resumo" in menu


def test_the_search_opens_more_than_one_page_at_once():
    assert "duas ou três páginas na mesma chamada de `web_extract`" in skill("pesquisa-receitas")


# ------------------------------------------------------------ "posso usar as 4, então as 2 do prato cabem": what comes around it counts too

QUOTE = "Posso usar as 4 bocas ao mesmo tempo"
ALL_FOUR = f"{QUOTE}, então as 2 da panqueca cabem."


def burners(said: str, value: int):
    told = Heard("s1", 1, QUOTE, said, asked="Quantas bocas do fogão você pode usar ao mesmo tempo?")
    answer = confirms(told, catalog.subject("bocas", "bocas do fogão"), "yes", value)
    return answer if isinstance(answer, Refusal) else None


@pytest.mark.parametrize(
    "before",
    ["Só 2 acendem.", "As outras duas não acendem.", "Uma boca tá quebrada.", "Só uso duas bocas.", "Duas bocas são fracas."],
)
def test_a_limit_told_just_before_holds_the_number(before):
    assert burners(f"{before} {ALL_FOUR}", 4)


@pytest.mark.parametrize(
    "before",
    ["Meu fogão tem 4 bocas.", "Funciona sim!", "Não tenho batedeira.", "Somos 2 em casa.", "Tenho 2 panelas grandes."],
)
def test_other_things_told_before_do_not(before):
    assert burners(f"{before} {ALL_FOUR}", 4) is None


@pytest.mark.parametrize("then", ["Mas será que dá mesmo?", "Acho que sim, né?", "Sei lá, né?"])
def test_a_doubt_asked_right_after_holds_the_number(then):
    assert burners(f"{ALL_FOUR} {then}", 4)


@pytest.mark.parametrize(
    "then", ["As de trás tão ruins, atrapalha?", "As de trás nem ligam, tem problema?", "Metade tá quebrada, tem problema?"]
)
def test_a_fault_told_as_a_question_does_not_leave_three(then):
    assert burners(f"{ALL_FOUR} {then}", 4)
    assert burners(f"{ALL_FOUR} {then}", 3)


def test_asking_the_price_next_still_takes_nothing_back():
    assert burners(f"{ALL_FOUR} Quanto custa a panqueca por porção?", 4) is None
