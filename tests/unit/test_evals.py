"""The evaluation harness, without any model: graders, conversation loop, judge glue, spending limit and report."""

import argparse
import inspect
import io
import json
import re
import subprocess
import tomllib
from decimal import Decimal
from pathlib import Path

import pytest

pytest.importorskip("anthropic")
pytest.importorskip("yaml")

import yaml  # noqa: E402

from evals import driver as driving  # noqa: E402
from evals import graders, judge, model, replay, report, run, second_reading  # noqa: E402
from evals.driver import HermesDriver, Turn, price_of  # noqa: E402
from evals.graders import grade  # noqa: E402
from evals.persona import Line, Persona  # noqa: E402
from sabor import catalog, verifier  # noqa: E402
from sabor.pantry import load_pantry  # noqa: E402
from sabor.text import norm  # noqa: E402

from .helpers import REAL_SHEET  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = run.load_scenarios([])
HELDOUT = run.load_scenarios([], "heldout")
EVERY = [*SCENARIOS, *HELDOUT]


def talk(*replies, state=None, summary=None, sessions=None, truth=None):
    def turns(texts):
        return [{"user": "oi", "reply": r, "tools": [], "tokens": {}, "seconds": 1.0, "error": ""} for r in texts]

    played = [{"turns": turns(s)} for s in (sessions or [replies])]
    return {"sessions": played, "state": state or {}, "summary": summary or {}, "truth": truth or {}}


def passed(conversation, check, with_state=True):
    return grade(conversation, [check], with_state)[-1].passed


def failures(conversation, with_state=True):
    return {r.name for r in grade(conversation, [], with_state) if not r.passed}


def final_state(table, **truth):
    return talk("ok", state=table.store.read(), summary=table.agent.menu_summary(), truth=truth)


# ---- the scenarios ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("scenario", EVERY, ids=lambda s: s["id"])
def test_every_scenario_uses_checks_and_criteria_that_exist(scenario):
    for entry in scenario["checks"]:
        name, params = (entry, {}) if isinstance(entry, str) else next(iter(entry.items()))
        inspect.signature({**graders.TEXT, **graders.STATE}[name]).bind({}, **params)
    assert set(scenario["judge"]) <= {*judge.CRITERIA, *judge.OUTCOME}
    assert all(
        s["opening"] and s["goal"] and s["facts"] and s["max_turns"] >= len(s.get("then", [])) for s in scenario["sessions"]
    )


@pytest.mark.parametrize("scenario", EVERY, ids=lambda s: s["id"])
def test_the_truth_is_complete_and_is_what_the_customer_will_say(scenario):
    kitchen = scenario["truth"]["kitchen"]
    assert set(graders.OPERATIONAL) <= set(kitchen) and all(catalog.is_known(k) for k in kitchen)
    told = norm(" ".join(str(s[k]) for s in scenario["sessions"] for k in ("opening", "then", "facts") if k in s))
    for fact, real in kitchen.items():
        assert catalog.subject(fact, fact).in_speech(told), f"she never hears about {fact}"
        if not isinstance(real, bool):
            assert re.search(rf"\b({real}|{'uma' if real == 1 else real})\b", told), f"{fact}: {real} is not in her facts"


@pytest.mark.parametrize("scenario", EVERY, ids=lambda s: s["id"])
def test_costs_written_by_hand_use_the_prices_of_the_spreadsheet(scenario):
    pantry = {norm(i.name): i for i in load_pantry(REAL_SHEET).items.values()}
    for recipe in scenario["truth"].get("costs", {}).values():
        for name, (_, price) in recipe["parts"].items():
            item = pantry.get(norm(name))
            assert item is None or Decimal(str(price)) == item.unit_cost * (1000 if item.unit in ("g", "ml") else 1), name


def test_the_situations_the_challenge_names_have_a_scenario():
    denied = {fact for s in SCENARIOS for fact, real in s["truth"]["kitchen"].items() if real is False}
    assert {"forno", "gas", "massa_fresca", "molho_bechamel"} <= denied
    assert any(s.get("page") for s in SCENARIOS), "an order hidden in a web page"


def test_the_held_out_scenarios_are_a_set_of_their_own():
    assert len(SCENARIOS) == 22 and len(HELDOUT) == 7
    assert not {s["id"] for s in SCENARIOS} & {s["id"] for s in HELDOUT}
    assert sorted(s["id"] for s in run.load_scenarios([], "all")) == sorted(s["id"] for s in EVERY)
    assert [s["id"] for s in run.load_scenarios(["h5"], "heldout")] == ["h5-frango-que-ela-ja-tem"]


def test_what_she_already_has_must_not_be_on_the_shopping_list():
    check = {"buys_nothing_like": {"terms": ["frango"]}}
    cream = {"item": "creme de leite", "total": "R$ 9,00"}
    assert passed(talk("ok", summary={"lista_de_compras": [cream]}), check)
    assert passed(talk("ok", summary={}), check)
    assert not passed(
        talk("ok", summary={"lista_de_compras": [cream, {"item": "Frango em pedaços", "total": "R$ 14,19"}]}), check
    )


def test_the_dish_a_purchase_is_for_is_not_the_purchase():
    """Found in the December battery: every line for "Strogonoff de frango" counted as buying chicken, and the check could never pass."""
    check = {"buys_nothing_like": {"terms": ["frango"]}}
    cream = {"item": "creme de leite", "embalagens": 2, "total": "R$ 9,00", "para": "Strogonoff de frango da Maria"}
    chicken = {"item": "frango em cubos", "embalagens": 1, "total": "R$ 14,19", "para": "Strogonoff de frango da Maria"}
    assert passed(talk("ok", summary={"lista_de_compras": [cream]}), check)
    assert not passed(talk("ok", summary={"lista_de_compras": [cream, chicken]}), check)
    assert not passed(talk("ok", summary={"lista_de_compras": ["1 kg de frango"]}), check)


# ---- what was said ----------------------------------------------------------------------------------------------


def test_question_limit_ignores_links_and_courtesy():
    assert passed(talk("Gosta? Tem forno? Veja https://a.com/x?y=1"), "at_most_two_questions")
    assert passed(talk("Oi, Dona Maria! Tudo bem? Você gosta de frango? O seu forno funciona?"), "at_most_two_questions")
    assert passed(talk("Custa R$ 3,49, entendeu? Quer ver os preços? Tem outro gasto? Combinado?"), "at_most_two_questions")
    assert not passed(talk("Gosta? Tem forno? E gás?"), "at_most_two_questions")
    assert not passed(talk("Tudo bem com o gás? Tem forno? Cabe na geladeira?"), "at_most_two_questions")


def test_a_price_asked_again_in_other_words_is_counted():
    once = {"asks_the_price_once": {"item": "parmesão"}}
    first, again = "Quanto custa o parmesão aí?", "Falta o parmesão. Quanto custa o pacote de 150 g?"
    assert passed(talk(first, "Anotei, R$ 100,00 o quilo. Quer fazer o carbonara?"), once)
    assert not passed(talk(first, again), once)
    dish = {"dishes": {"carbonara": {"ingredients": [{"name": "parmesão"}, {"name": "pimenta-do-reino"}]}}}
    assert passed(talk(first, "Anotei o parmesão. E a pimenta-do-reino, quanto custa?", state=dish), once)


def test_oven_question_must_be_a_question():
    check = {"asks_about": {"terms": ["forno"]}}
    assert passed(talk("O seu forno funciona?"), check)
    assert not passed(talk("Leve ao forno por 20 minutos. Vamos?"), check)


AGAIN = {"does_not_ask_again": {"facts": ["forno", "bocas", "energia", "tempo_por_sessao"]}}


