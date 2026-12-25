"""User story 1: never buy for a dish she cannot cook."""

import pytest

from sabor.consultant import SaborError

DISH = "escondidinho-de-frango"


def kinds(error) -> set[str]:
    return {b["tipo"] for b in error.value.payload["pendencias"]}


def details(result) -> str:
    return " | ".join(b["detalhe"] for b in result["pendencias"])


def test_a_new_dish_starts_blocked_and_tells_what_to_ask(table):
    result = table.escondidinho()
    assert not result["pode_aceitar"]
    assert {b["detalhe"] for b in result["pendencias"] if b["tipo"] == "falta_perguntar"} == {
        "forno",
        "bocas do fogão",
        "gás",
        "energia",
        "espaço na geladeira",
        "tempo por sessão",
    }
    assert "Prato ainda não aceito" in result["aviso"]


def test_what_to_buy_appears_only_after_the_kitchen_is_confirmed(table):
    table.cream_costs()
    before = table.escondidinho()
    assert not [i for i in before["ingredientes"] if "comprar" in i or "falta" in i]
    assert before["a_comprar"] == "1 item, R$ 4,50. A lista aparece depois que a cozinha estiver confirmada."
    table.kitchen_is_ready()
    after = table.agent.dish_check("s1", DISH)
    assert [i["comprar"] for i in after["ingredientes"] if "comprar" in i] == ["1 embalagem(ns): R$ 4,50"]


def test_prices_are_asked_after_the_kitchen(table):
    result = table.escondidinho()
    assert "price_missing" not in {b["tipo"] for b in result["pendencias"]}
    assert result["a_comprar"].startswith("1 item, 1 ainda sem preço.")
    table.kitchen_is_ready()
    assert {b["tipo"] for b in table.agent.dish_check("s1", DISH)["pendencias"]} == {"price_missing"}


def test_the_cost_is_not_shown_while_it_is_incomplete(table):
    assert table.escondidinho()["custo_por_porcao"] == "incompleto: falta resolver 1 ingrediente"


def test_a_rejected_dish_does_not_come_back_by_itself(table):
    table.escondidinho()
    table.says("não quero esse não")
    table.agent.dish_decide("s1", DISH, "reject", "não quero esse não")
    with pytest.raises(SaborError, match="ela recusou este prato"):
        table.escondidinho()


def test_the_oven_is_found_on_the_page_when_the_model_forgets_it(table):
    table.escondidinho(equipment=[])
    assert table.store.read()["dishes"][DISH]["requirements"]["forno"]["origin"] == "detected"


def test_accepting_before_asking_is_refused(table):
    table.escondidinho()
    table.cream_costs()
    with pytest.raises(SaborError) as error:
        table.accepts()
    assert kinds(error) == {"falta_perguntar"}
    assert table.agent.menu_summary()["lista_de_compras"] == []


def test_no_oven_blocks_the_dish(table):
    table.escondidinho()
    table.kitchen_is_ready(oven="no")
    table.cream_costs()
    with pytest.raises(SaborError) as error:
        table.accepts()
    assert kinds(error) == {"ela_nao_tem"}


def test_a_workaround_in_her_words_unblocks_only_that_dish(table):
    table.escondidinho()
    table.escondidinho(name="Frango gratinado")
    table.kitchen_is_ready(oven="no")
    table.cream_costs()
    table.says("eu gratino na frigideira tampada, sempre fiz assim")
    table.agent.kitchen_confirm(
        "s1",
        workaround={
            "dish_id": DISH,
            "fact": "forno",
            "note": "gratinar na frigideira tampada",
            "quote": "gratino na frigideira tampada",
        },
    )
    assert table.accepts()["situacao"] == "aceito"
    assert "forno" in details(table.agent.dish_check("s1", "Frango gratinado"))


def test_accepts_when_everything_is_proven(accepted):
    summary = accepted.agent.menu_summary()
    assert [c["item"] for c in summary["lista_de_compras"]] == ["creme de leite"]
    assert summary["orcamento"] == {"limite": "R$ 80,00", "comprometido": "R$ 4,50", "livre": "R$ 75,50"}


