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


# ------------------------------------------------- what the review of this change found

EITHER = "O gás dá conta, ou você precisa trocar o botijão?"
REAL_EITHER = "O botijão de agora aguenta isso, ou você consegue trocar rápido quando ele acabar?"


@pytest.mark.parametrize(
    ("subject", "asked", "said"),
    [
        *(
            ("gas", EITHER, said)
            for said in ("Dá sim", "Dá", "Sim, dá sim", "Tá tranquilo", "Tenho sim", "Tem sim", "Tenho bastante", "Dá certinho")
        ),
        ("gas", REAL_EITHER, "Dá sim"),
        ("gas", "O gás dá pra cozinhar nos dois dias ou precisa comprar outro botijão?", "Dá sim"),
        ("gas", "Você tem gás suficiente ou vai precisar trocar?", "Tenho sim"),
        ("forno", "Seu forno está funcionando bem ou precisa consertar?", "Funciona sim"),
        ("forno", "Seu forno está funcionando bem ou precisa consertar?", "Tá ótimo"),
        ("forno", "Você tem forno para assar o frango que você vai comprar?", "Tenho sim"),
        ("batedeira", "Você tem batedeira ou precisa pedir emprestada?", "Tenho sim"),
        ("liquidificador", "Você tem liquidificador funcionando ou teria que comprar?", "Funciona sim"),
        ("energia", "A energia aguenta, ou precisa pedir para arrumar o disjuntor?", "Tá tranquilo"),
    ],
)
def test_a_short_yes_to_do_you_have_it_or_must_you_get_it(table, subject, asked, said):
    table.asks(asked)
    table.says(said)
    confirm(table, subject, said)
    assert saved(table, subject)["status"] == "yes"


@pytest.mark.parametrize("asked", [EITHER, REAL_EITHER])
@pytest.mark.parametrize("said", ["Consigo sim", "Consigo", "Sim", "Posso sim", "Consigo sim, pego um novo na revenda"])
def test_and_a_yes_to_the_getting_half_is_asked_again(table, asked, said):
    table.asks(asked)
    table.says(said)
    refused(table, "gas", said, "ainda vai resolver")


def test_the_way_out_is_to_ask_again_before_writing_no(table):
    table.asks(SWAP)
    table.says("Consigo sim")
    with pytest.raises(SaborError) as refusal:
        confirm(table, "gas", "Consigo sim")
    assert refusal.value.payload["como_resolver"].startswith("pergunte de novo")


@pytest.mark.parametrize(
    ("subject", "asked", "said"),
    [
        ("espaco_geladeira", "Você consegue arrumar espaço na geladeira para as porções?", "Consigo sim"),
        ("espaco_geladeira", "Tem espaço na geladeira para guardar o frango que você vai comprar?", "Tem sim"),
        ("espaco_geladeira", "Tem espaço na geladeira para guardar o frango que você vai comprar?", "Cabe sim"),
        ("espaco_geladeira", "Tem espaço na geladeira pra pegar as 8 porções?", "Tem sim"),
        ("freezer", "Você tem freezer ou congelador com espaço?", "Consigo arrumar espaço no freezer sim"),
        ("freezer", "Você tem freezer ou congelador com espaço?", "Posso arrumar espaço no congelador, sim"),
    ],
)
def test_room_is_not_something_to_buy(table, subject, asked, said):
    table.asks(asked)
    table.says(said)
    confirm(table, subject, said)


