"""The first message about a price fits on a phone: the short cost first, the full account only when she asks."""

import re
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


@pytest.mark.parametrize("closing", [r"que é a escolha: \"(.+?)\"", r"em uma pergunta aberta: \"(.+?)\""])
def test_the_message_the_skill_asks_for_fits_the_limit(accepted, closing):
    pricing = skill("precificacao-delivery")
    quoted = {
        name: re.search(rf"\*\*{name}\*\*: .*?\"(.+?)\"[,.]?(?= \d\. \*\*| Só se)", pricing).group(1)
        for name in ("Taxa", "Opções")
    }
    question = re.search(closing, pricing).group(1)
    told = accepted.agent.price_scenarios("s1", DISH)
    message = " ".join([told["custo_em_uma_frase"], quoted["Taxa"], *told["diga_sempre"], *[quoted["Opções"]] * 3, question])
    assert "R$ 9,00" in quoted["Taxa"] and "lucra" in quoted["Opções"]
    assert len(re.sub(r"R\$ ", "R$", message).split()) <= 90


def test_over_the_budget_the_way_out_comes_in_the_same_message():
    menu = skill("consultoria-cardapio")
    assert "Se vier `passa_do_orcamento`, diga já nesta mensagem quanto dá, que não cabe nos R$ 80,00" in menu
    assert "Se ela não pode mudar a receita, a saída é outro prato" in menu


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
    [
        *(
            "Só 2 acendem.",
            "As outras duas não acendem.",
            "Uma boca tá quebrada.",
            "Só uso duas bocas.",
            "Duas bocas são fracas.",
        ),
        *("Só duas pegam.", "Duas não pegam.", "Só consigo usar duas.", "Só dá pra usar 2.", "Só funcionam 2.", "Uma queimou."),
        *(
            "Só uso as da frente.",
            "Tenho 2 bocas e forno.",
            "As de trás nem ligam.",
            "Nem todas acendem.",
            "Metade não funciona.",
        ),
        *("Meu fogão tem 2 bocas.", "Meu fogão tá ruim.", "Não consigo usar todas as bocas.", "Só uso 2 por vez."),
        *(
            "Nem todas.",
            "Duas das 4 não acendem.",
            "Duas bocas do meu fogão não acendem.",
            "Uma delas quebrou.",
            "Pra mim só dá 2.",
        ),
        *("Só a metade das bocas.", "Só metade funciona.", "As bocas de trás queimaram.", "Uma já não acende mais."),
        *(
            "Duas estão quebradas.",
            "Meu fogão tem 2 bocas grandes.",
            "Só 2 bocas grandes funcionam.",
            "Meu fogão só usa 2 bocas.",
        ),
        *("Uma não tá boa.", "Uma tá com problema.", "Duas pararam de funcionar.", "Tá com duas ruins.", "Duas tão entupidas."),
        *("No máximo 2.", "Uso no máximo duas.", "Meu fogão é de 2 bocas.", "Só tem duas boas.", "Uso uma por vez."),
    ],
)
def test_a_limit_told_just_before_holds_the_number(before):
    for said in (ALL_FOUR, f"{QUOTE}."):
        assert all(burners(f"{before} {said}", value) for value in (1, 2, 3, 4))
        assert burners(f"{before} {said}", 4).soft, "the second reader may still find a clear yes"
        assert not burners(f"{before} {said}", 6).soft, "a number she never said is not for the reader"


@pytest.mark.parametrize(
    "before",
    [
        *("Meu fogão tem 4 bocas.", "Funciona sim!", "Não tenho batedeira.", "Somos 2 em casa.", "Tenho 2 panelas grandes."),
        *(
            "Tenho um fogão de 4 bocas.",
            "Tenho um fogão bom.",
            "Tenho um fogão a gás.",
            "Comprei um fogão novo.",
            "Tenho 1 fogão só.",
        ),
        *("Meu fogão não é novo, mas é bom.", "Meu fogão não é grande.", "Uso 2 bocas no arroz.", "A receita usa 2 bocas."),
        *("Todas funcionam.", "Só tenho 2 panelas.", "Só tenho 2 horas hoje.", "As bocas não são problema."),
        *(
            "Tenho 2 bocas grandes e 2 pequenas.",
            "Tem uma boca grande e 3 pequenas.",
            "Tenho 2 bocas grandes e 2 pequenas, todas funcionam.",
        ),
        *("A receita só usa 2 bocas.", "A panqueca só precisa de 2.", "Pra panqueca só uso 2.", "Não vou usar todas as bocas."),
        *("Uma panela queimou.", "Uma vez queimou o arroz.", "Uma cliente não pega aqui.", "Uma amiga parou de vender."),
        *("Nem todas as receitas eu gosto.", "Só a metade do frango.", "No máximo 2 horas.", "Só tenho duas panelas boas."),
        *("Não tenho problema com as bocas.", "Meu fogão nunca quebrou.", "Meu fogão não tem problema."),
    ],
)
def test_other_things_told_before_do_not(before):
    for said in (ALL_FOUR, f"{QUOTE}."):
        assert burners(f"{before} {said}", 4) is None
        assert not burners(f"{before} {said}", 6).soft


@pytest.mark.parametrize("then", ["Mas será que dá mesmo?", "Acho que sim, né?", "Sei lá, né?", "Sei lá, será que dá?"])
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


@pytest.mark.parametrize(
    "then",
    [
        *("Será que vende bem?", "Acho que vende bem, né?", "Será que o pessoal vai gostar?"),
        *("Será que fica bom?", "Será que faz sucesso?", "Sei lá, será que vende?"),
    ],
)
def test_a_doubt_about_the_sale_takes_nothing_back(then):
    assert burners(f"{ALL_FOUR} {then}", 4) is None


@pytest.mark.parametrize(
    "said",
    [
        "Só uma boca acende. Consigo acender 4 juntas, e as 2 bocas da panqueca cabem.",
        "Só uma boca acende. Posso usar as 4 juntas, e as 3 bocas da panqueca cabem.",
        "Consigo acender 4 juntas, e as 3 bocas da panqueca cabem. Mas será que dá mesmo?",
        "Consigo acender 4 juntas, e as 3 bocas da panqueca cabem. As de trás nem ligam, tem problema?",
    ],
)
def test_what_the_dish_takes_never_becomes_her_limit(said):
    quote = "Posso usar as 4 juntas" if "Posso" in said else "Consigo acender 4 juntas"
    told = Heard("s1", 1, quote, said, asked="Quantas bocas do fogão você pode usar ao mesmo tempo?")
    subject = catalog.subject("bocas", "bocas do fogão")
    assert all(isinstance(confirms(told, subject, "yes", value), Refusal) for value in (1, 2, 3, 4))