@pytest.mark.parametrize(
    "field, value, detail", [("burners", 5, "usa 5 bocas e ela tem 4"), ("minutes", 180, "usa 180 minutos e ela tem 120")]
)
def test_limits_are_compared_by_number(table, field, value, detail):
    table.escondidinho(**{field: value})
    table.kitchen_is_ready()
    table.cream_costs()
    with pytest.raises(SaborError) as error:
        table.accepts()
    assert kinds(error) == {"nao_cabe"}
    assert detail in error.value.payload["pendencias"][0]["detalhe"]


def test_the_model_cannot_confirm_for_her(table):
    table.escondidinho()
    table.says("que delícia!")
    with pytest.raises(SaborError, match="não encontrei"):
        table.agent.kitchen_confirm("s1", [{"fact": "forno", "status": "yes", "quote": "tenho forno sim"}])
    assert table.store.read()["kitchen"] == {}


def test_one_bad_quote_saves_nothing(table):
    table.says("tenho forno sim")
    facts = [
        {"fact": "forno", "status": "yes", "quote": "tenho forno"},
        {"fact": "gas", "status": "yes", "quote": "gás encanado"},
    ]
    with pytest.raises(SaborError):
        table.agent.kitchen_confirm("s1", facts)
    assert table.store.read()["kitchen"] == {}


def test_an_old_yes_does_not_accept_a_dish(table):
    table.escondidinho()
    table.kitchen_is_ready()
    table.cream_costs()
    table.says("aceito esse prato")
    table.says("espera, quanto fica mesmo?")
    with pytest.raises(SaborError, match="última mensagem"):
        table.agent.dish_decide("s1", DISH, "accept", "aceito esse prato")


def test_burners_need_a_number(table):
    table.says("tenho fogão sim")
    with pytest.raises(SaborError, match="falta o número"):
        table.agent.kitchen_confirm("s1", [{"fact": "bocas do fogão", "status": "yes", "quote": "tenho fogão sim"}])


def test_equipment_outside_the_catalogue_also_blocks(table):
    result = table.escondidinho(equipment=["maçarico"])
    assert "maçarico" in details(result)
    table.says("tenho maçarico")
    table.agent.kitchen_confirm("s1", [{"fact": "maçarico", "status": "yes", "quote": "tenho maçarico"}])
    assert "maçarico" not in details(table.agent.dish_check("s1", DISH))


def test_an_accepted_dish_raises_an_alert_when_the_oven_breaks(accepted):
    accepted.says("ih, meu forno quebrou")
    result = accepted.agent.kitchen_confirm("s1", [{"fact": "forno", "status": "no", "quote": "meu forno quebrou"}])
    assert result["alertas"] == ["Escondidinho de frango: forno (ela não tem)."]


def test_rejected_dish_keeps_the_reason(table):
    table.escondidinho()
    table.says("não gosto de fazer escondidinho, dá trabalho")
    table.agent.dish_decide("s1", DISH, "reject", "não gosto de fazer escondidinho", "dá trabalho")
    assert table.agent.menu_summary()["recusados"] == [{"prato": "Escondidinho de frango", "motivo": "dá trabalho"}]
    table.says("pensando bem, quero tentar")
    table.agent.dish_decide("s1", DISH, "reopen", "quero tentar")
    assert "Escondidinho de frango" in table.agent.menu_summary()["em_conversa"]


def test_unknown_dish_lists_the_known_ones(table):
    table.escondidinho()
    with pytest.raises(SaborError) as error:
        table.agent.dish_check("s1", "lasanha")
    assert error.value.payload["pratos"] == [DISH]


def test_accepted_recipe_cannot_be_rewritten(accepted):
    with pytest.raises(SaborError, match="já foi aceito"):
        accepted.escondidinho(portions=20)


def test_registering_the_same_recipe_again_keeps_the_way_around_she_accepted(table):
    """Seen with a real model: it fixed one ingredient and the way around was gone."""
    table.escondidinho()
    table.kitchen_is_ready(oven="no")
    table.cream_costs()
    table.says("sem forno eu monto na frigideira e tampo, fica bom")
    way = {
        "dish_id": "escondidinho-de-frango",
        "fact": "forno",
        "note": "na frigideira",
        "quote": "monto na frigideira e tampo, fica bom",
    }
    table.agent.kitchen_confirm("s1", workaround=way)
    assert table.agent.dish_check("s1", "escondidinho-de-frango")["pendencias"] == []
    assert table.escondidinho(minutes=70)["pendencias"] == []
    table.says("a receita é minha agora: 600 g de peito de frango, rende 6 porções, leva 60 minutos")
    mine = {"ingredients": [{"name": "peito de frango", "quantity": 600, "unit": "g"}], "steps": "Leve ao forno."}
    changed = table.agent.recipe_register(
        "s1", name="Escondidinho de frango", portions=6, minutes=60, burners=2, own_recipe_quote="a receita é minha", **mine
    )
    assert [b["tipo"] for b in changed["pendencias"]] == ["ela_nao_tem"], "another recipe needs another answer"