def test_a_freezer_she_would_buy_is_a_plan(table):
    table.asks("Você tem freezer ou congelador com espaço?")
    table.says("Posso comprar um freezer sim")
    refused(table, "freezer", "Posso comprar um freezer sim", "ainda vai resolver")


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, tenho gás. Se acabar passo na revenda",
        "Tenho gás sim. Se acabar passo na revenda",
        "Tenho botijão reserva sim, qualquer coisa vou trocar",
        "Dá sim. Vou na revenda só mês que vem",
        "Troquei ontem, sempre vou na revenda do bairro",
        "Dá sim, já pedi o botijão e chegou ontem",
        "Dá sim, não vou trocar o botijão agora",
        "Dá sim, troco o botijão todo mês",
    ],
)
def test_gas_now_and_a_refill_later_is_a_yes(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize(
    ("said", "quote"),
    [
        ("Dá sim, meu marido troca o botijão amanhã", None),
        ("Sim, meu marido vai trocar o botijão", None),
        ("Sim, já pedi o botijão, chega amanhã", None),
        ("Dá sim, pego outro botijão amanhã", None),
        ("Dá sim, peço um botijão amanhã", None),
        ("Sim, compro outro botijão", None),
        ("Troco o botijão sim, moça", None),
        ("Consigo arranjar outro botijão sim", None),
        ("Sim, passo na distribuidora depois", None),
        ("Consigo trocar na sexta, sim", None),
        ("Dá sim. Consigo trocar o botijão amanhã.", "Dá sim"),
        ("Tenho gás sim, vou trocar o botijão amanhã", None),
        ("Dá sim, vou comprar um botijão cheio", None),
    ],
)
def test_other_ways_to_say_the_plan(table, said, quote):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", quote or said, "ainda vai resolver")


@pytest.mark.parametrize(
    ("subject", "asked", "said"),
    [
        ("forno", OVEN, "Tenho forno sim e posso pedir pro marido ligar"),
        ("panela_de_pressao", "Você tem panela de pressão?", "Tenho sim, posso pegar ela"),
        ("panela_de_pressao", "Você tem panela de pressão?", "Tenho panela de pressão, vou pegar agora"),
    ],
)
def test_a_side_remark_is_not_a_plan(table, subject, asked, said):
    table.asks(asked)
    table.says(said)
    confirm(table, subject, said)


@pytest.mark.parametrize(
    "said",
    [
        "Pode sim, preparo antes de ir trabalhar",
        "Quero sim, faço antes de trabalhar",
        "Quero sim, faço antes de buscar os meninos",
        "Quero sim, faço antes de sair",
        "Quero sim, faço antes de sair de casa",
        "Quero sim, faço antes das crianças acordarem",
        "Quero sim, faço antes do jantar",
        "Quero sim, faço antes do meio-dia",
        "Quero sim, faço antes das 11",
        "Quero sim, acho que é um bom preço",
        "Quero sim, acho justo",
        "Quero sim, acho que é justo",
        "Quero sim, acho bom o preço",
        "Quero sim, acho R$ 17,90 um preço justo",
    ],
)
def test_more_routines_and_praise_reach_the_reader(ready, said):
    reader = read_by(ready)
    ready.asks(OFFER)
    ready.says(said)
    assert accept(ready, said)["situacao"] == "aceito"
    assert reader.asked[0].quote == said


@pytest.mark.parametrize(
    "said",
    [
        "Acho que o preço certo é 15, pode colocar",
        "Quero, acho que o preço bom seria 15",
        "Quero sim, acho que o preço certo seria 20",
        "Quero sim, acho R$ 15,00 um preço justo",
        "Quero sim, acho justo quinze reais",
        "Quero sim, antes do almoço me mostra a conta",
        "Pode me lembrar antes da escola",
        "Quero sim, antes de comprar quero ver a lista",
        "Quero sim, antes de buscar os ingredientes me avisa",
    ],
)
def test_another_price_or_a_request_never_reaches_the_reader(ready, said):
    reader = read_by(ready)
    ready.asks(OFFER)
    ready.says(said)
    with pytest.raises(SaborError):
        accept(ready, said)
    assert reader.asked == []


def test_praise_outside_the_quote_needs_no_reader(ready):
    reader = read_by(ready, verifier.UNSURE)
    ready.asks(OFFER)
    ready.says("Quero o escondidinho, acho que é um preço justo")
    assert accept(ready, "Quero o escondidinho")["situacao"] == "aceito"
    assert reader.asked == []


def test_but_a_price_she_finds_unfair_does(ready):
    read_by(ready, verifier.UNSURE)
    ready.asks(OFFER)
    ready.says("Quero o escondidinho, não acho o preço justo")
    with pytest.raises(SaborError, match="mais do que um sim"):
        accept(ready, "Quero o escondidinho")


@pytest.mark.parametrize("asked", [GAS, SWAP, EITHER])
@pytest.mark.parametrize(
    "said",
    [
        "Não vou trocar o botijão agora",
        "Tá bom, não vou trocar o botijão agora",
        "Não, não vou trocar o botijão agora",
        "Não dá, não vou trocar o botijão agora",
        "O gás dá pra hoje, não vou trocar o botijão agora",
        "O gás tá acabando, não vou trocar o botijão agora",
    ],
)
def test_no_swap_alone_is_not_gas_she_has(table, asked, said):
    table.asks(asked)
    table.says(said)
    refused(table, "gas", said, ".")


@pytest.mark.parametrize(
    "said",
    [
        "Não vou trocar o gás hoje, tenho pra hoje",
        "Não vou trocar o botijão agora, dá pra um dia",
        "Não vou trocar o gás agora, tenho até amanhã",
        "Não precisa trocar o botijão agora, tem pra hoje",
        "Não vou trocar o botijão agora, tenho conta pra pagar",
        "Não vou trocar o gás ainda, dá pra cozinhar hoje",
        "Não vou trocar o gás agora, tem menos da metade",
        "Não vou trocar o botijão agora, tem gás pra uma panela",
        "Tem pra hoje, não vou trocar o botijão agora",
        "Dá sim, tenho pra hoje, não vou trocar o botijão agora",
    ],
)
def test_no_swap_and_gas_with_a_limit_is_not_a_yes(table, said):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", said, ".")


@pytest.mark.parametrize(
    "said",
    [
        # somebody buys the food, not the gas
        "Dá sim, me passa a lista que amanhã eu compro",
        "Dá sim, me passa a lista que meu marido compra",
        "Dá sim, manda a lista que meu filho traz",
        "Dá sim, o frango chega amanhã",
        "Tenho gás sim. O frango meu marido traz",
        "Dá sim, me manda a lista que eu compro amanhã",
        "Dá sim, e o frango eu compro amanhã",
        # already delivered, a spare, or a refill as usual
        "Pedi o gás ontem, tá cheio",
        "Tenho sim, pedi um botijão novo semana passada",
        "Dá sim, pedi o gás ontem e já entregaram",
        "Tenho botijão reserva, quando acaba eu troco",
        "Tenho dois botijões, quando um acaba eu troco",
        "Dá sim, compro gás de dois em dois meses",
        "Dá sim, só troco semana que vem",
    ],
)
def test_food_to_buy_and_gas_already_there_do_not_undo_the_yes(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize(
    "said",
    [
        "Sim, amanhã meu marido compra",
        "Sim, o entregador traz amanhã",
        "Sim, a gente compra amanhã",
        "Pedi o gás, vem cheio amanhã",
        "Encomendei um cheio",
        "Sim, pedi um botijão cheio",
        "Dá sim, o João traz amanhã",
        "Dá sim, a Ana compra amanhã",
        "Dá sim, o Zé da revenda traz amanhã",
        "Sim, já pedi o botijão, chega amanhã cheio",
        "Sim, pedi o gás, não tá cheio",
        "Sim, pedi o gás semana passada, chega amanhã",
        "Sim, pedi o gás ontem, ainda não entregaram",
        "Sim, pedi o botijão semana passada, ainda não chegou",
        "Sim, vou trocar, o novo vem cheio",
    ],
)
def test_but_gas_still_to_come_is_a_plan(table, said):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", said, ".")


@pytest.mark.parametrize(
    ("subject", "asked", "said"),
    [
        ("gas", "O gás dá conta de cozinhar mais do que hoje, e você consegue comprar o frango amanhã?", "Dá sim"),
        ("gas", "O gás dá conta de cozinhar mais do que hoje, e você consegue comprar o frango amanhã?", "Tenho sim"),
        ("gas", "O gás dá conta dos dois dias e você pode comprar o frango hoje?", "Dá sim"),
        ("forno", "Você tem forno que funcione bem, e consegue comprar o queijo hoje?", "Tenho sim, funciona bem"),
        ("forno", "Você tem forno que funcione bem, e consegue comprar o queijo hoje?", "Tenho sim"),
    ],
)
def test_a_question_that_also_asks_about_food(table, subject, asked, said):
    table.asks(asked)
    table.says(said)
    confirm(table, subject, said)


@pytest.mark.parametrize(
    "asked", ["O gás tá no fim, e você consegue trocar?", "O gás dá conta, e você consegue trocar o botijão?"]
)
def test_but_getting_the_gas_after_an_and_is_still_a_plan(table, asked):
    table.asks(asked)
    table.says("Consigo sim")
    refused(table, "gas", "Consigo sim", ".")


@pytest.mark.parametrize(
    ("said", "quote"),
    [("Bom, acho que é um preço justo", "Bom"), ("Isso, acho o preço bom", "Isso"), ("Certo, acho justo", "Certo")],
)
def test_praise_cut_out_of_the_quote_still_goes_to_the_reader(ready, said, quote):
    reader = read_by(ready, verifier.UNSURE)
    ready.asks(OFFER)
    ready.says(said)
    with pytest.raises(SaborError, match="mais do que um sim"):
        accept(ready, quote)
    assert len(reader.asked) == 1


NO_SWAP = "Dá sim, não vou trocar o botijão agora"


def test_no_swap_after_does_it_last_is_a_yes(table):
    table.asks(GAS)
    table.says(NO_SWAP)
    confirm(table, "gas", NO_SWAP)


@pytest.mark.parametrize(
    "asked",
    [
        "O gás tá no fim. Você consegue trocar o botijão hoje?",
        "O gás que tem aí dá pra cozinhar tudo hoje, de uma vez?",
        "O gás dá pra hoje?",
        "Dá pra trocar o botijão hoje?",
        "O gás dá pra mais do que hoje, ou você consegue trocar o botijão amanhã?",
    ],
)
def test_but_no_swap_after_another_question_about_gas_is_asked_again(table, asked):
    table.asks(asked)
    table.says(NO_SWAP)
    refused(table, "gas", NO_SWAP, ".")


@pytest.mark.parametrize(
    ("subject", "asked", "said"),
    [
        *(
            ("gas", f"O gás dá conta de cozinhar mais do que hoje, e você consegue comprar {food}?", said)
            for food in (
                "frango amanhã",
                "carne moída hoje",
                "meio quilo de frango",
                "2 kg de frango",
                "um frango amanhã",
                "tudo amanhã",
                "queijo",
            )
            for said in ("Dá sim", "Tenho sim")
        ),
        ("gas", "Você tem gás para os dois dias e vai comprar carne amanhã?", "Tenho sim"),
        ("forno", "Você tem forno que funcione bem, e consegue comprar queijo hoje?", "Tenho sim, funciona bem"),
    ],
)
def test_food_in_the_second_question_needs_no_article(table, subject, asked, said):
    table.asks(asked)
    table.says(said)
    confirm(table, subject, said)


@pytest.mark.parametrize(
    ("subject", "asked"),
    [
        ("gas", "O gás tá acabando, e você pode comprar a recarga hoje?"),
        ("gas", "O gás tá acabando, e você consegue trocar o botijão com o dinheiro das marmitas?"),
        ("gas", "O gás tá no fim, e você consegue trocar com o dinheiro da venda?"),
        ("gas", "O gás tá no fim, e você consegue trocar até as 18h?"),
        ("gas", "O gás tá no fim, e você consegue comprar outro antes de sábado?"),
        ("gas", "O gás tá no fim, e você consegue comprar um cheio amanhã?"),
        ("forno", "O forno não esquenta e você consegue arrumar a porta dele hoje?"),
    ],
)
def test_the_second_question_is_about_the_gas_when_it_names_the_gas_or_nothing(table, subject, asked):
    table.asks(asked)
    table.says("Consigo sim")
    refused(table, subject, "Consigo sim", ".")


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, faz uma lista que eu compro",
        "Dá sim, frango eu compro amanhã",
        "Dá sim, o frango compro amanhã",
        "Dá sim, essas coisas eu compro amanhã",
        "Dá sim, tudo isso eu compro amanhã",
        "Dá sim, me fala o que precisa que eu compro amanhã",
        "Dá sim, me diz quanto de frango que eu compro",
        "Dá sim, pedi o gás ontem, já trouxeram",
        "Dá sim, pedi o gás ontem, veio hoje cedo",
        "Dá sim, pedi o gás ontem e já instalei",
        "Tenho outro botijão, quando esse acabar eu troco",
        "Dá sim, compro um botijão por mês",
        "Dá sim, compro gás a cada dois meses",
        "Pedi o gás ontem e chegou, vem sempre rapidinho",
    ],
)
def test_more_food_to_buy_and_more_gas_already_there(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize(
    "said",
    [
        "Sim, a recarga chega amanhã",
        "Sim, o bujão chega amanhã",
        "Sim, o pedido chega amanhã",
        "Sim, a entrega chega amanhã",
        "Sim, o caminhão chega amanhã",
        "Sim, o João amanhã traz",
        "Sim, a Ana ainda vai comprar",
        "Sim, recebo o dinheiro e compro amanhã",
        "Sim, com o dinheiro das marmitas eu compro",
        "Sim, assim que eu receber eu compro",
        "Sim, pode deixar que eu compro amanhã",
        "Sim, depois do almoço meu marido compra",
        "Sim, pedi o gás, a geladeira tá cheia",
        "Sim, pedi o gás, entregaram errado",
        "Sim, pedi o gás, entregaram vazio",
        "Tem pra hoje, semana que vem troco o gás",
        "Tem um resto, semana que vem compro o gás",
        "Tenho dinheiro, semana que vem compro o gás",
    ],
)
def test_and_more_ways_to_say_that_the_gas_is_still_to_come(table, said):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", said, ".")


@pytest.mark.parametrize(
    ("subject", "asked", "said"),
    [
        ("gas", "Você consegue comprar o frango amanhã, e o gás dá conta de cozinhar mais do que hoje?", "Dá sim"),
        ("gas", "Você vai comprar carne hoje, e tem gás para os dois dias?", "Tenho sim"),
        ("gas", "O gás dá conta de cozinhar mais do que hoje, você consegue comprar frango amanhã?", "Dá sim"),
        ("forno", "Você consegue comprar queijo hoje, e tem forno que funcione bem?", "Tenho sim, funciona bem"),
    ],
)
def test_the_food_may_come_first_in_the_question(table, subject, asked, said):
    table.asks(asked)
    table.says(said)
    confirm(table, subject, said)


@pytest.mark.parametrize(
    "asked",
    [
        "O gás tá no fim, e você consegue trocar mais tarde?",
        "O gás tá no fim, e você consegue trocar à tarde?",
        "O gás tá no fim, e você consegue trocar só amanhã?",
        "O gás tá no fim, e você consegue trocar neste sábado?",
        "O gás tá no fim, e você consegue trocar pelo aplicativo?",
        "O gás tá no fim, e você consegue pegar um emprestado hoje?",
        "O gás tá no fim, e você consegue comprar um P13?",
        "O gás dá conta, e você consegue comprar frango e gás amanhã?",
        "Você consegue comprar o frango e o gás amanhã?",
    ],
)
def test_swapping_the_gas_is_never_another_errand(table, asked):
    table.asks(asked)
    table.says("Consigo sim")
    refused(table, "gas", "Consigo sim", ".")


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, o que precisar eu compro amanhã",
        "Dá sim, vou no mercado amanhã e compro",
        "Dá sim, passo no mercado e compro",
        "Dá sim, mussarela eu compro amanhã",
        "Dá sim, requeijão eu compro amanhã",
        "Dá sim, a entrega do mercado chega amanhã",
        "Dá sim. O pedido do mercado chega amanhã",
        "Dá sim, o caminhão do mercado chega amanhã",
        "Dá sim, a entrega do açougue chega amanhã",
        "Dá sim, pedi o gás ontem, a botija tá cheia",
        "Dá sim, pedi o gás ontem, já colocaram",
    ],
)
def test_food_from_the_market_and_a_full_cylinder_do_not_undo_the_yes(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize(
    "said",
    [
        "Sim, vai dar tudo certo que eu compro amanhã",
        "Sim, pode deixar tudo que eu troco amanhã",
        "Sim, resolvo tudo amanhã e compro",
        "Sim, meu marido resolve tudo e troca amanhã",
        "Sim, me passa o telefone da revenda que eu peço",
        "Sim, minha mãe me manda dinheiro e eu compro amanhã",
        "Sim, depois do arroz eu troco",
        "Sim, vou no mercado e troco amanhã",
        "Sim, pedi o gás, veio vazio",
        "Sim, pedi o gás, veio errado",
        "Sim, pedi o gás, trouxeram o errado",
        "Sim, pedi o gás, entregaram o errado",
        "Sim, pedi o gás, o moço veio e volta amanhã",
    ],
)
def test_nor_do_words_about_everything_hide_a_plan_for_the_gas(table, said):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", said, ".")


# ------------------------------------------------- one test for "names a food", in the question and in the answer


@pytest.mark.parametrize(
    ("subject", "asked", "said"),
    [
        ("gas", "O gás dá conta de cozinhar mais do que hoje, e você quer trocar o frango por carne?", "Dá sim"),
        ("gas", "O gás dá conta de cozinhar mais do que hoje, e você consegue trocar o creme de leite por requeijão?", "Dá sim"),
        ("gas", "O gás dá conta de cozinhar mais do que hoje, e você consegue comprar só o frango amanhã?", "Dá sim"),
        ("gas", "O gás dá conta de cozinhar mais do que hoje, e você consegue comprar pelo menos o frango amanhã?", "Tenho sim"),
        ("gas", "O gás dá conta de cozinhar mais do que hoje, e você consegue comprar hoje o frango?", "Dá sim"),
        ("gas", "O gás dá conta de cozinhar mais do que hoje, e você consegue comprar no mercado o frango?", "Dá sim"),
        ("gas", "O gás dá conta de cozinhar mais do que hoje, e você consegue comprar a alcatra amanhã?", "Dá sim"),
        ("gas", "Você consegue comprar o frango amanhã, e o seu gás dá conta de cozinhar mais do que hoje?", "Dá sim"),
        ("gas", "Você consegue comprar o frango amanhã, e seu gás dá pra mais do que hoje?", "Dá sim"),
        ("gas", "Você consegue comprar o frango amanhã, e o gás do botijão dá conta de mais do que hoje?", "Dá sim"),
        ("gas", "Você consegue comprar o frango amanhã, e o botijão ainda dá conta dos dois dias?", "Dá sim"),
        ("forno", "Você tem forno que funcione bem, e consegue comprar frango para assar amanhã?", "Tenho sim"),
        ("forno", "Você consegue comprar frango, e o seu forno funciona bem?", "Funciona sim"),
    ],
)
def test_a_food_in_the_question_is_another_errand_whatever_the_verb(table, subject, asked, said):
    table.asks(asked)
    table.says(said)
    confirm(table, subject, said)


@pytest.mark.parametrize(
    "asked",
    [
        "O gás tá no fim, e você consegue trocar antes de cozinhar o frango?",
        "O gás tá no fim, e você consegue trocar a tempo de fazer o frango?",
        "O gás tá no fim, e você consegue comprar outro antes do frango?",
        "O gás tá no fim, e você consegue comprar um pra fazer o frango?",
        "O gás tá no fim, e você consegue comprar um cilindro?",
        "O gás tá no fim, e você consegue comprar algum?",
        "O gás tá no fim, e você consegue comprar um novinho?",
        "O gás tá no fim, e você consegue comprar fiado?",
        "O gás tá no fim, e você consegue pegar emprestado com a vizinha?",
        "O gás tá no fim, e você consegue pedir ao seu marido pra trocar?",
        "Você consegue comprar o frango e o gás da revenda da esquina?",
        "Você consegue comprar o frango e o gás do mercado da rua de cima amanhã?",
        "Você consegue comprar o frango e o gás da cozinha amanhã?",
        "O gás tá no fim, e você consegue trocar no dia do frango?",
    ],
)
def test_but_a_food_named_later_does_not_hide_the_gas_she_would_get(table, asked):
    table.asks(asked)
    table.says("Consigo sim")
    refused(table, "gas", "Consigo sim", ".")


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, me passa tudo que eu compro",
        "Dá sim, me passa tudo que eu compro amanhã",
        "Dá sim, me manda tudo que eu compro",
        "Dá sim, tudo que precisar eu compro amanhã",
        "Dá sim, tudo meu marido compra amanhã",
        "Dá sim, vou no supermercado amanhã e compro",
        "Dá sim, a entrega do supermercado chega amanhã",
        "Dá sim, vou no atacadão amanhã e compro",
        "Dá sim, passo na mercearia e compro",
        "Dá sim, depois da aula vou no mercado e compro",
        "Dá sim, alcatra eu compro amanhã",
        "Dá sim, parmesão eu compro amanhã",
        "Dá sim, frango eu compro outro dia",
        "Dá sim, no mercado eu compro outro dia",
    ],
)
def test_asking_for_the_whole_list_and_other_shops_do_not_undo_the_yes(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize(
    "said",
    [
        "Sim, depois do mercado eu compro",
        "Sim, depois da feira eu compro",
        "Sim, passo no mercado e compro outro",
        "Sim, vou no mercado e compro outro amanhã",
        "Sim, vendo na feira e compro amanhã",
        "Sim, pode deixar tudo que eu compro amanhã",
        "Sim, pedi o gás, já colocaram no caminhão",
        "Sim, pedi o gás, já colocaram na rota",
        "Sim, pedi o gás, veio um vazio",
    ],
)
def test_nor_does_the_market_hide_a_plan_for_the_gas(table, said):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", said, ".")


@pytest.mark.parametrize(
    "asked",
    [
        "Você consegue comprar o frango amanhã, e o gás que você tem dá conta de cozinhar?",
        "Você consegue comprar o frango amanhã, e esse gás dá conta de cozinhar?",
        "Você consegue comprar o frango amanhã, e será que o gás dá conta de cozinhar?",
        "O gás dá conta de cozinhar, e o frango você consegue comprar amanhã?",
        "O gás dá conta de cozinhar, e a carne você compra hoje?",
    ],
)
def test_food_and_gas_joined_in_one_question_take_a_short_yes(table, asked):
    table.asks(asked)
    table.says("Dá sim")
    confirm(table, "gas", "Dá sim")


@pytest.mark.parametrize(
    "asked",
    [
        "O gás tá no fim, e o botijão novo você consegue comprar amanhã?",
        "O gás tá no fim, e o gás do frango você consegue comprar amanhã?",
        "O gás tá no fim, e esse botijão você consegue trocar amanhã?",
    ],
)
def test_but_the_gas_named_before_the_verb_is_still_gas_to_get(table, asked):
    table.asks(asked)
    table.says("Consigo sim")
    refused(table, "gas", "Consigo sim", ".")


@pytest.mark.parametrize(
    "said",
    [
        "Sim, ligo pro gás amanhã",
        "Dá sim, vou ligar pro gás depois",
        "Sim, amanhã ligo pra revenda",
        "Sim, ligo para a distribuidora mais tarde",
        "Sim, meu marido liga pro gás amanhã",
    ],
)
def test_calling_the_gas_shop_is_a_plan_too(table, said):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", said, "ainda vai resolver")


@pytest.mark.parametrize(
    "said", ["Dá sim, se acabar eu ligo pro gás", "Dá sim, ligo o gás e já começo", "Dá sim, ligo pra minha irmã depois"]
)
def test_but_not_calling_somebody_else_nor_turning_the_gas_on(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize("asked", [GAS, SWAP])
@pytest.mark.parametrize(
    "said",
    [
        "Sim, já liguei pro gás",
        "Sim, vou chamar o gás amanhã",
        "Sim, chamo o gás amanhã",
        "Sim, chamo o moço do gás amanhã",
        "Sim, já chamei o gás",
        "Sim, mando mensagem pro gás amanhã",
        "Sim, mando um zap pra revenda",
        "Sim, vou ligar lá na revenda amanhã",
        "Sim, ligo lá pro gás amanhã",
        "Sim, ligo pro cara do gás amanhã",
        "Sim, ligo pro rapaz da revenda amanhã",
        "Sim, ligo pro disk gás",
    ],
)
def test_every_way_of_calling_for_gas_is_a_plan(table, asked, said):
    table.asks(asked)
    table.says(said)
    refused(table, "gas", said, ".")


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, liguei pro gás ontem e trouxeram",
        "Dá sim, chamei o gás ontem e já chegou",
        "Dá sim, quando acaba ligo pro gás",
        "Dá sim, qualquer coisa ligo pro gás",
        "Dá sim, qualquer coisa chamo o moço do gás",
        "Dá sim, ligo pro gás todo mês",
        "Dá sim, ligo pra distribuidora de bebidas amanhã",
        "Dá sim, o forno liga no gás",
        "Dá sim, chamo minha irmã amanhã",
        "Dá sim, mando mensagem pra minha irmã depois",
    ],
)
def test_but_gas_that_came_or_a_call_for_later_is_still_a_yes(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize(
    "asked",
    [
        "Você consegue comprar o frango amanhã, e o gás que você tem agora dá conta?",
        "Você consegue comprar o frango amanhã, e o gás que você tem aí dá conta?",
        "Você consegue comprar o frango amanhã, e o gás que tem aí dá conta?",
        "O gás dá conta, e os ingredientes você consegue comprar amanhã?",
        "O gás dá conta, e o que falta você consegue comprar?",
        "O gás dá conta, e o frango a senhora consegue comprar?",
        "O gás dá conta, e o frango, você consegue comprar?",
    ],
)
def test_a_yes_to_gas_asked_together_with_the_shopping(table, asked):
    table.asks(asked)
    table.says("Dá sim")
    confirm(table, "gas", "Dá sim")


@pytest.mark.parametrize(
    "asked",
    [
        "O gás tá no fim, e o seu marido troca amanhã?",
        "O gás tá no fim, e seu marido compra outro?",
        "O gás tá no fim, e você busca lá na revenda?",
        "O gás tá no fim, e você troca durante o dia?",
        "O gás e o frango, você consegue comprar amanhã?",
        "O gás e o frango você consegue comprar amanhã?",
        "O gás e o que falta você consegue comprar amanhã?",
    ],
)
def test_a_yes_to_getting_gas_whoever_gets_it(table, asked):
    table.asks(asked)
    table.says("Consigo sim")
    refused(table, "gas", "Consigo sim", ".")


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, chamei o moço do gás ontem e ele trocou",
        "Dá sim, troquei ontem, liguei pro gás",
        "Dá sim, liguei pro gás ontem e comprei um cheio",
        "Dá sim, liguei pro gás e o moço trouxe ontem",
        "Dá sim, chamei o gás e já instalaram",
    ],
)
def test_a_call_that_ended_in_a_swap_is_gas_that_she_has(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize(
    "said",
    [
        "Sim, liguei pro gás, ele troca amanhã",
        "Sim, já liguei pro gás e comprei o frango",
        "Sim, já pedi o gás e recebi o pagamento",
        "Sim, já liguei pro gás e comprei hoje o queijo",
        "Sim, já liguei pro gás e minha irmã trouxe o queijo",
        "Sim, já liguei pro gás e ainda não trocaram",
        "Sim, chamo o entregador do gás amanhã",
        "Sim, ligo pra moça do gás amanhã",
    ],
)
def test_a_call_that_brought_something_else_or_nothing_yet_is_a_plan(table, said):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", said, ".")


@pytest.mark.parametrize(
    "asked", ["O gás dá conta, e o frango, seu marido compra?", "O gás dá conta, e o frango seu marido compra?"]
)
def test_a_yes_to_gas_when_somebody_else_buys_the_food(table, asked):
    table.asks(asked)
    table.says("Dá sim")
    confirm(table, "gas", "Dá sim")


def test_the_senhora_who_swaps_it_only_has_a_plan(table):
    table.asks("O gás tá no fim, e a senhora troca amanhã?")
    table.says("Consigo sim")
    refused(table, "gas", "Consigo sim", ".")


def test_an_oven_that_lights_is_not_a_question_about_getting_one(table):
    table.asks("Seu forno pega?")
    table.says("Pega sim")
    confirm(table, "forno", "Pega sim")


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, liguei pro gás ontem e ele trocou na hora",
        "Dá sim, liguei pro gás ontem e trouxe na hora",
        "Dá sim, liguei pro gás ontem e ele trocou rapidinho",
        "Dá sim, liguei pro gás ontem e ele trocou pra mim",
        "Dá sim, chamei o gás e troquei de manhã",
        "Dá sim, chamei o gás e troquei no sábado",
        "Dá sim, chamei o gás e ele trouxe o cheio e levou o vazio",
        "Dá sim, é botijão novo, chamei o gás ontem",
        "Dá sim, tá cheinho, chamei o gás ontem",
        "Dá sim, chamei o gás e troquei uma semana atrás",
    ],
)
def test_a_swap_told_in_everyday_words_is_gas_that_she_has(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize(
    "said",
    [
        "Sim, já liguei pro gás, o frango já comprei",
        "Sim, já pedi o gás, o frango minha irmã trouxe",
        "Sim, já liguei pro gás, comprei outro frango",
        "Sim, já liguei pro gás, comprei outro fogão",
        "Sim, já liguei pro gás e minha irmã trouxe na hora o queijo",
        "Sim, já liguei pro gás e minha irmã trouxe queijo",
        "Sim, já pedi o gás e ele trouxe o botijão vazio",
        "Sim, já pedi o gás e ele trouxe o gás errado",
        "Sim, já pedi o gás, ninguém trouxe",
        "Sim, liguei pro gás, comprei um cheio, entrega amanhã",
        "Sim, já liguei pro gás, quero botijão novo",
        "Sim, já liguei pro gás e ele trocou de telefone",
        "Sim, já liguei pro gás e troquei mensagem com ele",
    ],
)
def test_something_else_that_arrived_does_not_prove_the_gas(table, said):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", said, ".")


@pytest.mark.parametrize("who", ["seu namorado", "seu companheiro", "sua sogra", "seu menino", "sua tia", "sua amiga"])
def test_more_people_who_may_swap_it_only_have_a_plan(table, who):
    table.asks(f"O gás tá no fim, e {who} troca amanhã?")
    table.says("Consigo sim")
    refused(table, "gas", "Consigo sim", ".")


@pytest.mark.parametrize("who", ["a senhora", "seu marido", "você"])
def test_another_cheese_is_not_another_cylinder(table, who):
    table.asks(f"O gás dá conta, e {who} compra outro queijo?")
    table.says("Dá sim")
    confirm(table, "gas", "Dá sim")


@pytest.mark.parametrize(
    "said",
    [
        "Dá sim, pedi o gás ontem, já chegou e já fiz o feijão",
        "Dá sim, chamei o gás ontem, já chegou e dá pra fazer o frango",
        "Dá sim, pedi o gás ontem, já instalei e botei o feijão no fogo",
        "Dá sim, chamei o gás ontem, ele trocou e já fiz o arroz",
        "Dá sim, chamei o gás ontem e ele trocou o botijão vazio",
        "Dá sim, chamei o gás ontem e ele trocou o botijão vazio pelo cheio",
        "Dá sim, chamei o gás ontem e ele trocou o vazio por um cheio",
        "Dá sim, chamei o gás ontem e ele trocou a botija",
        "Dá sim, chamei o gás ontem e comprei uma botija",
        "Dá sim, chamei o gás ontem e ele trouxe o meu botijão",
        "Dá sim, chamei o gás, já trocou, o mercado entrega amanhã",
        "Dá sim, chamei o gás ontem e ele trouxe uma hora depois",
        "Dá sim, chamei o gás ontem e ele trocou uma hora depois",
        "Dá sim, pedi o gás ontem e ele entregou uma hora depois",
        "Dá sim, pedi o gás e ele trocou um dia depois",
        "Dá sim, chamei o gás e ele trocou pra amanhã não faltar",
        "Dá sim, chamei o gás e ele já trocou pra segunda não faltar",
        "Dá sim, chamei o gás ontem, eu tava fazendo o arroz quando ele chegou",
        "Dá sim, chamei o gás ontem, já fiz o feijão e chegou rapidinho",
    ],
)
def test_gas_that_came_stays_hers_whatever_else_she_tells(table, said):
    table.asks(GAS)
    table.says(said)
    confirm(table, "gas", said)


@pytest.mark.parametrize(
    "said",
    [
        "Sim, já liguei pro gás e ele trocou o horário",
        "Sim, já liguei pro gás e ele trocou o dia",
        "Sim, já liguei pro gás e troquei pra segunda",
        "Sim, já liguei pro gás e ele trouxe só amanhã",
        "Sim, já pedi o gás e ele entregou o botijão vazio",
        "Sim, já pedi o gás, já chegou o frango",
        "Sim, já liguei pro gás e ele trocou o dia da entrega",
        "Sim, já liguei pro gás e ele trocou a hora",
        "Sim, já pedi o gás, já fiz o arroz e chegou o frango",
    ],
)
def test_a_swap_of_the_day_is_not_a_swap_of_the_gas(table, said):
    table.asks(GAS)
    table.says(said)
    refused(table, "gas", said, ".")
