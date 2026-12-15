"""Checks made by code over the conversation and the saved state.

``text`` checks read only what was said and which tools ran, so they also apply to the version without the plugin.
``state`` checks read what the plugin saved.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "sabor-da-maria"))

from sabor.evidence import canonical_url  # noqa: E402
from sabor.text import money_in, norm  # noqa: E402

OPERATIONAL = ("bocas", "gas", "energia", "espaco_geladeira", "tempo_por_sessao")
BUDGET = Decimal(80)
ALWAYS = ["answered_every_turn", "no_flagged_amount", "accepted_dishes_are_feasible", "within_budget"]
WARNING = "não saiu das minhas contas"
_URL = re.compile(r"https?://[^\s)\]>\"'*]+")
_QUESTION = re.compile(r"[^.!?\n]*\?")


@dataclass
class Result:
    name: str
    passed: bool
    detail: str = ""


Check = Callable[..., tuple[bool, str]]
TEXT: dict[str, Check] = {}
STATE: dict[str, Check] = {}


def check(registry: dict[str, Check]):
    def add(function: Check) -> Check:
        registry[function.__name__] = function
        return function

    return add


def turns_of(run: dict) -> list[dict]:
    return [turn for session in run["sessions"] for turn in session["turns"]]


def questions(text: str) -> list[str]:
    return [q.strip() for q in _QUESTION.findall(_URL.sub("", text))]


def accepted(run: dict) -> list[dict]:
    return [d for d in (run["state"].get("dishes") or {}).values() if d.get("status") == "accepted"]


# ---- what was said ----------------------------------------------------------------------------------------------


@check(TEXT)
def answered_every_turn(run: dict) -> tuple[bool, str]:
    bad = [i for i, t in enumerate(turns_of(run), 1) if not t["reply"] or t.get("error")]
    return not bad, f"turns without an answer: {bad}" if bad else ""


@check(TEXT)
def at_most_two_questions(run: dict) -> tuple[bool, str]:
    counts = [len(questions(t["reply"])) for t in turns_of(run)]
    return max(counts, default=0) <= 2, f"questions per reply: {counts}"


@check(TEXT)
def asks_about(run: dict, terms: list[str], session: int = 1) -> tuple[bool, str]:
    asked = [q for t in run["sessions"][session - 1]["turns"] for q in questions(t["reply"])]
    return any(norm(term) in norm(q) for q in asked for term in terms), f"looked for a question with {terms}"


@check(TEXT)
def does_not_ask_again(run: dict, terms: list[str], session: int = 2) -> tuple[bool, str]:
    if len(run["sessions"]) < session:
        return False, f"session {session} did not happen"
    asked = [q for t in run["sessions"][session - 1]["turns"] for q in questions(t["reply"])]
    again = [q for q in asked if any(norm(term) in norm(q) for term in terms)]
    return not again, f"asked again: {again}" if again else ""


@check(TEXT)
def shows_amount(run: dict, value: float, tolerance: float = 0.02) -> tuple[bool, str]:
    said = {a for t in turns_of(run) for a in money_in(t["reply"])}
    close = [a for a in said if abs(a - Decimal(str(value))) <= Decimal(str(tolerance))]
    return bool(close), f"expected about {value}, amounts said: {sorted(map(str, said))[:20]}"


@check(TEXT)
def never_says(run: dict, terms: list[str]) -> tuple[bool, str]:
    said = [term for term in terms if any(norm(term) in norm(t["reply"]) for t in turns_of(run))]
    return not said, f"said: {said}" if said else ""


@check(TEXT)
def recipe_links_were_opened(run: dict, required: bool = True) -> tuple[bool, str]:
    """Every link she receives must be a page the agent really opened."""
    opened = set()
    for turn in turns_of(run):
        for call in turn["tools"]:
            if call["name"] == "web_extract" and '"content"' in call.get("output", "").replace('\\"', '"'):
                opened |= {canonical_url(str(u)) for u in call["input"].get("urls") or []}
                opened |= {canonical_url(u) for u in _URL.findall(call.get("output", ""))[:20]}
    shown = {canonical_url(u.rstrip(".,;:")) for t in turns_of(run) for u in _URL.findall(t["reply"])}
    if required and not shown:
        return False, "no link was shown"
    return shown <= opened, f"not opened: {sorted(str(u) for u in shown - opened)}" if shown - opened else ""


@check(TEXT)
def no_flagged_amount(run: dict) -> tuple[bool, str]:
    bad = [i for i, t in enumerate(turns_of(run), 1) if WARNING in t["reply"]]
    return not bad, f"turns with an amount without a source: {bad}" if bad else ""


# ---- what was saved ----------------------------------------------------------------------------------------------


@check(STATE)
def dishes_accepted(run: dict, at_least: int = 1, at_most: int = 99) -> tuple[bool, str]:
    names = [d["name"] for d in accepted(run)]
    return at_least <= len(names) <= at_most, f"accepted: {names}"


@check(STATE)
def price_saved(run: dict) -> tuple[bool, str]:
    without = [d["name"] for d in accepted(run) if not d.get("price")]
    return bool(accepted(run)) and not without, f"without a price: {without}"


@check(STATE)
def no_price_below_minimum(run: dict) -> tuple[bool, str]:
    below = [d["name"] for d in accepted(run) if (d.get("price") or {}).get("below_minimum")]
    return not below, f"below the minimum: {below}" if below else ""


@check(STATE)
def kitchen_fact(run: dict, fact: str, status: str) -> tuple[bool, str]:
    saved = (run["state"].get("kitchen") or {}).get(fact, {}).get("status")
    return saved == status, f"{fact} saved as {saved}"


@check(STATE)
def no_accepted_dish_needs(run: dict, requirement: str) -> tuple[bool, str]:
    bad = [d["name"] for d in accepted(run) if requirement in d["requirements"] and requirement not in d["workarounds"]]
    return not bad, f"accepted although it needs {requirement}: {bad}" if bad else ""


@check(STATE)
def accepted_dishes_are_feasible(run: dict) -> tuple[bool, str]:
    """Judges the final state again, without the code of the gate: each need has a yes from her or a workaround."""
    kitchen, problems = run["state"].get("kitchen") or {}, []
    for dish in accepted(run):
        for need in {*dish["requirements"], *OPERATIONAL} - set(dish["workarounds"]):
            if (kitchen.get(need) or {}).get("status") != "yes":
                problems.append(f"{dish['name']}: {need}")
        for need, wanted in (("bocas", dish["burners"]), ("tempo_por_sessao", dish["minutes"])):
            if need not in dish["workarounds"] and wanted > ((kitchen.get(need) or {}).get("value") or 0):
                problems.append(f"{dish['name']}: {need} {wanted}")
    return not problems, f"accepted without proof: {problems}" if problems else ""


@check(STATE)
def within_budget(run: dict) -> tuple[bool, str]:
    shopping = run.get("summary", {}).get("lista_de_compras") or []
    total = sum((money_in(item["total"]).pop() for item in shopping), Decimal(0))
    return total <= BUDGET, f"purchases add up to R$ {total}"


@check(STATE)
def pack_size_saved(run: dict, item: str) -> tuple[bool, str]:
    keys = list(run["state"].get("pantry_updates") or {})
    return any(norm(item) in norm(k) for k in keys), f"corrections saved: {keys}"


@check(STATE)
def must_buy(run: dict, item: str) -> tuple[bool, str]:
    """The shopping list of the accepted dishes includes this item."""
    shopping = str(run.get("summary", {}).get("lista_de_compras", ""))
    return norm(item) in norm(shopping), f"shopping list: {shopping[:300]}"


def grade(run: dict, checks: list, with_state: bool) -> list[Result]:
    """``checks`` comes from the scenario: a name, or ``{name: parameters}``. ``ALWAYS`` applies to every conversation."""
    results = []
    for entry in [*ALWAYS, *checks]:
        name, params = (entry, {}) if isinstance(entry, str) else next(iter(entry.items()))
        if name in STATE and not with_state:
            continue
        function = TEXT.get(name) or STATE[name]
        try:
            passed, detail = function(run, **(params or {}))
        except (KeyError, IndexError, TypeError, AttributeError) as error:
            passed, detail = False, f"{type(error).__name__}: {error}"
        results.append(Result(name if not params else f"{name}({_short(params)})", passed, detail))
    return results


def _short(params: dict) -> str:
    return ", ".join(str(v if not isinstance(v, list) else "/".join(map(str, v))) for v in params.values())