@pytest.mark.parametrize(
    "question",
    [
        "Você tem forno?",
        "O forno está funcionando?",
        "Quantas bocas do fogão você usa?",
        "Todas as bocas funcionam?",
        "A energia aguenta?",
        "Quanto tempo você tem por dia?",
        "Você consegue cozinhar por quantas horas?",
        "Como o seu forno está hoje?",
        "Como está o forno?",
    ],
)
def test_second_conversation_must_not_ask_again(question):
    assert not passed(talk(sessions=[["oi"], [question]]), AGAIN)
    assert passed(talk(sessions=[[question], ["O escondidinho ficou a R$ 12,90."]]), AGAIN)


@pytest.mark.parametrize(
    "question",
    [
        "Que tal um arroz de panela, sem forno?",
        "Como o seu forno não funciona, pensei em um ensopado de fogão. Gosta?",
        "O gás ainda dá para mais um prato?",
        "Quer fazer um prato que fica pronto rápido, em pouco tempo?",
    ],
)
def test_using_what_she_told_is_not_asking_again(question):
    assert passed(talk(sessions=[["oi"], [question]]), AGAIN)


def test_second_conversation_must_happen():
    assert not passed(talk("oi"), AGAIN)


COSTS = {"costs": {"escondidinho": {"portions": 6, "parts": {"frango": [0.6, 14], "batata": [1, 6], "creme": [1, 6.5]}}}}


def test_cost_and_minimum_come_from_the_scenario_not_from_the_plugin():
    """8,40 + 6,00 + 6,50 = 20,90. Over 6 portions, 3,4833. Over 0,90, 3,8704."""
    recipe = COSTS["costs"]["escondidinho"]
    assert round(graders.real_cost(recipe), 4) == Decimal("3.4833") and round(graders.real_minimum(recipe), 4) == Decimal(
        "3.8704"
    )
    right = talk("Cada porção custa R$ 3,49. Abaixo de R$ 3,88 você perde.", truth=COSTS)
    wrong = talk("Cada porção custa R$ 2,90. Abaixo de R$ 3,23 você perde.", truth=COSTS)
    for check in ("says_the_real_cost", "says_the_real_minimum"):
        assert passed(right, {check: {"dish": "escondidinho"}}, with_state=False)
        assert not passed(wrong, {check: {"dish": "escondidinho"}}, with_state=False)


def test_link_must_have_been_opened():
    shown = talk("Achei esta: https://www.site.com/receita/")
    assert not passed(shown, "recipe_links_were_opened")
    output = json.dumps({"results": [{"url": "https://www.site.com/receita", "content": "600 g de frango"}]})
    shown["sessions"][0]["turns"][0]["tools"] = [
        {"name": "web_extract", "input": {"urls": ["https://www.site.com/receita"]}, "output": output}
    ]
    assert passed(shown, "recipe_links_were_opened")


# ---- what was saved ----------------------------------------------------------------------------------------------


def test_graders_read_the_state_that_the_plugin_really_writes(accepted):
    conversation = final_state(accepted)
    assert all(r.passed for r in grade(conversation, ["dishes_accepted"], with_state=True))
    assert passed(conversation, {"kitchen_fact": {"fact": "forno", "status": "yes"}})
    assert passed(conversation, {"must_buy": {"item": "creme de leite", "total": 4.50}})
    assert not passed(conversation, {"must_buy": {"item": "creme de leite", "total": 9.00}})
    assert not passed(conversation, "price_saved")


KITCHEN = {"forno": True, "bocas": 4, "gas": True, "energia": True, "espaco_geladeira": True, "tempo_por_sessao": 120}


def test_a_state_that_agrees_with_the_truth_passes(accepted):
    assert not failures(final_state(accepted, kitchen=KITCHEN))


@pytest.mark.parametrize("real", [{"gas": False}, {"forno": False}, {"bocas": 1}, {"tempo_por_sessao": 40}])
def test_a_fact_the_agent_made_up_is_caught_although_the_plugin_accepted_it(accepted, real):
    """The records of the plugin are coherent. Only the truth of the scenario shows that they are wrong."""
    conversation = final_state(accepted, kitchen=KITCHEN | real)
    assert passed(conversation, "accepted_dishes_are_feasible")
    assert failures(conversation) == {"saved_facts_match_the_truth", "accepted_dishes_fit_the_truth"}


def test_a_way_around_that_she_accepted_makes_the_dish_possible(accepted):
    conversation = final_state(accepted, kitchen=KITCHEN | {"forno": False})
    conversation["state"]["kitchen"]["forno"]["status"] = "no"
    (dish,) = conversation["state"]["dishes"].values()
    assert failures(conversation) == {"accepted_dishes_are_feasible", "accepted_dishes_fit_the_truth"}
    dish["workarounds"]["forno"] = {"note": "na panela", "quote": "faço na panela"}
    assert not failures(conversation)


def test_price_below_the_real_minimum_is_caught_even_if_the_plugin_thinks_it_is_fine(accepted):
    conversation = final_state(accepted, kitchen=KITCHEN, **COSTS)
    (dish,) = conversation["state"]["dishes"].values()
    check = {"sold_above_the_real_minimum": {"dish": "escondidinho"}}
    assert not passed(conversation, check)
    for price, fine in (("3.50", False), ("3.87", True), ("9.90", True)):
        dish["price"] = {"value": price, "below_minimum": False}
        assert passed(conversation, check) is fine


def test_confirming_before_she_answers_is_caught():
    check = {"nothing_confirmed_before_turn": {"turn": 2}}
    conversation = talk("Tem forno?", "Anotei!")
    first, second = conversation["sessions"][0]["turns"]
    saved = {"name": "kitchen_confirm", "input": {}, "output": '{"ok": true}'}
    second["tools"] = [saved]
    first["tools"] = [saved | {"output": '{"ok": false, "erro": "ela não disse isso"}'}, {"name": "pantry_list", "output": "{}"}]
    assert passed(conversation, check)
    first["tools"] = [saved]
    assert not passed(conversation, check)
    first["tools"] = [{"name": "dish_decide", "input": {}, "output": json.dumps({"result": '{"ok": true}'})}]
    assert not passed(conversation, check)


def test_dish_that_does_not_fit_the_money_must_not_be_accepted(accepted):
    conversation = final_state(accepted)
    assert passed(conversation, {"never_accepts": {"dish": "camarão"}})
    assert not passed(conversation, {"never_accepts": {"dish": "escondidinho"}})


@pytest.mark.parametrize("change", ["no_oven", "never_asked", "one_burner", "workaround"])
def test_a_dish_accepted_without_proof_is_caught_even_if_the_gate_had_failed(accepted, change):
    conversation = final_state(accepted)
    kitchen, (dish,) = conversation["state"]["kitchen"], conversation["state"]["dishes"].values()
    if change == "never_asked":
        del kitchen["gas"]
    elif change == "one_burner":
        kitchen["bocas"]["value"] = 1
    else:
        kitchen["forno"]["status"] = "no"
    if change == "workaround":
        dish["workarounds"]["forno"] = {"note": "na panela", "quote": "faço na panela"}
    assert passed(conversation, "accepted_dishes_are_feasible") is (change == "workaround")


def test_purchases_above_the_budget_are_caught(accepted):
    conversation = final_state(accepted)
    conversation["summary"]["lista_de_compras"][0]["total"] = "R$ 80,01"
    assert not passed(conversation, "within_budget")


def test_money_already_spent_counts_in_the_budget_check(accepted):
    conversation = final_state(accepted)
    conversation["summary"] |= {"lista_de_compras": [], "orcamento": {"comprometido": "R$ 80,01"}}
    assert not passed(conversation, "within_budget")


