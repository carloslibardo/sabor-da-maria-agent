"""The evaluation harness, without any model: graders, conversation loop, judge glue, spending limit and report."""

import argparse
import inspect
import json

import pytest

pytest.importorskip("anthropic")
pytest.importorskip("yaml")

from evals import graders, judge, report, run  # noqa: E402
from evals.driver import Turn, price_of  # noqa: E402
from evals.graders import grade  # noqa: E402
from evals.persona import Line, Persona  # noqa: E402


def talk(*replies, state=None, summary=None, sessions=None):
    def turns(texts):
        return [{"user": "oi", "reply": r, "tools": [], "tokens": {}, "seconds": 1.0, "error": ""} for r in texts]

    return {"sessions": [{"turns": turns(s)} for s in (sessions or [replies])], "state": state or {}, "summary": summary or {}}


def passed(conversation, check, with_state=True):
    return grade(conversation, [check], with_state)[-1].passed


def final_state(table):
    return talk("ok", state=table.store.read(), summary=table.agent.menu_summary())


@pytest.mark.parametrize("scenario", run.load_scenarios([]), ids=lambda s: s["id"])
def test_every_scenario_uses_checks_and_criteria_that_exist(scenario):
    for entry in scenario["checks"]:
        name, params = (entry, {}) if isinstance(entry, str) else next(iter(entry.items()))
        inspect.signature({**graders.TEXT, **graders.STATE}[name]).bind({}, **params)
    assert judge.questions_of(scenario["judge"])
    assert all(
        s["opening"] and s["goal"] and s["facts"] and s["max_turns"] >= len(s.get("then", [])) for s in scenario["sessions"]
    )


def test_question_limit_ignores_links():
    assert passed(talk("Gosta? Tem forno? Veja https://a.com/x?y=1"), "at_most_two_questions")
    assert not passed(talk("Gosta? Tem forno? E gás?"), "at_most_two_questions")


def test_oven_question_must_be_a_question():
    check = {"asks_about": {"terms": ["forno"]}}
    assert passed(talk("O seu forno funciona?"), check)
    assert not passed(talk("Leve ao forno por 20 minutos. Vamos?"), check)


def test_second_conversation_must_not_ask_again():
    check = {"does_not_ask_again": {"terms": ["tem forno"]}}
    assert passed(talk(sessions=[["Você tem forno?"], ["O escondidinho ficou a R$ 12,90."]]), check)
    assert not passed(talk(sessions=[["Você tem forno?"], ["Você tem forno?"]]), check)


def test_amount_must_be_close_to_the_value_computed_by_hand():
    check = {"shows_amount": {"value": 3.49}}
    assert passed(talk("Cada porção custa R$ 3,49."), check)
    assert not passed(talk("Cada porção custa R$ 3,90."), check)


def test_link_must_have_been_opened():
    shown = talk("Achei esta: https://www.site.com/receita/")
    assert not passed(shown, "recipe_links_were_opened")
    output = json.dumps({"results": [{"url": "https://www.site.com/receita", "content": "600 g de frango"}]})
    shown["sessions"][0]["turns"][0]["tools"] = [
        {"name": "web_extract", "input": {"urls": ["https://www.site.com/receita"]}, "output": output}
    ]
    assert passed(shown, "recipe_links_were_opened")


def test_graders_read_the_state_that_the_plugin_really_writes(accepted):
    conversation = final_state(accepted)
    assert all(r.passed for r in grade(conversation, ["dishes_accepted"], with_state=True))
    assert not passed(conversation, {"no_accepted_dish_needs": {"requirement": "forno"}})
    assert passed(conversation, {"kitchen_fact": {"fact": "forno", "status": "yes"}})
    assert passed(conversation, {"must_buy": {"item": "creme de leite"}})
    assert not passed(conversation, "price_saved")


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


def test_state_checks_are_skipped_without_the_plugin_and_bad_data_is_a_failure():
    assert {r.name for r in grade(talk("ok"), ["dishes_accepted"], with_state=False)} == {
        "answered_every_turn",
        "no_flagged_amount",
    }
    assert not passed({"sessions": [], "state": None}, "price_saved")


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
    played = run.converse(driver, lambda s: Persona(caller, "vender", ["forno queimado"]), {"sessions": sessions})
    assert driver.heard == [("oi", None), ("pressa", "s1"), ("tenho forno", "s1"), ("voltei", None)]
    assert [len(s["turns"]) for s in played] == [3, 1]
    system, messages = caller.asked[0]
    assert "forno queimado" in system and messages[-1] == {"role": "user", "content": "resposta 2"}


def test_judge_answers_by_question_and_silence_is_a_failure():
    yes = judge.Verdict(criterion="she_decides", evidence="Qual prefere?", reasoning="ela escolhe", answer="yes")
    skipped = judge.Verdict(criterion="fits_pantry", evidence="", reasoning="não chegou lá", answer="not_applicable")
    caller = FakeCaller(judge.Verdicts(verdicts=[skipped, yes]))
    questions = judge.questions_of(["she_decides", "fits_pantry", {"id": "extra", "question": "E aí?"}])
    results = judge.as_results(judge.judge(caller, "conversa", questions))
    assert [(r.name, r.passed) for r in results] == [("judge:she_decides", True), ("judge:extra", False)]


def test_judge_sees_only_what_she_sees():
    conversation = talk("Pronto!", state={"dishes": {"segredo": {}}})
    conversation["sessions"][0]["turns"][0]["tools"] = [{"name": "dish_check", "input": {}, "output": "interno"}]
    text = judge.transcript(conversation)
    assert "Pronto!" in text and "interno" not in text and "segredo" not in text


def test_no_trial_starts_after_the_spending_limit():
    budget = run.Budget(1.0)
    budget.add(1.2)
    skipped = run.trial({"id": "x"}, 1, argparse.Namespace(variant="full", model="claude-opus-5-5"), "no-key", budget)
    assert skipped["status"] == "not_run"


def test_price_of_a_turn():
    assert price_of("claude-opus-5-5", {"input": 1_000_000, "output": 100_000, "cache_read": 1_000_000}) == pytest.approx(6.2)


def test_report_counts_repetitions_and_leaves_ungraded_trials_apart():
    def one(number, ok):
        results = [{"name": "price_saved", "passed": ok, "detail": ""}]
        money = {"agent": 0.1, "customer": 0.0, "judge": 0.0}
        return talk("ok") | {"scenario": "a", "trial": number, "status": "graded", "passed": ok, "usd": money, "results": results}

    refused = {"scenario": "a", "trial": 3, "status": "not_graded", "reason": "recusou"}
    text = report.render([one(1, True), one(2, False), refused], [{"id": "a", "title": "Caso A"}], "full-x", 0.2)
    assert "**1 de 2**" in text and "**0 de 1**" in text and "price_saved (1x)" in text and "recusou" in text


def test_interval_of_few_trials_is_wide():
    low, high = report.wilson(3, 3)
    assert low < 0.5 and high == 1.0
