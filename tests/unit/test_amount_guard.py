"""The adapter around the rules: amounts without a source, opened pages and errors as data."""

import importlib.util
import json
import sys

import pytest

from .conftest import PAGE, URL
from .helpers import ROOT


def _load_adapter():
    folder = ROOT / "plugins" / "sabor-da-maria"
    spec = importlib.util.spec_from_file_location(
        "sabor_adapter", folder / "__init__.py", submodule_search_locations=[str(folder)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["sabor_adapter"] = module
    spec.loader.exec_module(module)
    return module


adapter = _load_adapter()


@pytest.fixture
def plugin(tmp_path):
    return adapter.Plugin(tmp_path)


def turn(plugin, text, history=()):
    return plugin.pre_llm_call(session_id="s1", user_message=text, conversation_history=list(history))["context"]


def reply(plugin, text):
    return plugin.transform_llm_output(response_text=text, session_id="s1")


def test_amount_from_a_tool_passes(plugin):
    turn(plugin, "oi")
    plugin.post_tool_call("price_scenarios", {}, json.dumps({"preco": "R$ 18,90"}), session_id="s1")
    assert reply(plugin, "O preço sugerido é R$ 18,90.") is None


def test_amount_she_said_passes(plugin):
    turn(plugin, "achei o creme por R$ 4,50")
    assert reply(plugin, "R$ 4,50 está bom.") is None


def test_invented_amount_gets_a_visible_warning(plugin):
    turn(plugin, "oi")
    text = reply(plugin, "Cobre R$ 23,70 por porção.")
    assert text.startswith("Cobre R$ 23,70 por porção.")
    assert "R$ 23,70" in text.split("⚠️")[1]


def test_budget_and_text_without_money_pass(plugin):
    turn(plugin, "oi")
    assert reply(plugin, "Você tem R$ 80,00 para completar. Usa 200 g de creme.") is None


@pytest.mark.parametrize(
    "text, shown",
    [
        ("Cada porção custa 12,50 e você pode cobrar 30.", "R$ 12,50, R$ 30,00"),
        ("Dá para vender por 25 cada.", "R$ 25,00"),
        ("O lucro fica em 7,10.", "R$ 7,10"),
    ],
)
def test_invented_amount_without_the_currency_is_flagged_too(plugin, text, shown):
    turn(plugin, "oi")
    assert shown in reply(plugin, text)


@pytest.mark.parametrize(
    "text",
    [
        "Vai 1,25 kg de batata e 0,50 L de leite.",
        "Gasta uns 0,08 kWh por porção.",
        "O app cobra 10% do preço.",
        "Essa receita custa 2 horas.",
        "Preço 1: o menor.",
    ],
)
def test_quantities_are_not_amounts(plugin, text):
    turn(plugin, "oi")
    assert reply(plugin, text) is None


def test_amount_she_said_without_the_currency_is_known(plugin):
    turn(plugin, "vendo por 25 hoje, e o creme é quatro e cinquenta")
    assert reply(plugin, "Hoje você vende por 25, e o creme custa R$ 4,50.") is None


def test_amount_of_an_earlier_tool_result_survives_a_new_process(tmp_path):
    history = [{"role": "user", "content": "quanto custa?"}, {"role": "tool", "content": '{"custo": "R$ 6,31"}'}]
    fresh = adapter.Plugin(tmp_path)
    turn(fresh, "e o lucro?", history)
    assert reply(fresh, "O custo é R$ 6,31.") is None


def test_agent_is_told_to_recalculate_after_a_warning(plugin):
    turn(plugin, "oi")
    flagged = reply(plugin, "Cobre R$ 23,70.")
    context = turn(plugin, "ok", [{"role": "user", "content": "oi"}, {"role": "assistant", "content": flagged}])
    assert "Recalcule" in context and context.endswith("</estado_sabor_da_maria>")
    assert "Recalcule" not in turn(plugin, "ok", [{"role": "assistant", "content": "Tudo certo."}])


@pytest.mark.parametrize("wrap", ["{}", '<untrusted_tool_result source="web_extract">\n{}\n</untrusted_tool_result>'])
def test_opened_page_is_kept_with_and_without_the_hermes_wrapper(plugin, wrap):
    body = json.dumps({"results": [{"url": URL, "title": "Receita", "content": PAGE}]})
    plugin.post_tool_call("web_extract", {"urls": [URL]}, wrap.replace("{}", body), session_id="s1")
    assert plugin.store.page(adapter.canonical_url(URL))


def test_redirected_page_is_found_under_both_addresses(plugin):
    final = "https://www.receitas.com.br/nova/escondidinho"
    body = json.dumps({"results": [{"url": final, "title": "Receita", "content": PAGE}]})
    plugin.post_tool_call("web_extract", {"urls": [URL]}, body, session_id="s1")
    assert plugin.store.page(adapter.canonical_url(URL))
    assert plugin.store.page(adapter.canonical_url(final))


@pytest.mark.parametrize(
    "result", ["not json", "", '{"error": "x"}', '{"results": [{"url": "u", "error": "404", "content": ""}]}', None]
)
def test_failed_extraction_keeps_nothing_and_does_not_raise(plugin, result):
    plugin.post_tool_call("web_extract", {"urls": [URL]}, result, session_id="s1")
    assert not plugin.store.page(adapter.canonical_url(URL))


def test_tool_errors_come_back_as_data(plugin):
    turn(plugin, "oi")
    unknown_dish = json.loads(plugin.handler("price_scenarios")({"dish": "nao-existe"}, session_id="s1"))
    wrong_field = json.loads(plugin.handler("dish_check")({"prato": "x"}, session_id="s1"))
    assert unknown_dish["ok"] is False and wrong_field["ok"] is False


def test_a_field_that_is_not_text_gets_an_answer_it_can_use(plugin):
    turn(plugin, "oi")
    for dish in (5, ["x"], {"id": "x"}):
        answer = json.loads(plugin.handler("price_scenarios")({"dish_id": dish}, session_id="s1"))
        assert answer["ok"] is False and answer["como_resolver"] == "confira os campos da chamada e tente de novo"


def test_command_works_before_any_dish(plugin):
    assert "R$ 80,00" in plugin.cardapio("")


def test_a_link_that_was_never_opened_does_not_reach_her(plugin):
    turn(plugin, "oi")
    text = reply(plugin, f"Achei duas: [a primeira]({URL}) e {URL}/outra. Qual você prefere?")
    assert "http" not in text
    assert text.endswith(f"{adapter.UNOPENED}. Qual você prefere?")


def test_an_opened_link_and_a_link_of_hers_pass(plugin):
    turn(plugin, "olha essa: https://receitas.example/minha-torta.")
    plugin.store.save_page(adapter.canonical_url(URL), "t", PAGE)
    assert reply(plugin, f"Abri a sua, https://receitas.example/minha-torta, e achei [esta]({URL}).") is None


def test_a_bad_link_and_a_bad_amount_are_both_handled(plugin):
    turn(plugin, "oi")
    text = reply(plugin, "Custa R$ 47,13, veja https://receitas.example/x")
    assert "http" not in text and adapter.WARNING_MARK in text


@pytest.mark.parametrize("broken", ["http://x:80a/", "http://[abc"])
def test_a_malformed_address_does_not_turn_the_guards_off(plugin, broken):
    turn(plugin, f"olha {broken}")
    assert broken not in reply(plugin, f"Veja {broken} e {URL}/outra")


@pytest.mark.parametrize("text", ["www.nao-aberta.com.br/receita", "[a receita](www.nao-aberta.com.br/receita)"])
def test_an_address_without_http_is_a_link_too(plugin, text):
    turn(plugin, "oi")
    assert "nao-aberta" not in reply(plugin, f"Achei esta: {text}")


@pytest.mark.parametrize("text", ["`{}`", "“{}”", "{}…", "{}—boa"])
def test_an_opened_link_passes_beside_any_mark(plugin, text):
    turn(plugin, "oi")
    plugin.store.save_page(adapter.canonical_url(URL), "t", PAGE)
    assert reply(plugin, text.format(URL)) is None


@pytest.mark.parametrize(
    "text",
    ["nao-aberta.com.br/receita", "[a receita](nao-aberta.com.br/receita)", "Receitas.Nao-Aberta.com/torta-de-frango"],
)
def test_an_address_without_http_or_www_is_a_link_too(plugin, text):
    turn(plugin, "oi")
    assert "berta" not in reply(plugin, f"Achei esta: {text}")


def test_an_opened_address_without_http_passes(plugin):
    turn(plugin, "oi")
    plugin.store.save_page(adapter.canonical_url(URL), "t", PAGE)
    assert reply(plugin, f"Achei esta: {URL.partition('://')[2]}") is None


def test_her_address_without_http_passes(plugin):
    turn(plugin, "olha essa: receitas.example/minha-torta")
    assert reply(plugin, "Abri a sua, receitas.example/minha-torta.") is None


@pytest.mark.parametrize("text", ["1/2 xícara de leite", "500 g/porção", "frango e/ou carne", "20.5/2 colheres", "etc./ou"])
def test_ordinary_text_with_a_slash_is_not_a_link(plugin, text):
    turn(plugin, "oi")
    assert reply(plugin, f"Use {text}.") is None


# ---- refusals are kept, so that a wrong one can become a test ----------------------------------------------------


def refusals(folder):
    file = folder / "sabor-da-maria" / "refusals.jsonl"
    return [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []


def test_a_refusal_is_kept_with_her_words_and_the_question(plugin, tmp_path):
    turn(plugin, "acho que tenho forno", [{"role": "assistant", "content": "Você tem forno que funcione bem?"}])
    call = {"facts": [{"fact": "forno", "status": "yes", "quote": "tenho forno"}]}
    answer = json.loads(plugin.handler("kitchen_confirm")(call, session_id="s1"))
    assert answer["ok"] is False
    (row,) = refusals(tmp_path)
    assert (row["tool"], row["erro"]) == ("kitchen_confirm", answer["erro"])
    assert (row["ela_disse"], row["pergunta"]) == ("acho que tenho forno", "Você tem forno que funcione bem?")
    assert row["args"] == call and row["session"] == "s1"


def test_what_worked_is_not_a_refusal(plugin, tmp_path):
    turn(plugin, "tenho forno e funciona bem")
    call = {"facts": [{"fact": "forno", "status": "yes", "quote": "tenho forno"}]}
    assert json.loads(plugin.handler("kitchen_confirm")(call, session_id="s1"))["ok"] is True
    assert refusals(tmp_path) == []


def test_long_arguments_are_shortened_in_the_note(plugin, tmp_path):
    turn(plugin, "oi")
    plugin.handler("recipe_register")(
        {"name": "Torta", "portions": 8, "minutes": 70, "burners": 1, "ingredients": [{"name": "ovo"}], "steps": "bata " * 400},
        session_id="s1",
    )
    (row,) = refusals(tmp_path)
    assert len(row["args"]["steps"]) <= 301 and row["args"]["steps"].endswith("…")


def test_a_note_that_cannot_be_written_never_breaks_the_tool(plugin, tmp_path):
    (tmp_path / "sabor-da-maria" / "refusals.jsonl").mkdir(parents=True)
    turn(plugin, "acho que tenho forno")
    call = {"facts": [{"fact": "forno", "status": "yes", "quote": "tenho forno"}]}
    assert json.loads(plugin.handler("kitchen_confirm")(call, session_id="s1"))["ok"] is False


@pytest.mark.parametrize(
    "text",
    ["Pode cobrar vinte e cinco reais.", "Cobre de R$ 7,90 a 25.", "Preço: 25", "Cobre entre R$ 7,90 e 25 reais."],
)
def test_an_amount_in_words_or_at_the_end_of_a_range_is_compared(plugin, text):
    turn(plugin, "oi")
    plugin.post_tool_call("price_scenarios", {}, json.dumps({"preco": "R$ 7,90"}), session_id="s1")
    assert "R$ 25,00" in reply(plugin, text)


@pytest.mark.parametrize(
    "text",
    ["O mínimo é 3 reais e 50 centavos.", "São três reais e cinquenta centavos.", "Fica R$ 3,50 e 6 porções.", "São 3,50 reais."],
)
def test_a_right_amount_written_another_way_passes(plugin, text):
    turn(plugin, "oi")
    plugin.post_tool_call("price_scenarios", {}, json.dumps({"preco": "R$ 3,50"}), session_id="s1")
    assert reply(plugin, text) is None


@pytest.mark.parametrize("text", ["(R$ 80,00 ÷ 0,90)", "R$ 80,00 x 0,90", "R$ 80,00 / 0,90 dá o mínimo"])
def test_the_share_left_by_the_app_is_a_factor_and_not_money(plugin, text):
    turn(plugin, "oi")
    assert adapter.WARNING_MARK not in (reply(plugin, text) or "")


@pytest.mark.parametrize("text", ["÷ R$ 0,90", "cobre 0,90", "80,00 ÷ 0,95", "x 0,90 reais", "caixa 0,90"])
def test_ninety_cents_as_money_or_another_factor_still_warns(plugin, text):
    turn(plugin, "oi")
    assert adapter.WARNING_MARK in reply(plugin, text)