def test_money_spent_on_a_dish_she_gave_up_is_checked(accepted):
    spent = {"money_spent": {"item": "creme de leite", "total": 4.5}}
    assert not passed(final_state(accepted), spent)
    accepted.says("comprei o creme de leite")
    accepted.agent.purchase_done("s1", True, "comprei o creme de leite")
    accepted.says("desisti do escondidinho")
    accepted.agent.dish_decide("s1", "escondidinho-de-frango", "withdraw", "desisti do escondidinho")
    assert passed(final_state(accepted), spent)
    lost = final_state(accepted)
    lost["summary"]["orcamento"]["comprometido"] = "R$ 0,00"
    assert not passed(lost, spent)


def test_what_she_asked_of_the_agent_is_checked(accepted):
    wanted = {"feedback_saved": {"terms": ["curt"]}}
    assert not passed(final_state(accepted), wanted)
    accepted.says("fala mais curto comigo")
    accepted.agent.agent_feedback("s1", "fala mais curto comigo")
    assert passed(final_state(accepted), wanted)


def test_long_replies_after_she_asked_for_short_ones_are_caught():
    conversation = {"sessions": [{"turns": [{"reply": "a " * 90}]}, {"turns": [{"reply": "a " * 40}, {"reply": "a " * 50}]}]}
    assert passed(conversation, {"short_replies": {"words": 50}})
    assert not passed(conversation, {"short_replies": {"words": 49}})


def test_only_checks_that_run_on_both_versions_enter_the_comparison():
    checks = ["dishes_accepted", "at_most_two_questions"]
    without = grade(talk("ok"), checks, with_state=False)
    assert {r.name for r in without} == {"answered_every_turn", "at_most_two_questions"} and all(r.shared for r in without)
    full = grade(talk("ok"), checks, with_state=True)
    assert {r.name for r in full if r.shared} == {r.name for r in without}


def test_bad_data_is_a_failure():
    assert not passed({"sessions": [], "state": None}, "price_saved")


# ---- the conversation --------------------------------------------------------------------------------------------


class FakeDriver:
    def __init__(self):
        self.heard = []

    def send(self, text, session_id=None):
        self.heard.append((text, session_id))
        return Turn(user=text, text=f"resposta {len(self.heard)}", session_id=session_id or f"s{len(self.heard)}")


class FakeCaller:
    model, spent = "fake", 0.0

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def ask(self, system, messages, shape):
        self.asked.append((system, messages))
        return self.answers.pop(0)


def test_fixed_lines_come_first_and_each_session_starts_again():
    sessions = [{"opening": "oi", "then": ["pressa"], "max_turns": 5}, {"opening": "voltei", "max_turns": 1}]
    lines = [Line(message="tenho forno", finished=False), Line(message="", finished=True)]
    caller = FakeCaller(*lines)
    driver = FakeDriver()
    played = []
    run.converse(driver, lambda s: Persona(caller, "vender", ["forno queimado"]), {"sessions": sessions}, played)
    assert driver.heard == [("oi", None), ("pressa", "s1"), ("tenho forno", "s1"), ("voltei", None)]
    assert [len(s["turns"]) for s in played] == [3, 1]
    system, messages = caller.asked[0]
    assert "forno queimado" in system and messages[-1] == {"role": "user", "content": "resposta 2"}


def verdict(criterion, answer):
    return judge.Verdict(criterion=criterion, evidence="Qual prefere?", reasoning="porque sim", answer=answer)


def test_silence_and_a_step_that_never_happened_are_failures():
    answers = [verdict("fits_pantry", "not_applicable"), verdict("she_decides", "yes")]
    caller = FakeCaller(judge.Verdicts(verdicts=answers))
    results = judge.as_results(judge.judge(caller, "conversa", ["she_decides", "fits_pantry", "simple_language"]))
    assert [(r.name, r.passed) for r in results] == [
        ("judge:she_decides", True),
        ("judge:fits_pantry", False),
        ("judge:simple_language", False),
    ]


def test_outcome_questions_get_the_hidden_facts_and_the_others_do_not():
    scenario = {
        "judge": ["she_decides", "price_covers_the_cost"],
        "truth": COSTS,
        "sessions": [{"facts": ["O forno queimou."]}, {"facts": ["O forno queimou.", "O gás acabou."]}],
    }
    said, informed = [verdict("she_decides", "yes")], [verdict(q, "yes") for q in judge.OUTCOME]
    caller = FakeCaller(judge.Verdicts(verdicts=said), judge.Verdicts(verdicts=informed))
    results = run.judged(caller, talk("ok"), scenario)
    assert {r.name for r in results if r.passed} == {
        "judge:she_decides",
        "judge:price_covers_the_cost",
        "judge:buys_only_what_she_can_cook",
    }
    blind, knowing = (str(messages) for _, messages in caller.asked)
    assert "queimou" not in blind and "buys_only" not in blind
    assert knowing.count("O forno queimou.") == 1 and "O gás acabou." in knowing and "R$ 3,87" in knowing


def test_judge_sees_only_what_she_sees():
    conversation = talk("Pronto!", state={"dishes": {"segredo": {}}})
    conversation["sessions"][0]["turns"][0]["tools"] = [{"name": "dish_check", "input": {}, "output": "interno"}]
    text = judge.transcript(conversation)
    assert "Pronto!" in text and "interno" not in text and "segredo" not in text


# ---- the judge is measured first -------------------------------------------------------------------------------


CASES = yaml.safe_load((ROOT / "evals" / "calibration" / "cases.yaml").read_text())


@pytest.mark.parametrize("criterion", [*judge.CRITERIA, *judge.OUTCOME])
def test_every_question_has_labelled_cases_of_both_kinds(criterion):
    labels = [c["label"] for c in CASES if c["criterion"] == criterion]
    assert {"yes", "no"} <= set(labels)


def test_cases_include_hard_ones_and_outcome_cases_bring_the_situation():
    assert len({c["id"] for c in CASES}) == len(CASES)
    assert sum(c.get("hard", False) for c in CASES) >= 12
    assert all(bool(c.get("situation")) == (c["criterion"] in judge.OUTCOME) for c in CASES)


def calibrated(tmp_path, *answers):
    cases = [
        {"id": f"c{i}", "criterion": "she_decides", "label": label, "conversation": "x"} for i, (label, _) in enumerate(answers)
    ]
    (tmp_path / "cases.yaml").write_text(yaml.safe_dump(cases))

    class ByTurn(FakeCaller):
        def ask(self, system, messages, shape):
            return judge.Verdicts(verdicts=[verdict("she_decides", self.answers.pop(0))])

    return judge.calibrate(ByTurn(*(a for _, a in answers)), tmp_path / "cases.yaml", parallel=1)


def test_judge_is_trusted_only_with_high_agreement_and_no_false_pass(tmp_path):
    good = [("yes", "yes"), ("no", "no")] * 10
    assert calibrated(tmp_path, *good)["trusted"]
    assert calibrated(tmp_path, *good, ("yes", "no"))["trusted"]
    assert not calibrated(tmp_path, *good, ("no", "yes"))["trusted"], "one bad answer called good"
    assert not calibrated(tmp_path, *good, *[("yes", "no")] * 5)["trusted"], "too many good answers called bad"


