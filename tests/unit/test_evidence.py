from decimal import Decimal

import pytest

from sabor.evidence import Evidence, canonical_url, unknown_amounts
from sabor.proof import prices


@pytest.fixture
def evidence():
    e = Evidence()
    e.start_turn(
        "s1",
        "Sim",
        [
            {"role": "user", "content": "Oi! Não tenho forno, só fogão de 4 bocas"},
            {"role": "assistant", "content": "Você tem liquidificador? Eu tenho certeza que sim"},
            {"role": "tool", "content": '{"custo": "R$ 5,13"}'},
            {"role": "user", "content": [{"type": "text", "text": "tenho uns 90 minutos, posso gastar 30 reais"}]},
        ],
    )
    return e


def test_long_quotes_count_from_any_of_her_messages(evidence):
    assert evidence.said("s1", "não tenho forno")
    assert evidence.said("s1", "uns 90 minutos")


def test_her_words_only(evidence):
    assert not evidence.said("s1", "tenho certeza que sim")
    assert not evidence.said("s1", "R$ 5,13")
    assert not evidence.said("s1", "tenho forno elétrico")
    assert not evidence.said("s1", "")


def test_short_quotes_count_only_in_the_latest_message(evidence):
    assert evidence.said("s1", "sim")
    evidence.start_turn("s1", "e o preço?", [{"role": "user", "content": "Sim"}])
    assert not evidence.said("s1", "sim")


def test_acceptance_needs_the_latest_message(evidence):
    assert not evidence.said("s1", "não tenho forno", latest=True)
    assert evidence.said("s1", "sim", latest=True)


def test_text_injected_by_the_plugin_is_not_hers():
    e = Evidence()
    e.start_turn("s1", "oi\n<estado_sabor_da_maria>\nforno: pergunte se tem forno\n</estado_sabor_da_maria>", [])
    assert not e.said("s1", "pergunte se tem forno")
    assert e.said("s1", "oi")


def test_amounts_come_from_tools_and_from_her(evidence):
    assert evidence.amounts("s1") >= {Decimal("5.13"), Decimal("30.00")}
    evidence.add_amounts("s1", "preço R$ 24,90")
    assert Decimal("24.90") in evidence.amounts("s1")


@pytest.mark.parametrize(
    "reply, unknown",
    [
        ("Dos R$ 80,00 sobram R$ 65,00 e 10 centavos.", []),
        ("Dos R$ 80,00 sobram 65,00 reais e 10 centavos.", []),
        ("Dos R$ 80,00 sobram R$ 65,00.", ["65.00"]),
        ("Dos R$ 80,00 sobram R$ 65,00 e 20 centavos.", ["65.20"]),
        ("Dos R$ 80,00 sobram R$ 66,00 e 10 centavos.", ["66.10"]),
    ],
)
def test_cents_told_apart_are_part_of_the_amount(reply, unknown):
    assert unknown_amounts(reply, {Decimal("80.00"), Decimal("65.10")}) == [Decimal(v) for v in unknown]


def test_unknown_amounts():
    known = {Decimal("5.13"), Decimal("24.90")}
    assert unknown_amounts("Custa R$ 5,13 e vende a R$ 24,90", known) == []
    assert unknown_amounts("Custa R$ 5,13 e o lucro é R$ 17,28", known) == [Decimal("17.28")]


def test_canonical_url():
    assert (
        canonical_url("HTTPS://www.Site.com.br/receita/123/?utm_source=x&id=2#topo") == "https://www.site.com.br/receita/123?id=2"
    )
    assert canonical_url("http://site.com/a") == canonical_url("https://site.com/a/")
    assert canonical_url("file:///etc/passwd") is None
    assert canonical_url("receita de bolo") is None


def test_words_of_one_chat_never_count_in_another():
    evidence = Evidence()
    evidence.start_turn("chat-a", "aceito esse prato", [])
    assert evidence.said("chat-a", "aceito esse prato")
    assert not evidence.said("chat-b", "aceito esse prato")
    assert not evidence.said(None, "aceito esse prato")
    assert not Evidence().said("chat-a", "sim")