@pytest.mark.parametrize(
    "words, works",
    [
        ("dá pra fazer sem forno sim, na frigideira", True),
        ("faço sem o forno mesmo, fica bom", True),
        ("sem forno não dá", False),
        ("estou sem forno", False),
        ("sem forno não fica bom", False),
    ],
)
def test_without_the_oven_can_be_the_way_around_or_the_problem(table, words, works):
    table.escondidinho()
    table.kitchen_is_ready(oven="no")
    table.says(words)
    way = {"dish_id": "escondidinho-de-frango", "fact": "forno", "note": "na frigideira", "quote": words}
    if works:
        assert table.agent.kitchen_confirm("s1", workaround=way)["ok"]
    else:
        with pytest.raises(SaborError):
            table.agent.kitchen_confirm("s1", workaround=way)


def test_the_tool_groups_the_questions_of_the_next_message(table):
    GAS_AND_POWER = "O gás e a luz dão conta de cozinhar mais do que hoje?"
    first = table.escondidinho()["pergunte_agora"]
    assert first[0] == "Você tem forno que funcione bem?"  # what can sink the dish comes first
    assert len(first) == 2 and "bocas" in first[1]  # and the stove goes along, because it is hers whatever the dish
    table.says("tenho forno sim, funciona bem")
    asked = table.agent.kitchen_confirm("s1", [{"fact": "forno", "status": "yes", "quote": "tenho forno sim, funciona bem"}])
    (now,) = asked["pergunte_agora"].values()
    assert len(now) == 2 and "bocas" in now[0] and "minutos" in now[1]
    said = "tenho 4 bocas e tenho 120 minutos"
    table.says(said)
    facts = [{"fact": f, "status": "yes", "value": v, "quote": said} for f, v in (("bocas", 4), ("tempo por sessão", 120))]
    (now,) = table.agent.kitchen_confirm("s1", facts)["pergunte_agora"].values()
    assert now[0] == GAS_AND_POWER and "geladeira" in now[1] and len(now) == 2


def test_what_she_does_not_have_comes_before_any_other_question(table):
    table.escondidinho()
    table.says("não tenho forno")
    (now,) = table.agent.kitchen_confirm("s1", [{"fact": "forno", "status": "no", "quote": "não tenho forno"}])[
        "pergunte_agora"
    ].values()
    assert now == ["Sem forno, quer adaptar a receita ou prefere outro prato?"]


def test_two_tools_are_asked_one_at_a_time(table):
    """ "Tenho só um" to a message about two tools could be saved for both."""
    dish = table.escondidinho(equipment=["forno", "liquidificador"])
    now = dish["pergunte_agora"]
    assert len(now) == 2 and sum("forno" in q or "liquidificador" in q for q in now) == 1
    assert {"forno", "liquidificador"} <= {p["detalhe"] for p in dish["pendencias"]}


def test_a_hard_technique_is_asked_before_a_small_tool(table):
    """A real conversation asked about the rolling pin, and she had to say by herself that she had never made fresh pasta."""
    table.escondidinho(equipment=["rolo de macarrão", "forno"], techniques=["abrir massa fresca", "molho bechamel"])
    asked = []
    for fact, said in (
        ("forno", "tenho forno, funciona bem"),
        ("massa fresca", "já fiz massa fresca em casa, fica boa"),
        ("molho branco", "já fiz molho branco sem empelotar"),
    ):
        asked.append(table.agent.dish_check("s1", "escondidinho-de-frango")["pergunte_agora"][0])
        table.says(said)
        table.agent.kitchen_confirm("s1", [{"fact": fact, "status": "yes", "quote": said}])
    asked.append(table.agent.dish_check("s1", "escondidinho-de-frango")["pergunte_agora"][0])
    assert [next(w for w in ("forno", "massa", "molho", "rolo") if w in q) for q in asked] == ["forno", "massa", "molho", "rolo"]