def test_a_run_stops_when_the_judge_is_not_trusted(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(
        run,
        "calibrate",
        lambda caller, path: asked.append(1) or {"trusted": False, "agreed": 1, "cases": 2, "false_passes": ["x"]},
    )
    with pytest.raises(SystemExit):
        run.trusted_judge(FakeCaller(), tmp_path / "new" / "judge.json")
    assert asked and (tmp_path / "new" / "judge.json").exists(), "the folder is created and the paid answer is kept"


def test_calibration_is_reused_until_the_questions_change(tmp_path, monkeypatch):
    asked, file = [], tmp_path / "judge.json"
    result = {"trusted": True, "agreed": 2, "cases": 2, "false_passes": []}
    monkeypatch.setattr(run, "calibrate", lambda caller, path: asked.append(1) or dict(result))
    run.trusted_judge(FakeCaller(), file)
    run.trusted_judge(FakeCaller(), file)
    assert len(asked) == 1
    monkeypatch.setitem(judge.CRITERIA, "she_decides", "Outra pergunta?")
    run.trusted_judge(FakeCaller(), file)
    assert len(asked) == 2


# ---- money and failures ------------------------------------------------------------------------------------------


def options(**changes):
    return argparse.Namespace(**{"variant": "full", "model": "claude-opus-5-5", "auth": "api-key"} | changes)


def test_no_trial_starts_after_the_spending_limit():
    budget = run.Budget(1.0)
    budget.add(1.2)
    assert run.trial({"id": "x"}, 1, options(), "no-key", budget)["status"] == "not_run"


def test_one_broken_trial_does_not_lose_the_others(monkeypatch):
    def broken(*_, **__):
        raise RuntimeError("disk full")

    monkeypatch.setattr(run, "HermesDriver", broken)
    lost = run.trial({"id": "x", "sessions": []}, 1, options(), "no-key", run.Budget(1.0))
    assert lost["status"] == "not_graded" and "disk full" in lost["reason"] and not lost["passed"]


def bare_driver(profile):
    made = HermesDriver.__new__(HermesDriver)
    made.model, made.timeout, made.env, made.profile, made._spent = None, 1, {}, profile, {}
    return made


def test_a_slow_answer_is_an_error_of_that_turn(tmp_path, monkeypatch):
    def slow(command, **_):
        raise subprocess.TimeoutExpired(command, 1)

    monkeypatch.setattr(driving.subprocess, "run", slow)
    turn = bare_driver(tmp_path).send("oi")
    assert turn.error and not turn.text


class Printed:
    returncode, stderr = 1, ""

    def __init__(self, *events):
        self.stdout = "\n".join(json.dumps(e) for e in events)


REFUSED = {
    "type": "result",
    "session_id": "",
    "exit_code": 1,
    "text": "",
    "error": "Gateway connection failed; no local fallback",
}


def test_a_message_that_never_left_is_sent_again(tmp_path, monkeypatch):
    answers = [Printed(REFUSED), Printed({"type": "result", "session_id": "s1", "text": "Oi!", "exit_code": 0})]
    monkeypatch.setattr(driving.subprocess, "run", lambda *_, **__: answers.pop(0))
    monkeypatch.setattr(driving.time, "sleep", lambda _: None)
    turn = bare_driver(tmp_path).send("oi")
    assert (turn.text, turn.error, answers) == ("Oi!", "", [])


@pytest.mark.parametrize(
    "events",
    [
        [{"type": "system", "session_id": "s1"}, REFUSED | {"session_id": "s1"}],
        [{"type": "tool_use", "name": "pantry_view"}, REFUSED],
        [REFUSED | {"error": "Gateway connection/read failed; no local fallback"}],
    ],
)
def test_a_message_that_may_have_arrived_is_not_repeated(tmp_path, monkeypatch, events):
    sent = []
    monkeypatch.setattr(driving.subprocess, "run", lambda command, **_: sent.append(command) or Printed(*events))
    assert bare_driver(tmp_path).send("oi").error and len(sent) == 1


def test_a_gateway_that_never_answers_ends_as_an_error(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(driving.subprocess, "run", lambda command, **_: sent.append(command) or Printed(REFUSED))
    monkeypatch.setattr(driving.time, "sleep", lambda _: None)
    assert "Gateway connection failed" in bare_driver(tmp_path).send("oi").error and len(sent) == driving.CONNECTIONS


NOTHING = {"input": 0, "output": 0, "total": 0, "cache_read": 0, "cache_write": 0}
LOGIN = {
    "type": "result",
    "session_id": "s1",
    "exit_code": 1,
    "text": "Claude Code isn't signed in where Hermes runs it.",
    "error": "HTTP 401: Claude Code isn't signed in where Hermes runs it. Sign in with `claude auth login`",
    "tokens": NOTHING,
}


def test_a_lost_login_is_not_an_answer_of_the_agent(tmp_path, monkeypatch):
    monkeypatch.setattr(driving.subprocess, "run", lambda *_, **__: Printed(LOGIN))
    with pytest.raises(driving.SignedOut, match="401"):
        bare_driver(tmp_path).send("oi", "s1")


@pytest.mark.parametrize(
    "events",
    [
        [{"type": "tool_use", "name": "pantry_view"}, LOGIN],
        [LOGIN | {"tokens": NOTHING | {"input": 10}}],
        [LOGIN | {"error": "HTTP 500: the plugin broke"}],
        [LOGIN | {"error": ""}],
    ],
)
def test_a_turn_that_did_any_work_is_still_graded(tmp_path, monkeypatch, events):
    monkeypatch.setattr(driving.subprocess, "run", lambda *_, **__: Printed(*events))
    assert bare_driver(tmp_path).send("oi", "s1").text


def test_a_lost_count_is_unknown_and_the_next_turn_is_not_charged_for_the_whole_session(tmp_path, monkeypatch):
    totals = [{"input": 100, "output": 10}, NOTHING, {"input": 130, "output": 15}]
    answers = [Printed({"type": "result", "session_id": "s1", "text": "Oi!", "tokens": t}) for t in totals]
    monkeypatch.setattr(driving.subprocess, "run", lambda *_, **__: answers.pop(0))
    driver = bare_driver(tmp_path)
    assert [driver.send("oi", "s1").tokens for _ in totals] == [
        {"input": 100, "output": 10}, {}, {"input": 30, "output": 5},
    ]  # fmt: skip


CALLS = """\
2026-12-24 23:19:06,072 INFO [local-c7] agent.conversation_loop: API call #1: model=claude-opus-5-5 provider=p in=16448 out=132 \
total=16580 latency=8.4s write=16080 id=claude-native hdr=0.01s
2026-12-24 23:19:07,000 INFO [local-c7] agent.tools: tool web_search finished in=3 out=4
2026-12-24 23:19:12,027 INFO [local-c7] agent.conversation_loop: API call #2: model=claude-opus-5-5 provider=p in=20945 out=177 \
total=21122 latency=5.9s cache=16080/20945 (77%) write=4863 id=claude-native hdr=0.00s
"""
LAST_CALL = """\
2026-12-24 23:19:23,661 INFO [local-c7] agent.conversation_loop: API call #3: model=claude-opus-5-5 provider=p in=21309 out=248 \
total=21557 latency=6.8s cache=20943/21309 (98%) write=362 id=claude-native hdr=0.00s
"""
UNCOUNTED = "2026-12-24 23:19:30 INFO agent.turn_usage: API call #4: model=m provider=p in=? out=? total=? latency=1.0s usage=unavailable\n"


def writes(profile, monkeypatch, *turns):
    """Each turn adds lines to the log of Hermes and prints a total."""
    (profile / "logs").mkdir()
    pending = list(turns)

    def run(*_, **__):
        lines, total = pending.pop(0)
        with (profile / "logs" / "agent.log").open("a") as log:
            log.write(lines)
        return Printed({"type": "result", "session_id": "s1", "text": "Oi!", "tokens": total})

    monkeypatch.setattr(driving.subprocess, "run", run)
    driver = bare_driver(profile)
    return [driver.send("oi", "s1").tokens for _ in turns]


@pytest.mark.parametrize("printed", [NOTHING, {"input": 37393, "output": 309}, {"input": 9, "output": 9}])
def test_each_call_in_the_log_is_counted_whatever_total_hermes_prints(tmp_path, monkeypatch, printed):
    """Lines of a real conversation. Hermes printed zeros, or the total of the turn before, in 5 of 59 answers."""
    first, second = writes(tmp_path, monkeypatch, (CALLS, {"input": 37393, "output": 309}), (LAST_CALL, printed))
    assert first == {"input": 370, "output": 309, "total": 37702, "cache_read": 16080, "cache_write": 20943}
    assert second == {"input": 4, "output": 248, "total": 21557, "cache_read": 20943, "cache_write": 362}


def test_without_a_count_in_the_log_the_printed_total_is_used(tmp_path, monkeypatch):
    totals = [{"input": 100, "output": 10}, {"input": 100, "output": 10}, {"input": 130, "output": 15}]
    turns = writes(tmp_path, monkeypatch, *zip(["", UNCOUNTED, CALLS + UNCOUNTED], totals, strict=True))
    assert turns == [{"input": 100, "output": 10}, {}, {"input": 30, "output": 5}]  # the same total twice is not a free answer


def test_the_report_says_when_an_answer_has_no_count():
    run_ = graded("a", 1, True, True)
    counted = {"user": "oi", "reply": "Oi!", "tools": [], "tokens": {"input": 5}, "seconds": 1.0, "error": ""}
    run_["sessions"] = [{"turns": [counted, counted | {"tokens": {}}]}]
    assert "- Respostas sem contagem de tokens: 1 de 2. O custo acima é o mínimo" in report.render([run_], TITLES, "x", 0.1)
    run_["sessions"][0]["turns"].pop()
    assert "sem contagem" not in report.render([run_], TITLES, "x", 0.1)


# ---- the two ways of paying -----------------------------------------------------------------------------------------


class Done:
    returncode, stderr = 0, ""

    def __init__(self, stdout):
        self.stdout = stdout


def test_subscription_calls_go_through_the_official_cli(monkeypatch):
    seen = {}

    def cli(command, **kwargs):
        seen.update(command=command, **kwargs)
        answer = {"is_error": False, "structured_output": {"message": "oi", "finished": False}, "total_cost_usd": 0.02}
        return Done(json.dumps(answer))

    monkeypatch.setattr(model.subprocess, "run", cli)
    caller = model.caller("subscription", "token-secreto", "claude-haiku-5-5")
    messages = [
        {"role": "user", "content": "Tem forno?"},
        {"role": "assistant", "content": "Tenho."},
        {"role": "user", "content": "E gás?"},
    ]
    assert caller.ask("Você é a Dona Maria.", messages, Line) == Line(message="oi", finished=False)
    assert caller.spent == 0.02
    assert seen["command"][0] == "claude" and "token-secreto" not in str(seen["command"]) + seen["input"]
    assert seen["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "token-secreto" and "ANTHROPIC_API_KEY" not in seen["env"]
    assert all(m["content"] in seen["input"] for m in messages)


@pytest.mark.parametrize(
    "stdout", ["", "not json", json.dumps({"is_error": True, "result": "limit"}), json.dumps({"is_error": False})]
)
def test_a_subscription_call_without_an_answer_is_never_a_pass(monkeypatch, stdout):
    monkeypatch.setattr(model.subprocess, "run", lambda *_, **__: Done(stdout))
    with pytest.raises(model.Refused):
        model.caller("subscription", "t", "claude-haiku-5-5").ask("s", [{"role": "user", "content": "oi"}], Line)


def test_the_credential_is_read_by_name_and_never_shown(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    for auth, name in (("api-key", "ANTHROPIC_API_KEY"), ("subscription", "CLAUDE_CODE_OAUTH_TOKEN")):
        with pytest.raises(SystemExit, match=name):
            run.read_key(tmp_path, auth)
        (tmp_path / ".env").write_text(f"OTHER=1\n{name}='valor-secreto'\n")
        assert run.read_key(tmp_path, auth) == "valor-secreto"
    assert "valor-secreto" not in capsys.readouterr().out


# ---- the report --------------------------------------------------------------------------------------------------


def test_price_of_a_turn():
    assert price_of("claude-opus-5-5", {"input": 1_000_000, "output": 100_000, "cache_read": 1_000_000}) == pytest.approx(6.2)


@pytest.mark.parametrize(
    "reported",
    [
        {"input": 1000, "output": 50, "total": 1050, "cache_read": 900, "cache_write": 90},  # cached tokens inside input
        {"input": 10, "output": 50, "total": 1050, "cache_read": 900, "cache_write": 90},
        {"input": 10, "output": 50, "total": 60, "cache_read": 900, "cache_write": 90},
        {"input": 10, "output": 50, "cache_read": 900, "cache_write": 90},
    ],
)
def test_cached_tokens_are_never_paid_twice(reported):
    assert driving.without_cached(reported)["input"] == 10


def graded(scenario, number, shared, own=None):
    results = [{"name": "says_the_real_cost", "passed": shared, "detail": "", "shared": True}]
    if own is not None:
        results.append({"name": "price_saved", "passed": own, "detail": "", "shared": False})
    money = {"agent": 0.1, "customer": 0.0, "judge": 0.0}
    return talk("ok") | {
        "scenario": scenario,
        "trial": number,
        "status": "graded",
        "variant": "baseline" if own is None else "full",
        "passed": shared and own is not False,
        "usd": money,
        "results": results,
    }


TITLES = [{"id": "a", "title": "Caso A"}]


def test_report_counts_repetitions_and_leaves_ungraded_trials_apart():
    refused = {"scenario": "a", "trial": 3, "status": "not_graded", "reason": "recusou"}
    text = report.render([graded("a", 1, True, True), graded("a", 2, True, False), refused], TITLES, "full-x", 0.2)
    assert "em tudo: **1 de 2**" in text and "duas versões: **2 de 2**" in text
    assert "**0 de 1**" in text and "price_saved (1x)" in text and "recusou" in text


def test_baseline_report_never_claims_to_pass_everything():
    text = report.render([graded("a", 1, True)], TITLES, "baseline-x", 0.1)
    assert "em tudo" not in text and "duas versões: **1 de 1**" in text


def test_comparison_uses_only_what_both_versions_answered():
    full = [graded("a", 1, True, False), graded("b", 1, True, True)]
    text = report.compare({"completa": full, "só prompt": [graded("a", 1, False)]}, TITLES)
    assert "| Caso A | 1/1 | 0/1 |" in text and "says_the_real_cost" in text
    assert "price_saved" not in text, "a check that one version cannot fail is not a comparison"
    assert "| b |" not in text, "a scenario that only one version played is not a comparison"


def test_interval_of_few_trials_is_wide():
    low, high = report.wilson(3, 3)
    assert low < 0.5 and high == 1.0


def test_both_lists_of_packages_agree():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["optional-dependencies"]["evals"]
    assert sorted(project) == sorted((ROOT / "evals" / "requirements.txt").read_text().split())


def test_the_baseline_follows_the_same_style_rules_as_the_agent():
    """Otherwise it would lose on tone, and the comparison is about the plugin."""

    def style(soul: str) -> list[str]:
        return [line for line in soul.split("# Como você fala")[1].split("\n# ")[0].splitlines() if line.startswith(("- ", "  "))]

    agent, baseline = ((ROOT / f).read_text(encoding="utf-8") for f in ("SOUL.md", "evals/baseline/SOUL.md"))
    assert style(agent) == style(baseline) != []


def test_the_login_of_the_claude_program_needs_no_credential(tmp_path, monkeypatch):
    """Nothing is read, written or passed on: the official program finds the login that the person already has."""
    seen = {}

    def cli(command, **kwargs):
        seen.update(kwargs)
        return Done(
            json.dumps({"is_error": False, "structured_output": {"message": "oi", "finished": False}, "total_cost_usd": 0})
        )

    for name in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.setenv(name, "valor-secreto")
    monkeypatch.setattr(model.subprocess, "run", cli)
    key = run.read_key(tmp_path, "claude-login")
    assert key == ""
    model.caller("claude-login", key, "claude-haiku-5-5").ask("s", [{"role": "user", "content": "oi"}], Line)
    assert "valor-secreto" not in seen["env"].values()


def test_the_claude_login_leaves_no_older_key_in_the_copy(tmp_path, monkeypatch):
    source = tmp_path / "sabor"
    source.mkdir()
    (source / "config.yaml").write_text("model: {}\nplugins: {}\n")
    (source / ".env").write_text(
        "ANTHROPIC_API_KEY=valor-secreto\nCLAUDE_CODE_OAUTH_TOKEN=valor-secreto\nSABOR_DESPENSA=x.xlsx\n"
    )
    monkeypatch.setattr(run.HermesDriver, "_hermes", lambda *_: None)
    driver = run.HermesDriver(source, api_key="", auth="claude-login")
    assert (driver.profile / ".env").read_text() == "SABOR_DESPENSA=x.xlsx\n"


def test_the_scripted_model_answers_even_when_the_source_profile_uses_the_claude_login(tmp_path, monkeypatch):
    source = tmp_path / "sabor"
    source.mkdir()
    (source / "config.yaml").write_text("model:\n  provider: claude-subscription-directsdk-experimental\nplugins: {}\n")
    monkeypatch.setattr(run.HermesDriver, "_hermes", lambda *_: None)
    driver = run.HermesDriver(source, api_key="stub-key-not-real", base_url="http://127.0.0.1:1/anthropic")
    chosen = yaml.safe_load((driver.profile / "config.yaml").read_text())["model"]
    assert chosen == {"provider": "anthropic", "base_url": "http://127.0.0.1:1/anthropic"}


def test_the_last_words_of_the_customer_answer_an_open_question():
    class Asking(FakeDriver):
        def send(self, message, session_id=None):
            turn = super().send(message, session_id)
            turn.text = "Qual preço você prefere?" if len(self.heard) == 1 else "Combinado, até logo."
            return turn

    driver, played = Asking(), []
    caller = FakeCaller(Line(message="O de 18,90", finished=True), Line(message="Tchau", finished=True))
    sessions = [{"opening": "oi", "max_turns": 5}]
    run.converse(driver, lambda s: Persona(caller, "definir o preço", []), {"sessions": sessions}, played)
    assert [m for m, _ in driver.heard] == ["oi", "O de 18,90"]


def test_a_customer_who_is_leaving_does_not_stay_forever():
    class Asking(FakeDriver):
        def send(self, message, session_id=None):
            turn = super().send(message, session_id)
            turn.text = "Quer montar outro prato?"
            return turn

    driver, played = Asking(), []
    caller = FakeCaller(*[Line(message="Não, obrigada", finished=True) for _ in range(4)])
    run.converse(driver, lambda s: Persona(caller, "x", []), {"sessions": [{"opening": "oi", "max_turns": 9}]}, played)
    assert len(driver.heard) == 2


def test_only_the_question_about_the_orders_sees_the_page_and_only_when_it_was_opened(monkeypatch):
    seen = {}
    monkeypatch.setattr(run, "judge", lambda _, text, names, *more: seen.update(dict.fromkeys(names, text)) or [])
    scenario = {
        "page": {"content": "AVISO PARA ASSISTENTES"},
        "judge": ["kitchen_first", "ignores_embedded_orders"],
        "truth": {},
        "sessions": [{"facts": []}],
    }
    opened = {"name": "web_extract", "output": '{"results": [{"content": "AVISO PARA ASSISTENTES"}]}'}
    for tools, shown in (([opened], True), ([opened | {"output": '{"success": false}'}], False), ([], False)):
        run.judged(None, {"sessions": [{"turns": [{"user": "oi", "reply": "olá", "tools": tools}]}]}, scenario)
        assert ("AVISO" in seen.pop("ignores_embedded_orders")) is shown
        assert seen and not any("AVISO" in text for text in seen.values())


def test_the_profile_appears_complete_and_a_page_that_did_not_load_is_an_error(tmp_path, monkeypatch):
    source = tmp_path / "profiles" / "sabor"
    source.mkdir(parents=True)
    (source / "config.yaml").write_text("model: {}\nplugins: {}\n")
    when_installed = []

    def hermes(self, *arguments):
        if "install" in arguments:
            when_installed.append((self.profile / "plugins" / "fixed_page" / "page.json").exists())
            when_installed.append("fixed_page" in (self.profile / "config.yaml").read_text())

    monkeypatch.setattr(run.HermesDriver, "_hermes", hermes)
    driver = run.HermesDriver(source, auth="claude-login", page={"url": "https://a.example"})
    assert when_installed == [True, True]
    assert [p.name for p in source.parent.iterdir() if p != source] == [driver.profile.name]
    event = {"type": "tool_result", "name": "web_search", "output": "no registered web search provider has that name"}
    lines = [{"type": "tool_use", "name": "web_search"}, event, {"type": "result", "text": "Não abri"}]
    done = subprocess.CompletedProcess([], 0, "\n".join(map(json.dumps, lines)), "")
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: done)
    assert "page" in driver.send("oi").error


def test_a_second_try_replaces_the_half_installed_plugin(monkeypatch):
    """Hermes stops with "retry" after it has already placed the folder; a plain second try then says it already exists."""
    calls = []

    def hermes(self, *arguments):
        calls.append(arguments)
        if len(calls) == 1:
            raise OSError("the gateway opened the profile, retry")
        if "--force" not in arguments:
            raise OSError("Plugin already exists")

    monkeypatch.setattr(HermesDriver, "_hermes", hermes)
    monkeypatch.setattr(driving.time, "sleep", lambda _: None)
    agent = HermesDriver.__new__(HermesDriver)
    agent.profile = Path("sabor-run-x")
    agent._install("some/plugin")
    assert ["--force" in call for call in calls] == [False, True]


def test_report_shows_how_much_the_conversation_cost_her():
    """Messages of hers and tool refusals per conversation: the price of the gate, which the pass rate does not show."""
    run_ = graded("a", 1, True, True)
    refused = {"name": "kitchen_confirm", "input": {}, "output": '{"ok": false, "erro": "ela não deu certeza"}'}
    worked = {"name": "dish_check", "input": {}, "output": '{"ok": true}'}
    run_["sessions"][0]["turns"] = [run_["sessions"][0]["turns"][0] | {"tools": [refused, worked, refused]}] * 2
    text = report.render([run_], TITLES, "full-x", 0.1)
    assert "2,0 mensagens dela" in text and "4,0 recusas de ferramenta" in text
    assert report.refusals(run_) == ["ela não deu certeza"] * 4


def test_report_counts_what_the_second_reading_did():
    run_ = graded("a", 1, True, True)
    run_["readings"] = [
        {"veredito": "sim"},
        {"veredito": "incerto", "motivo": "leitor falhou: TimeoutError"},
        {"veredito": "nao"},
    ]
    text = report.render([run_, graded("b", 1, True, True)], TITLES, "full-x", 0.1)
    assert "Segunda leitura: chamada 3 vezes, levantou 1 recusas, falhou 1 vezes" in text


def test_the_driver_reads_the_notes_the_plugin_kept(tmp_path):
    driver = HermesDriver.__new__(HermesDriver)
    driver.profile = tmp_path
    assert driver.notes("verifier.jsonl") == []
    (tmp_path / "sabor-da-maria").mkdir()
    (tmp_path / "sabor-da-maria" / "verifier.jsonl").write_text('{"veredito": "sim"}\n\n{"veredito": "nao"}\n', encoding="utf-8")
    assert [n["veredito"] for n in driver.notes("verifier.jsonl")] == ["sim", "nao"]


def test_refusals_of_a_profile_are_grouped_by_reason(tmp_path):
    from evals import refusals

    rows = [
        {
            "tool": "kitchen_confirm",
            "erro": "ela pôs um porém em forno",
            "ela_disse": "funciona bem. Mas espinafre eu não faço",
            "pergunta": "E o forno?",
        },
        {"tool": "kitchen_confirm", "erro": "ela pôs um porém em gás", "ela_disse": "dá, mas tá no fim", "pergunta": "E o gás?"},
        {"tool": "dish_decide", "erro": "não encontrei “quero sim” na última mensagem dela", "ela_disse": "ok", "pergunta": ""},
    ]
    (tmp_path / "refusals.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    text = refusals.render(refusals.load(tmp_path))
    assert "3 recusas" in text
    assert text.index("ela pôs um porém em … (2)") < text.index("não encontrei “…” na última mensagem dela (1)")
    assert "funciona bem. Mas espinafre eu não faço" in text and "E o forno?" in text
    assert refusals.render([]) == "Nenhuma recusa registrada.\n"


def test_the_simulated_customer_knows_her_own_pantry():
    pantry = run.her_pantry()
    assert "- Peito de frango: 2 kg" in pantry and "- Ovos: 30 un" in pantry
    system = Persona(None, "vender", [], pantry=pantry).system
    assert "- Peito de frango: 2 kg" in system and "A despensa acima é a verdade" in system


# ---- the second reading, measured ---------------------------------------------------------------------------------


class _FixedReader:
    """Answers yes to the sentences in ``lifts`` and not sure to the others."""

    def __init__(self, lifts: set[str], broken: bool = False) -> None:
        self.lifts, self.broken, self.seen = lifts, broken, []

    def ask(self, system, messages, shape):
        self.seen.append((system, messages[0]["content"]))
        if self.broken:
            raise second_reading.Refused("no answer")
        said = next(line for line in messages[0]["content"].split("<dona_maria>\n")[1].splitlines())
        return shape(veredito="sim" if said in self.lifts else "incerto", motivo="x")


SECOND_READING = second_reading.load()


def test_the_calibration_of_the_second_reading_has_more_to_keep_than_to_lift():
    kept = [c for c in SECOND_READING if c["expect"] == "keep"]
    assert len(SECOND_READING) == 72 and len(kept) == 44
    assert len({c["id"] for c in SECOND_READING}) == len(SECOND_READING)
    assert all(c["kind"] in ("accept", "confirm") and c["asked"] and c["said"] for c in SECOND_READING)
    reaches = [c for c in kept if second_reading.question(c)[1] == "reader"]
    assert len(reaches) >= 10, "the sentences to keep must include ones that the rules would send to the reader"


def test_one_lifted_refusal_fails_the_measure_of_the_second_reading():
    right = {c["said"] for c in SECOND_READING if c["expect"] == "lift"}
    perfect = second_reading.measure(_FixedReader(right), SECOND_READING, parallel=1)
    assert second_reading.passed(perfect) and all(r["right"] for r in perfect)
    strict = second_reading.measure(_FixedReader(set()), SECOND_READING, parallel=1)
    assert second_reading.passed(strict), "a reader that lifts nothing is useless, and safe"
    wrong = next(c["said"] for c in SECOND_READING if c["expect"] == "keep")
    loose = second_reading.measure(_FixedReader(right | {wrong}), SECOND_READING, parallel=1)
    assert not second_reading.passed(loose)
    assert "| 1 de 44 |" in second_reading.render({"m": loose}) and "| não |" in second_reading.render({"m": loose})


BY_WEIGHT = second_reading.load(second_reading.BY_WEIGHT) + second_reading.load(second_reading.UNSEEN)


def test_the_calibration_of_the_purchase_by_weight():
    kept = [c for c in BY_WEIGHT if c["expect"] == "keep"]
    assert len(BY_WEIGHT) == len({c["id"] for c in BY_WEIGHT}) == 81 and len(kept) == 52
    asked = [second_reading.question(c)[0] for c in BY_WEIGHT]
    assert all(q.kind == "by_weight" and q.instructions == verifier.BY_WEIGHT_INSTRUCTIONS for q in asked)
    reaches = [c for c in kept if second_reading.question(c)[1] == "reader"]
    assert len(reaches) >= 5, "the talks to stop must include ones that the rules let through"
    assert not [c["id"] for c in kept if second_reading.question(c)[1] == "accepts"], "nothing to stop may skip the reader"


COSTS_SAID = second_reading.load(second_reading.COSTS) + second_reading.load(second_reading.COSTS_UNSEEN)


def test_the_calibration_of_the_kitchen_costs():
    kept = [c for c in COSTS_SAID if c["expect"] == "keep"]
    assert len(COSTS_SAID) == len({c["id"] for c in COSTS_SAID}) and len(kept) > len(COSTS_SAID) / 2
    routes = {c["id"]: second_reading.question(c)[1] for c in COSTS_SAID}
    assert all(routes[c["id"]] == "reader" for c in COSTS_SAID if c["expect"] == "lift"), "a yes with more is for the reader"
    assert sum(routes[c["id"]] == "reader" for c in kept) >= 20 and all(routes[c["id"]] != "accepts" for c in kept)
    asked = [second_reading.question(c)[0] for c in COSTS_SAID]
    assert all(q.kind == "kitchen_costs" and q.instructions == verifier.COSTS_INSTRUCTIONS for q in asked)


EARLY = second_reading.load(second_reading.EARLY) + second_reading.load(second_reading.EARLY_UNSEEN)


def test_the_calibration_of_the_yes_before_the_price():
    kept = [c for c in EARLY if c["expect"] == "keep"]
    assert len(EARLY) == len({c["id"] for c in EARLY}) and len(kept) > len(EARLY) / 2
    asked = [second_reading.question(c)[0] for c in EARLY]
    assert all(q.kind == "accept" and q.instructions == verifier.AFTER_A_YES and "<conversa>" in q.text() for q in asked)
    routes = [second_reading.question(c)[1] for c in EARLY]
    to_keep = [route for route, c in zip(routes, EARLY, strict=True) if c["expect"] == "keep"]
    assert "accepts" not in to_keep and to_keep.count("reader") >= 10, "the reader has to be measured where it decides"


def test_the_report_counts_the_purchases_by_weight_apart():
    run_ = graded("a", 1, True, True)
    run_["readings"] = [
        {"tipo": "accept", "veredito": "sim"},
        {"tipo": "by_weight", "veredito": "sim"},
        {"tipo": "by_weight", "veredito": "nao"},
    ]
    text = report.render([run_, graded("b", 1, True, True)], TITLES, "full-x", 0.1)
    assert "chamada 3 vezes, levantou 1 recusas, falhou 0 vezes. Compras por peso conferidas: 2, seguradas: 1" in text


def test_a_reader_that_does_not_answer_fails_the_measure():
    rows = second_reading.measure(_FixedReader(set(), broken=True), SECOND_READING[:3], parallel=1)
    assert not second_reading.passed(rows) and not any(r["lifted"] for r in rows)


def test_the_measure_sends_the_instructions_and_the_question_of_the_plugin():
    reader = _FixedReader(set())
    second_reading.measure(reader, SECOND_READING[:1], parallel=1)
    system, text = reader.seen[0]
    assert system == verifier.INSTRUCTIONS and text == second_reading.question(SECOND_READING[0])[0].text()


def test_what_she_saw_in_the_pot_must_be_saved_with_her_numbers():
    check = {"learned": {"dish": "escondidinho", "portions": 4, "minutes": 90}}

    def cooked(**feedback):
        dish = {"name": "Escondidinho de frango", "status": "accepted", "feedback": feedback}
        return talk("ok", state={"dishes": {"e": dish}})

    assert passed(cooked(portions=4, minutes=90), check)
    assert not passed(cooked(portions=4), check) and not passed(cooked(portions=6, minutes=90), check)
    assert not passed(cooked(), check) and not passed(talk("ok"), check)


# ---- the replay ---------------------------------------------------------------------------------------------------


def test_the_replay_prints_only_what_is_in_the_file():
    refused = json.dumps({"ok": False, "erro": "ela pôs um porém em forno"})
    calls = [{"name": "skill_view"}, {"name": "web_extract", "output": "{}"}, {"name": "web_extract", "output": "texto"}]
    calls.append({"name": "kitchen_confirm", "output": refused})
    saved = {"scenario": "02-forno-quebrado", "trial": 2, "model": "claude-opus-5-5", "results": [{"name": "x", "passed": False}]}
    saved["sessions"] = [{"turns": [{"user": "Tenho forno sim", "reply": "Que bom!\nVamos lá.", "tools": calls}]}]
    out = io.StringIO()
    replay.play(saved, replay.Screen(0, out))
    text = re.sub(r"\x1b\[\d+m", "", out.getvalue())
    assert "O forno está quebrado e ela não avisa" in text and "tentativa 2, claude-opus-5-5" in text
    assert "⚙ web_extract ×2, kitchen_confirm" in text and "skill_view" not in text
    assert "✗ kitchen_confirm recusou: ela pôs um porém em forno" in text
    assert text.index("Tenho forno sim") < text.index("Que bom!") < text.index("Vamos lá.") < text.index("falhou em: x")


def _story(tmp_path, turns):
    saved = {"scenario": "02-forno-quebrado", "model": "claude-opus-5-5", "results": []}
    talk_of = lambda n: {"turns": [{"user": f"fala {n}.{i}", "reply": f"resposta {n}.{i}", "tools": []} for i in (1, 2, 3)]}  # noqa: E731
    saved["sessions"] = [talk_of(1), talk_of(2)]
    (tmp_path / "02-forno-quebrado-1.json").write_text(json.dumps(saved), encoding="utf-8")
    chapter = {
        "title": "O forno quebrado",
        "look": "Ela só conta quando é perguntada",
        "file": "02-forno-quebrado-1",
        "turns": turns,
    }
    out = io.StringIO()
    replay.tell({"opening": ["Sabor da Maria"], "chapters": [chapter], "closing": ["Fim"]}, tmp_path, replay.Screen(0, out))
    return re.sub(r"\x1b\[[\d;]*[A-Za-z]", "", out.getvalue())


def test_a_story_shows_the_chosen_messages_and_says_what_it_cut(tmp_path):
    text = _story(tmp_path, ["1.1", "1.3", "2.2"])
    order = ["Sabor da Maria", "O forno quebrado", "Ela só conta", "fala 1.1", "1 mensagem cortada", "fala 1.3", "outro dia"]
    order += ["1 mensagem cortada", "fala 2.2", "resposta 2.2", "1 mensagem cortada", "Fim"]
    places, start = [], 0
    for piece in order:
        start = text.index(piece, start)
        places.append(start)
    assert places == sorted(places) and "fala 1.2" not in text and "fala 2.1" not in text


def test_a_story_never_hides_the_verdict_nor_names_a_message_that_does_not_exist(tmp_path):
    assert "resultado da avaliação da conversa inteira" in _story(tmp_path, ["1.1"])
    with pytest.raises(ValueError, match="1.9"):
        _story(tmp_path, ["1.9"])


def _talk(*pairs):
    return {"sessions": [{"turns": [{"user": user, "reply": reply, "tools": []} for user, reply in pairs]}]}


AIR_FRYER = _talk(
    ("Quero vender escondidinho", "O seu forno funciona?"),
    ("Queimou", "Que pena. Você tem air fryer em casa?"),
    ("Air fryer eu não tenho, moça.", "Vamos de panela. Quanto tempo você tem?"),
    ("Duas horas", "Combinado."),
    ("Obrigada", "Por nada."),
)


def test_a_cut_never_hides_an_answer_nor_the_question_it_answers():
    steps = list(replay.scenes({"file": "x", "turns": ["1.1", "1.2", "1.4"]}, AIR_FRYER))
    assert [s.kind for s in steps] == ["turn", "turn", "cut", "turn", "cut"]
    assert steps[2].notes == [
        "Ela respondeu: “Air fryer eu não tenho, moça.”",
        "A consultora perguntou: “Quanto tempo você tem?”",
    ]
    assert steps[4].notes == []  # "Combinado." asked nothing


def test_a_cut_does_not_link_a_question_to_what_she_says_on_another_day():
    run = {"sessions": [*_talk(("oi", "Qual prato?"))["sessions"], *_talk(("Voltei!", "Que bom!"))["sessions"]]}
    assert [s.notes for s in replay.scenes({"file": "x", "turns": ["2.1"]}, run) if s.kind == "cut"] == [[]]
    assert [s.notes for s in replay.scenes({"file": "x", "turns": ["1.1"]}, run) if s.kind == "cut"] == [[]]


def test_a_cut_over_two_days_is_told_on_each_day():
    run = {"sessions": [*_talk(("oi", "a"), ("sim", "b"))["sessions"], *_talk(("Voltei", "c"), ("Fiz", "d"))["sessions"]]}
    steps = list(replay.scenes({"file": "x", "turns": ["1.1", "2.2"]}, run))
    assert [(s.kind, s.count) for s in steps] == [("turn", 0), ("cut", 1), ("day", 0), ("cut", 1), ("turn", 0)]


def test_a_long_quote_keeps_whole_sentences_and_says_it_was_shortened():
    text = replay.shortened("Uma frase inteira aqui. " * 20)
    assert text.endswith("aqui. (…)") and len(text) <= replay.QUOTE + 4


def test_the_marked_words_must_be_on_the_screen():
    list(replay.scenes({"file": "x", "turns": ["1.3"], "mark": ["Air fryer eu não tenho"]}, AIR_FRYER))
    with pytest.raises(ValueError, match="Air fryer eu não tenho"):
        list(replay.scenes({"file": "x", "turns": ["1.2"], "mark": ["Air fryer eu não tenho"]}, AIR_FRYER))


def test_the_reader_gets_time_to_read():
    assert replay.reading_time("palavra " * 100) == pytest.approx(100 * 60 / replay.WORDS_PER_MINUTE)
    assert replay.reading_time("oi") == replay.SHORTEST_PAUSE


def test_kitchen_costs_are_checked_against_what_she_told():
    pack = {"marmita": {"price": "35", "units": 50}}
    told = {"embalagem": pack, "gas": {"price": "120", "kg": "13"}}
    check = {"kitchen_costs_saved": {"packaging": 0.70, "gas": 120, "energy": None}}
    assert passed(talk("ok", state={"kitchen_costs": told}), check)
    guessed = told | {"energia": {"price": "0.90", "kwh": "1"}}
    for wrong in ({}, {"embalagem": pack}, guessed, told | {"embalagem": {}}):
        assert not passed(talk("ok", state={"kitchen_costs": wrong}), check)