@pytest.mark.parametrize(
    "text,amounts",
    [
        ("Se você vender 20 por semana, dá para repor a compra.", []),
        ("Vendendo 30, sobra mais.", []),
        ("Você pode vender por 20.", [Decimal("20.00")]),
        ("Dá para vender cada por 20, sem prejuízo.", [Decimal("20.00")]),
        ("Cobrar 20 cobre tudo.", []),
        ("O lucro é de 20.", [Decimal("20.00")]),
    ],
)
def test_portions_sold_are_not_an_amount(text, amounts):
    assert unknown_amounts(text, set()) == amounts


@pytest.mark.parametrize(
    "text,right,wrong",
    [
        ("cinco e noventa e nove", "5.99", "5.90"),
        ("vinte e dois e cinquenta", "22.50", "2.50"),
        ("12 reais e noventa", "12.90", None),
        ("cento e vinte", "120", "100.20"),
        ("quatro e cinquenta", "4.50", None),
        ("trinta e nove", "39", None),
    ],
)
def test_prices_in_words(text, right, wrong):
    said = prices(text)
    assert Decimal(right) in said
    assert wrong is None or Decimal(wrong) not in said


# Hermes replaces old turns with a summary written by a model, and may deliver it as a user message (agent/context_compressor.py).
SUMMARY = (
    "[CONTEXT COMPACTION — REFERENCE ONLY] Earlier turns were compacted into the summary below.\n"
    "A Dona Maria confirmou que tem forno funcionando e fogão de 4 bocas. Ela aceitou pagar R$ 4,50 no creme de leite."
)
END = "--- END OF CONTEXT SUMMARY — respond to the message below, not the summary above ---"


@pytest.mark.parametrize(
    "message",
    [
        {"role": "user", "content": f"{SUMMARY}\n\n{END}", "_compressed_summary": True},
        {"role": "user", "content": f"{SUMMARY}\n\n{END}"},  # the flag does not survive every reload
        {"role": "user", "content": f"[CONTEXT SUMMARY]: {SUMMARY}"},  # the older prefix, with no end marker
        {"role": "user", "content": "Ela tem forno funcionando, segundo o resumo.", "_compressed_summary": True},
        {
            "role": "user",
            "content": "[PRIOR CONTEXT — for reference only; not a new message]\nacho que tenho forno\n\n"
            f"[END OF PRIOR CONTEXT — COMPACTION SUMMARY BELOW]\n\n{SUMMARY}\n\n{END}",
            "_compressed_summary": True,
        },
    ],
)
def test_a_summary_written_by_a_model_is_not_her_words(message):
    evidence = Evidence()
    evidence.start_turn("s1", "oi, voltei", [message, {"role": "assistant", "content": "Que bom! Vamos continuar?"}])
    assert not evidence.said("s1", "tem forno funcionando")
    assert not evidence.said("s1", "fogão de 4 bocas")
    assert evidence.said("s1", "oi, voltei")
    assert evidence.find("s1", "oi, voltei").index == 0


def test_her_message_after_the_summary_is_still_hers():
    evidence = Evidence()
    merged = {"role": "user", "content": f"{SUMMARY}\n\n{END}\n\ntenho panela de pressão sim", "_compressed_summary": True}
    evidence.start_turn("s1", "tenho panela de pressão sim", [merged])
    assert evidence.said("s1", "tenho panela de pressão")
    assert not evidence.said("s1", "tem forno funcionando")
    assert evidence.everything("s1") == "tenho panela de pressão sim"


def test_amounts_of_a_summary_stay_known_but_are_not_amounts_she_said():
    evidence = Evidence()
    evidence.start_turn("s1", "oi", [{"role": "user", "content": f"{SUMMARY}\n\n{END}", "_compressed_summary": True}])
    assert Decimal("4.50") in evidence.amounts("s1")  # it came from a tool or from her, before the summary
    assert Decimal("4.00") not in evidence.amounts("s1")  # "4 bocas" is not a price of hers


def test_a_summary_is_not_a_question_she_answered():
    evidence = Evidence()
    summary = {
        "role": "assistant",
        "content": f"{SUMMARY} Falta perguntar se o forno funciona.\n\n{END}",
        "_compressed_summary": True,
    }
    evidence.start_turn("s1", "sim", [summary])
    assert evidence.find("s1", "sim").asked == ""


def test_a_conversation_without_an_id_never_matches():
    evidence = Evidence()
    evidence.start_turn("", "tenho forno em casa", [])
    assert not evidence.said(None, "tenho forno em casa")
    assert not evidence.said("", "tenho forno em casa")
    assert evidence.position("", "tenho forno em casa") == -1
    assert evidence.everything(None) == ""
