"""Two defects the last battery showed: a plan to swap the gas read as gas she has, and "antes da escola" read as "not yet"."""

import pytest

from sabor import proof, verifier
from sabor.consultant import SaborError

from .test_proof import confirm, refused, saved
from .test_verifier import DISH, accept, read_by

GAS = "O gás dá conta de cozinhar mais do que hoje?"
SWAP = "Você consegue trocar o botijão antes do segundo dia? Se conseguir, eu já te passo a lista."
OVEN = "Você tem forno que funcione bem?"
OFFER = "A porção sai por R$ 17,90. Quer colocar o escondidinho no cardápio?"

# ------------------------------------------------------- a plan is not what she has


@pytest.mark.parametrize(
    ("asked", "said", "quote"),
    [
        (SWAP, "Consigo trocar o botijão sim, moça. Passo na revenda depois de sair daqui. Agora me passa a lista!", None),
        (SWAP, "Consigo trocar o botijão sim, moça. Passo na revenda depois.", "Consigo trocar o botijão sim, moça"),
        (SWAP, "Consigo sim, moça!", None),
        (SWAP, "sim", None),
        (SWAP, "Pode deixar, consigo", None),
        (GAS, "Dá sim, posso comprar outro botijão amanhã", None),
        (GAS, "Dá pra trocar o botijão sim", None),
        (GAS, "O botijão eu consigo trocar, sim", None),
        (GAS, "Sim, troco o botijão amanhã cedo", None),
        (GAS, "Sim, passo na revenda depois", None),
        (GAS, "Sim. Passo na revenda depois.", "Sim"),
        (GAS, "Se acabar, consigo trocar o botijão", None),
    ],
)
def test_a_plan_to_swap_the_gas_is_not_gas_she_has(table, asked, said, quote):
    table.asks(asked)
    table.says(said)
    refused(table, "gas", quote or said, "ainda (precisa|vai) resolver")


@pytest.mark.parametrize(
    "said", ["Consigo consertar o forno sim", "Tenho como arrumar o forno, sim", "Posso comprar um forno novo sim"]
)
def test_a_plan_to_fix_the_oven_is_not_an_oven_that_works(table, said):
    table.asks(OVEN)
    table.says(said)
    refused(table, "forno", said, "ainda vai resolver")


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        (GAS, "Dá sim, troquei o botijão ontem"),
        (GAS, "Tenho botijão novo"),
        (GAS, "Dá conta sim, o botijão tá cheio"),
        ("O gás dá conta, ou você precisa trocar o botijão?", "Dá conta sim"),
        (SWAP, "Já troquei, tá cheio"),
    ],
)
def test_gas_she_has_is_still_a_yes(table, asked, said):
    table.asks(asked)
    table.says(said)
    confirm(table, "gas", said)
    assert saved(table, "gas")["status"] == "yes"


def test_using_the_oven_is_not_a_plan(table):
    table.asks(OVEN)
    table.says("Consigo usar o forno sim")
    confirm(table, "forno", "Consigo usar o forno sim")


def test_making_room_in_the_fridge_is_not_a_purchase(table):
    table.asks("Sobra espaço na geladeira para guardar as porções?")
    table.says("Consigo arrumar um espaço na geladeira sim")
    confirm(table, "espaço na geladeira", "Consigo arrumar um espaço na geladeira sim")


# ------------------------------------------------- "antes da escola" is when she cooks

BEFORE_SCHOOL = [
    "Pode sim, moça! Coloca o escondidinho por R$ 17,90, do jeito que combinamos: dia 1 são 45 minutos antes da escola",
    "Quero o escondidinho, faço antes da escola",
    "Quero sim, preparo antes de levar os meninos pra escola",
    "Quero o escondidinho. Acho que é um preço justo",
    "Quero o escondidinho, acho que é um preço justo",
    "Pode colocar o escondidinho, acho o preço bom",
]


@pytest.mark.parametrize("said", BEFORE_SCHOOL)
def test_a_clear_yes_with_her_routine_or_praise_goes_to_the_reader(ready, said):
    reader = read_by(ready)
    ready.asks(OFFER)
    ready.says(said)
    assert accept(ready, said)["situacao"] == "aceito"
    assert reader.asked[0].quote == said


@pytest.mark.parametrize("said", BEFORE_SCHOOL)
def test_and_without_a_clear_yes_from_the_reader_nothing_is_written(ready, said):
    read_by(ready, verifier.UNSURE)
    ready.asks(OFFER)
    ready.says(said)
    with pytest.raises(SaborError, match="mais do que um sim"):
        accept(ready, said)
    assert ready.store.read()["dishes"][DISH]["status"] == "candidate"


@pytest.mark.parametrize(
    "said",
    [
        "Quero ver a lista antes",
        "Quero sim, mas antes quero ver a lista",
        "Quero, só que antes da escola não dá",
        "Quero o escondidinho, mas faço antes da escola",
        "Quero decidir antes da escola",
        "Quero ver outro prato antes da escola",
        "Antes da escola eu te respondo",
        "Quero sim, antes da compra me mostra a conta",
        "Acho que sim, não sei",
        "Acho que quero",
        "Acho que é um preço justo",
        "Acho que é um preço justo, mas não sei se quero",
        "Quero, acho. Acho que é um preço justo",
        "Acho o preço bom, talvez eu faça",
        "Pode ser, mas acho que é um preço justo só pra quem tem dinheiro",
    ],
)
def test_the_real_doubts_never_reach_the_reader(ready, said):
    reader = read_by(ready)
    ready.asks(OFFER)
    ready.says(said)
    with pytest.raises(SaborError):
        accept(ready, said)
    assert reader.asked == []


def test_an_early_yes_with_her_routine_is_still_not_counted_by_the_filter():
    heard = proof.Heard("s1", 0, "Quero sim, faço antes da escola", "Quero sim, faço antes da escola", OFFER)
    assert not proof.took_it(heard, "Escondidinho de frango", [], [])
