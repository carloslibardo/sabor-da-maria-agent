"""User story 5: she does not repeat herself."""

from sabor.text import money_in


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


def test_context_stays_small(table):
    for i in range(30):
        table.escondidinho(name=f"Prato com um nome bastante comprido número {i}")
    assert len(table.agent.context()) <= 2500


def test_first_contact(table):
    context = table.agent.context()
    assert "nada confirmado ainda" in context and "Aceitos: nenhum" in context
    assert {str(v) for v in money_in(context)} == {"80.00", "0.00"}