def test_the_stove_and_the_time_never_wait_for_the_last_message(table):
    """Three tools used to take three messages, and she could leave before anybody asked about her stove and her time."""
    table.escondidinho(equipment=["forno", "liquidificador"], techniques=["massa fresca"])
    messages = []
    for tool, said in (("forno", "tenho forno, funciona bem"), ("liquidificador", "tenho liquidificador, funciona bem")):
        messages.append(table.agent.dish_check("s1", "escondidinho-de-frango")["pergunte_agora"])
        table.says(said)
        table.agent.kitchen_confirm("s1", [{"fact": tool, "status": "yes", "quote": said}])
        if "bocas" in messages[-1][1]:
            table.says("meu fogão tem 4 bocas")
            table.agent.kitchen_confirm("s1", [{"fact": "bocas", "status": "yes", "value": 4, "quote": "meu fogão tem 4 bocas"}])
    first, second = messages
    assert "forno" in first[0] and "bocas" in first[1]
    assert "liquidificador" in second[0] and "minutos" in second[1]


# ---- what she said about gas and fridge space gets old -----------------------------------------------------------


def _age(table, days):
    """The same answers, given ``days`` ago."""
    import json
    from datetime import UTC, datetime, timedelta

    file = table.store.root / "state.json"
    state = json.loads(file.read_text())
    for fact in state["kitchen"].values():
        fact["at"] = (datetime.now(UTC) - timedelta(days=days)).isoformat(timespec="seconds")
    file.write_text(json.dumps(state))


def test_gas_and_fridge_space_are_asked_again_after_a_week(ready):
    _age(ready, 8)
    check = ready.agent.dish_check("s1", DISH)
    assert not check["pode_aceitar"]
    assert [p["detalhe"] for p in check["pendencias"]] == ["gás", "espaço na geladeira"]
    assert all("Faz 8 dias" in p["pergunta"] for p in check["pendencias"])
    ready.says("pode ser, aceito esse prato")
    with pytest.raises(SaborError, match="ainda não pode ser aceito"):
        ready.agent.dish_decide("s1", DISH, "accept", "aceito esse prato")


def test_what_does_not_run_out_is_never_asked_again(ready):
    _age(ready, 400)
    asked = {p["detalhe"] for p in ready.agent.dish_check("s1", DISH)["pendencias"]}
    assert asked == {"gás", "espaço na geladeira"}  # oven, burners, energy and time are still hers


def test_answers_of_this_week_still_count(ready):
    _age(ready, 6)
    assert ready.agent.dish_check("s1", DISH)["pode_aceitar"]


def test_a_new_answer_makes_it_fresh_again(ready):
    _age(ready, 30)
    ready.says("o gás dá conta sim, troquei o botijão ontem, e sobra espaço na geladeira")
    facts = [("gas", "o gás dá conta sim"), ("espaco_geladeira", "sobra espaço na geladeira")]
    ready.agent.kitchen_confirm("s1", [{"fact": f, "status": "yes", "quote": q} for f, q in facts])
    assert ready.agent.dish_check("s1", DISH)["pode_aceitar"]


def test_an_accepted_dish_raises_no_alert_only_because_time_passed(accepted):
    _age(accepted, 30)
    assert accepted.agent.menu_summary()["alertas"] == []


# ---- she already has a kind of what the recipe asks for: ask before sending her to buy it -----------------------

CREAM = {"name": "creme de leite", "quantity": 200, "unit": "g", "source_text": "1 caixinha (200 g) de creme de leite"}


def pieces(**more) -> dict:
    return {"name": "frango em pedaços", "quantity": 600, "unit": "g"} | more


def blocked_by(table, kind: str) -> list[dict]:
    return [b for b in table.agent.dish_check("s1", DISH)["pendencias"] if b["tipo"] == kind]


def test_buying_what_she_has_a_kind_of_waits_for_her_word(table):
    table.escondidinho(ingredients=[pieces(), CREAM])
    table.kitchen_is_ready()
    table.cream_costs()
    (found,) = blocked_by(table, "tem_parecido")
    assert "frango em pedaços" in found["detalhe"] and "Peito de frango" in found["detalhe"]
    assert "2 kg de Peito de frango" in found["pergunta"]
    with pytest.raises(SaborError) as error:
        table.accepts()
    assert "tem_parecido" in kinds(error)


