"""User story 5: she does not repeat herself."""

from sabor.text import money_in

DISH = "escondidinho-de-frango"


def test_a_new_conversation_starts_with_what_is_known(accepted):
    accepted.new_session()
    context = accepted.agent.context()
    assert context.startswith("<estado_sabor_da_maria>") and context.endswith("</estado_sabor_da_maria>")
    for fragment in (
        "comprometido R$ 4,50; livre R$ 75,50",
        "Escondidinho de frango (sem preço ainda)",
        "bocas do fogão: sim (4)",
        "forno: sim",
    ):
        assert fragment in context


def test_the_next_dish_asks_again_only_what_grows_with_the_menu(accepted):
    accepted.new_session()
    pending = accepted.escondidinho(name="Outro escondidinho")["pendencias"]
    assert [b["detalhe"] for b in pending] == ["gás", "espaço na geladeira"]


def test_context_stays_small_and_never_loses_the_alerts(accepted):
    for i in range(30):
        accepted.escondidinho(name=f"Prato com um nome bastante comprido número {i}")
    accepted.says("ih, meu forno quebrou")
    accepted.agent.kitchen_confirm("s1", [{"fact": "forno", "status": "no", "quote": "meu forno quebrou"}])
    context = accepted.agent.context()
    assert len(context) <= 2500
    assert "Alertas: Escondidinho de frango: forno (ela não tem)." in context


def test_first_contact(table):
    context = table.agent.context()
    assert "nada confirmado ainda" in context and "Aceitos: nenhum" in context
    assert {str(v) for v in money_in(context)} == {"80.00", "0.00"}


def test_many_open_dishes_never_push_out_what_she_taught(accepted):
    accepted.says("Não quero fazer nada frito. E o escondidinho rendeu 5 porções, levou 100 minutos")
    accepted.agent.dish_feedback("s1", DISH, "rendeu 5 porções, levou 100 minutos", portions=5, minutes=100)
    accepted.escondidinho(name="Pastel frito")
    accepted.agent.dish_decide("s1", "pastel-frito", "reject", "Não quero fazer nada frito", reason="não quer fritura")
    for i in range(30):
        accepted.escondidinho(name=f"Prato com um nome bastante comprido número {i}")
    context = accepted.agent.context()
    assert len(context) <= 2500
    for fragment in (
        "Cozinha: ",
        "forno: sim",
        "Recusados: Pastel frito (não quer fritura)",
        "rendeu 5 porções",
        "levou 100 minutos",
    ):
        assert fragment in context


def test_the_real_time_reaches_the_next_conversation(accepted):
    accepted.says("O escondidinho levou 100 minutos")
    accepted.agent.dish_feedback("s1", DISH, "levou 100 minutos", minutes=100)
    accepted.new_session()
    assert "Escondidinho de frango: levou 100 minutos" in accepted.agent.context()
