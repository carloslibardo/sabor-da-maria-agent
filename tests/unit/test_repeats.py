"""The agent asks again for a price that she already gave. No tool refuses that, so refusals.jsonl never shows it."""

import json

import pytest

from sabor.repeats import asked_again

from .test_amount_guard import adapter

KNOWN = {"parmesão"}
NAMES = {"parmesão", "pimenta-do-reino", "creme de leite", "creme de cebola"}


@pytest.fixture
def plugin_at(tmp_path):
    return adapter.Plugin(tmp_path), tmp_path


@pytest.mark.parametrize(
    "reply",
    [
        # the two replies of the real conversation
        "Obrigada! Como você compra o parmesão por pacote, quero o preço certinho do que vai para a sua sacola.\n\n"
        "Quanto custa o pacote de 150 g?\n\nE a pimenta-do-reino, quanto custa e em que tamanho?",
        "Anotei a pimenta, R$ 10,00 o pacote de 100 g.\n\nAgora só falta o parmesão. Quanto custa o pacote de 150 g no seu mercado?",
        "Quanto você paga no parmesão?",
        "Qual é o preço do parmesão aí?",
    ],
)
def test_a_price_asked_twice_is_found(reply):
    assert asked_again(reply, KNOWN, NAMES) == ["parmesão"]


@pytest.mark.parametrize(
    "reply",
    [
        "Anotei o parmesão, R$ 100,00 o quilo. E a pimenta-do-reino, quanto custa?",
        "Anotei o parmesão.\n\nVocê tem forno?",
        "O pacote de parmesão de 150 g sai por R$ 15,00. É isso?",
        "O parmesão custa R$ 15,00.",
        "Por quanto você quer vender o espaguete com parmesão?",
        "Quanto parmesão sobrou?",
        "",
    ],
)
def test_other_questions_are_left_alone(reply):
    assert asked_again(reply, KNOWN, NAMES) == []


def test_two_items_that_start_alike_are_not_mixed():
    assert asked_again("Quanto custa o creme de cebola?", {"creme de leite"}, NAMES) == []
    assert asked_again("Quanto custa o creme de leite?", {"creme de leite"}, NAMES) == ["creme de leite"]


@pytest.mark.parametrize(
    "reply, known",
    [
        ("Agora só falta o parmesão. Quanto custa o pacote?", "queijo parmesão ralado"),
        ("Quanto custa o parmesão?", "queijo parmesão ralado"),
        ("Quanto custam os ovos?", "ovos"),
        ("Qual é o valor do bacon?", "bacon"),
    ],
)
def test_the_name_she_uses_is_shorter_than_the_saved_one(reply, known):
    assert asked_again(reply, {known}, {known, "queijo mussarela", "peito de frango"}) == [known]


@pytest.mark.parametrize(
    "reply, known",
    [
        ("Anotei o creme de leite. Quanto custa a mussarela?", "creme de leite"),
        ("Anotei o creme de leite. Quanto custa o frango?", "creme de leite"),
        ("Anotei o creme de leite. Quanto custa o orégano?", "creme de leite"),  # not in the conversation yet
        ("Com o preço do bacon a R$ 20,00, quer fazer o prato?", "bacon"),
        ("Quanto custa o queijo?", "queijo parmesão ralado"),  # it could be the other cheese
    ],
)
def test_the_question_is_about_another_thing(reply, known):
    assert asked_again(reply, {known}, {known, "queijo mussarela", "peito de frango"}) == []


def test_the_plugin_notes_it_and_changes_nothing_in_the_reply(plugin_at):
    plugin, folder = plugin_at
    plugin.pre_llm_call("s1", "o creme de leite de 200 g custa 4,50", [])
    item = {"ingredient": "creme de leite", "pack_quantity": 200, "pack_unit": "g", "price": 4.5, "source": "maria"}
    assert '"ok": true' in plugin.handler("purchase_quote")({"items": [{**item, "quote": "creme de leite de 200 g"}]}, "s1")
    assert plugin.transform_llm_output("Quanto custa o creme de leite?", "s1") is None
    (row,) = [json.loads(line) for line in (folder / "sabor-da-maria" / "repeats.jsonl").read_text().splitlines()]
    assert (row["item"], row["ela_disse"]) == ("creme de leite", "o creme de leite de 200 g custa 4,50")
    assert row["resposta"] == "Quanto custa o creme de leite?"


def test_a_guess_may_be_asked_about(plugin_at):
    plugin, folder = plugin_at
    plugin.pre_llm_call("s1", "não sei o preço do creme de leite", [])
    item = {"ingredient": "creme de leite", "pack_quantity": 200, "pack_unit": "g", "price": 4.5, "source": "estimate"}
    plugin.handler("purchase_quote")({"items": [item]}, "s1")
    plugin.transform_llm_output("Quanto custa o creme de leite aí?", "s1")
    assert not (folder / "sabor-da-maria" / "repeats.jsonl").exists()


def test_a_broken_state_never_stops_the_reply(plugin_at):
    plugin, folder = plugin_at
    (folder / "sabor-da-maria").mkdir(parents=True, exist_ok=True)
    (folder / "sabor-da-maria" / "state.json").write_text("{broken")
    assert plugin.transform_llm_output("Quanto custa o creme de leite?", "s1") is None


def test_a_fault_in_the_note_never_stops_the_reply(plugin_at, monkeypatch):
    plugin, _ = plugin_at
    monkeypatch.setattr(plugin.consultant, "prices_asked_again", lambda reply: 1 / None)
    assert plugin.transform_llm_output("Quanto custa o creme de leite?", "s1") is None


def test_the_report_shows_the_repeated_questions(tmp_path):
    from evals import refusals

    row = {"item": "parmesão", "preco": "R$ 100,00", "ela_disse": "100 reais o kg", "resposta": "Quanto custa o parmesão?"}
    (tmp_path / "repeats.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n")
    text = refusals.render_repeats(refusals.load(tmp_path, refusals.REPEATS))
    assert "1 pergunta de preço repetida" in text and "100 reais o kg" in text
    assert refusals.render_repeats([]) == ""