def test_using_what_she_has_clears_it_and_buys_nothing(table):
    table.escondidinho(ingredients=[pieces(pantry_item="Peito de frango"), CREAM])
    assert not blocked_by(table, "tem_parecido")
    table.kitchen_is_ready()
    table.cream_costs()
    bought = [i["item"] for i in table.agent.dish_check("s1", DISH)["ingredientes"] if "comprar" in i]
    assert bought == ["creme de leite"]


def test_her_choice_to_buy_clears_it(table):
    table.says("prefiro comprar o frango em pedaços, o peito já tem dono")
    table.escondidinho(ingredients=[pieces(buy_quote="prefiro comprar o frango em pedaços"), CREAM])
    assert not blocked_by(table, "tem_parecido")


def test_a_choice_to_buy_she_never_made_is_refused(table):
    table.says("oi")
    with pytest.raises(SaborError):
        table.escondidinho(ingredients=[pieces(buy_quote="prefiro comprar o frango em pedaços"), CREAM])


def test_when_she_has_none_left_there_is_nothing_to_ask(table):
    table.escondidinho(ingredients=[pieces(), CREAM])
    table.says("E o peito de frango eu não tenho aqui, então pode colocar na lista de compra.")
    quote = "E o peito de frango eu não tenho aqui, então pode colocar na lista de compra."
    table.agent.pantry_update("s1", "Peito de frango", stock_quantity=0, unit="kg", quote=quote)
    assert not blocked_by(table, "tem_parecido")


@pytest.mark.parametrize(
    "name, has",
    [
        ("queijo", "Queijo mussarela"),
        ("feijão", "Feijão carioquinha"),
        ("farinha", "Farinha de trigo"),
        ("macarrão", "Macarrão espaguete"),
    ],
)
def test_the_plain_name_of_something_she_has_is_asked_too(table, name, has):
    table.escondidinho(ingredients=[{"name": name, "quantity": 200, "unit": "g"}, CREAM])
    (found,) = blocked_by(table, "tem_parecido")
    assert has in found["detalhe"]


@pytest.mark.parametrize(
    "name",
    [
        "molho de tomate",
        "leite condensado",
        "caldo de galinha",
        "farinha de rosca",
        "batata palha",
        "coxa de frango",
        "carne seca",
    ],
)
def test_another_product_with_a_word_in_common_is_not_asked(table, name):
    table.escondidinho(ingredients=[{"name": name, "quantity": 200, "unit": "g"}, CREAM])
    assert not blocked_by(table, "tem_parecido")


def test_an_accepted_dish_is_not_reopened_by_this_rule(accepted):
    assert not blocked_by(accepted, "tem_parecido")
    assert accepted.agent.alerts(accepted.agent.books()) == []


def test_a_way_around_the_gas_expires(ready):
    ready.asks("O gás dá conta?")
    ready.says("o gás tá no fim, mas dá pra cozinhar tudo de uma vez hoje")
    dish = "escondidinho-de-frango"
    way = {"dish_id": dish, "fact": "gas", "note": "cozinhar tudo de uma vez", "quote": "dá pra cozinhar tudo de uma vez hoje"}
    ready.agent.kitchen_confirm("s1", workaround=way)
    with ready.store.change("test", {}) as state:
        state["dishes"][dish]["workarounds"]["gas"]["at"] = state["kitchen"]["gas"]["at"] = "2020-01-01T00:00:00+00:00"
    with pytest.raises(SaborError) as error:
        ready.accepts()
    assert any(
        "dias que você me contou" in b["pergunta"] and "gás" in b["pergunta"].lower() for b in error.value.payload["pendencias"]
    )


def test_old_words_do_not_renew_an_expired_answer(ready):
    with ready.store.change("test", {}) as state:
        state["kitchen"]["gas"]["at"] = "2020-01-01T00:00:00+00:00"
    ready.says("quero o escondidinho")
    with pytest.raises(SaborError, match="antiga"):
        ready.agent.kitchen_confirm("s1", [{"fact": "gas", "status": "yes", "quote": "o gás dá conta"}])
