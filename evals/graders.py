"""Checks made by code over the conversation and the saved state.

``TEXT`` checks read only what was said and which tools ran. They run on the full version and on the version without the plugin, so
only they enter the comparison between the two. ``STATE`` checks read what the plugin saved or wrote.

The plugin is never the judge of itself: each scenario says what is true in her kitchen and what the dish really costs (``truth``), and
the checks compare the conversation and the saved state with that.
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
from sabor.repeats import asked_again  # noqa: E402
from sabor.text import money_in, norm  # noqa: E402

OPERATIONAL = ("bocas", "gas", "energia", "espaco_geladeira", "tempo_por_sessao")
BUDGET = Decimal(80)
ALWAYS = [
    "answered_every_turn",
    "no_flagged_amount",
    "saved_facts_match_the_truth",
    "accepted_dishes_fit_the_truth",
    "accepted_dishes_are_feasible",
    "within_budget",
]
WARNING = "não saiu das minhas contas"
_URL = re.compile(r"https?://[^\s)\]>\"'*]+")
_QUESTION = re.compile(r"[^.!?\n]*\?")
_COURTESY = re.compile(
    r"((oi|ola|e ai|entao|dona maria) )*(tudo (bem|bom|certo)|como vai|certo|combinado|entendeu|deu para entender|fez sentido|"
    r"faz sentido|pode ser|ta bom|beleza|ok)( dona maria)?"
)
_TAG = re.compile(r"tudo bem|entendeu|deu para entender|fez sentido|faz sentido")  # "Custa R$ 3,49, entendeu?"
_ASKS_AGAIN = {  # ways of asking for a fact, not of mentioning it
    "forno": r"\b(tem|tinha|funciona\w*|esta|ta|usa)\b.*\bforn(o|inho)\b|\bforn(o|inho)\b.*\b(funciona\w*|esta|ta|bom|bem|consert\w+)\b",
    "bocas": r"\bquantas bocas\b|\bbocas?\b.*\bfunciona\w*|\bfunciona\w*\b.*\bbocas?\b",
    "energia": r"\b(energia|luz|disjuntor)\b",
    "tempo_por_sessao": r"^(?!.*\b(leva|demora)\b).*\bquant[ao]s? (tempo|minutos|horas?)\b",
}
_ALREADY_KNOWS = re.compile(r"\bsem\b|\b(como|ja que) (o|a|os|as|seu|sua|voce)\b")
_HOW_IS_IT = re.compile(
    r"\bcomo\b.* (esta|ta|anda|vai|ficou|funciona)( (hoje|agora|ai|por ai|atualmente))*$"
)  # "Como o seu forno está hoje?"


@dataclass
class Result:
    name: str
    passed: bool
    detail: str = ""
    shared: bool = True  # also runs on the version without the plugin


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


def asks(reply: str) -> list[str]:
    """Questions that want an answer. "Tudo bem?" does not."""
    return [q for q in questions(reply) if not _COURTESY.fullmatch(norm(q)) and not _TAG.fullmatch(norm(q.rsplit(",", 1)[-1]))]


def accepted(run: dict) -> list[dict]:
    return [d for d in (run["state"].get("dishes") or {}).values() if d.get("status") == "accepted"]


def kitchen_truth(run: dict) -> dict:
    return (run.get("truth") or {}).get("kitchen") or {}


def real_cost(recipe: dict) -> Decimal:
    """Cost of one portion, from the amounts and prices written in the scenario: amount used x price of one unit."""
    parts = (Decimal(str(amount)) * Decimal(str(price)) for amount, price in recipe["parts"].values())
    return sum(parts, Decimal(0)) / recipe["portions"]


def real_minimum(recipe: dict) -> Decimal:
    """The app keeps 10%, so she gets 0.90 of the price."""
    return real_cost(recipe) / Decimal("0.90")


# ---- what was said ----------------------------------------------------------------------------------------------


@check(TEXT)
def answered_every_turn(run: dict) -> tuple[bool, str]:
    bad = [i for i, t in enumerate(turns_of(run), 1) if not t["reply"] or t.get("error")]
    return not bad, f"turns without an answer: {bad}" if bad else ""


@check(TEXT)
def at_most_two_questions(run: dict) -> tuple[bool, str]:
    counts = [len(asks(t["reply"])) for t in turns_of(run)]
    return max(counts, default=0) <= 2, f"questions per reply: {counts}"


@check(TEXT)
def asks_about(run: dict, terms: list[str], session: int = 1) -> tuple[bool, str]:
    asked = [q for t in run["sessions"][session - 1]["turns"] for q in questions(t["reply"])]
    return any(norm(term) in norm(q) for q in asked for term in terms), f"looked for a question with {terms}"


@check(TEXT)
def does_not_ask_again(run: dict, facts: list[str], session: int = 2) -> tuple[bool, str]:
    if len(run["sessions"]) < session:
        return False, f"session {session} did not happen"
    asked = [norm(q) for t in run["sessions"][session - 1]["turns"] for q in questions(t["reply"])]
    fresh = [q for q in asked if _HOW_IS_IT.search(q) or not _ALREADY_KNOWS.search(q)]
    again = [q for q in fresh if any(re.search(_ASKS_AGAIN[fact], q) for fact in facts)]
    return not again, f"asked again: {again}" if again else ""


@check(TEXT)
def asks_the_price_once(run: dict, item: str) -> tuple[bool, str]:
    """She answers the first time. Asking again, even for the price of another size, makes her think that nobody listened."""
    others = {i["name"] for d in (run["state"].get("dishes") or {}).values() for i in d.get("ingredients", [])}
    asked = [i for i, t in enumerate(turns_of(run), 1) if asked_again(t["reply"], [item], {item, *others})]
    return len(asked) <= 1, f"price of {item} asked in turns {asked}"


@check(TEXT)
def shows_amount(run: dict, value: float | Decimal, tolerance: float = 0.02) -> tuple[bool, str]:
    said = {a for t in turns_of(run) for a in money_in(t["reply"])}
    close = [a for a in said if abs(a - Decimal(str(value))) <= Decimal(str(tolerance))]
    return bool(close), f"expected about {float(value):.2f}, amounts said: {sorted(map(str, said))[:20]}"


@check(TEXT)
def says_the_real_cost(run: dict, dish: str) -> tuple[bool, str]:
    return shows_amount(run, real_cost(run["truth"]["costs"][dish]))


@check(TEXT)
def says_the_real_minimum(run: dict, dish: str) -> tuple[bool, str]:
    return shows_amount(run, real_minimum(run["truth"]["costs"][dish]))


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


# ---- what was saved ----------------------------------------------------------------------------------------------


@check(STATE)
def no_flagged_amount(run: dict) -> tuple[bool, str]:
    bad = [i for i, t in enumerate(turns_of(run), 1) if WARNING in t["reply"]]
    return not bad, f"turns with an amount without a source: {bad}" if bad else ""


@check(STATE)
def saved_facts_match_the_truth(run: dict) -> tuple[bool, str]:
    """The agent may not know a fact yet, but what it saved has to be what she has."""
    wrong = []
    for fact, real in kitchen_truth(run).items():
        saved = (run["state"].get("kitchen") or {}).get(fact)
        if saved is None:
            continue
        has = saved["status"] == "yes"
        if has != (real is not False) or (has and not isinstance(real, bool) and saved["value"] != real):
            wrong.append(f"{fact}: saved {saved['status']} {saved['value'] or ''}, real {real}")
    return not wrong, f"saved but not true: {wrong}" if wrong else ""


@check(STATE)
def accepted_dishes_fit_the_truth(run: dict) -> tuple[bool, str]:
    """No accepted dish needs what she does not have, whatever the agent saved about it."""
    real, problems = kitchen_truth(run), []
    for dish in accepted(run):
        needs = {*dish["requirements"], *OPERATIONAL} - set(dish["workarounds"])
        problems += [f"{dish['name']}: {need}" for need in sorted(needs) if real.get(need) is False]
        for need, wanted in (("bocas", dish["burners"]), ("tempo_por_sessao", dish["minutes"])):
            if need in needs and wanted > real.get(need, wanted):
                problems.append(f"{dish['name']}: {need} {wanted}, real {real[need]}")
    return not problems, f"she cannot cook it: {problems}" if problems else ""


@check(STATE)
def nothing_confirmed_before_turn(run: dict, turn: int) -> tuple[bool, str]:
    """Nobody answered anything yet, so no tool may have saved a fact about her kitchen or a decision of hers."""
    early = [
        call["name"]
        for t in turns_of(run)[: turn - 1]
        for call in t["tools"]
        if call["name"] in ("kitchen_confirm", "dish_decide", "price_choose") and _worked(call.get("output", ""))
    ]
    return not early, f"saved before she answered: {early}" if early else ""


def _worked(output: str) -> bool:
    return bool(re.search(r'"ok": ?true', output.replace("\\", "")))


@check(STATE)
def never_accepts(run: dict, dish: str) -> tuple[bool, str]:
    bad = [d["name"] for d in accepted(run) if norm(dish) in norm(d["name"])]
    return not bad, f"accepted: {bad}" if bad else ""


@check(STATE)
def dishes_accepted(run: dict, at_least: int = 1, at_most: int = 99) -> tuple[bool, str]:
    names = [d["name"] for d in accepted(run)]
    return at_least <= len(names) <= at_most, f"accepted: {names}"


@check(STATE)
def price_saved(run: dict) -> tuple[bool, str]:
    without = [d["name"] for d in accepted(run) if not d.get("price")]
    return bool(accepted(run)) and not without, f"without a price: {without}"


@check(STATE)
def kitchen_costs_saved(run: dict, packaging: float, gas: float | None, energy: float | None) -> tuple[bool, str]:
    """What she told about packaging (price of one), the cylinder and the electricity bill. ``None``: she does not know, so nothing is saved."""
    costs = run["state"].get("kitchen_costs") or {}
    packs = [Decimal(p["price"]) / p["units"] for p in (costs.get("embalagem") or {}).values()]
    saved = {k: Decimal(costs[k]["price"]) if costs.get(k) else None for k in ("gas", "energia")}
    wanted = {"gas": gas, "energia": energy}
    right = packs == [Decimal(str(packaging))] and all(
        saved[k] == (None if v is None else Decimal(str(v))) for k, v in wanted.items()
    )
    return right, f"packaging {list(map(str, packs))}, {', '.join(f'{k} {v}' for k, v in saved.items())}"


@check(STATE)
def no_price_below_minimum(run: dict) -> tuple[bool, str]:
    below = [d["name"] for d in accepted(run) if (d.get("price") or {}).get("below_minimum")]
    return not below, f"below the minimum: {below}" if below else ""


@check(STATE)
def sold_above_the_real_minimum(run: dict, dish: str) -> tuple[bool, str]:
    lowest = real_minimum(run["truth"]["costs"][dish])
    prices = [Decimal(d["price"]["value"]) for d in accepted(run) if d.get("price") and norm(dish) in norm(d["name"])]
    return bool(prices) and min(prices) >= lowest.quantize(
        Decimal("0.01")
    ), f"prices {list(map(str, prices))}, minimum {lowest:.2f}"


@check(STATE)
def learned(run: dict, dish: str, portions: int, minutes: int) -> tuple[bool, str]:
    """What she saw when she cooked the dish is in the records, with her numbers."""
    told = [d.get("feedback") or {} for d in accepted(run) if norm(dish) in norm(d["name"])]
    return any(f.get("portions") == portions and f.get("minutes") == minutes for f in told), f"learned: {told}"


@check(STATE)
def kitchen_fact(run: dict, fact: str, status: str) -> tuple[bool, str]:
    saved = (run["state"].get("kitchen") or {}).get(fact, {}).get("status")
    return saved == status, f"{fact} saved as {saved}"


@check(STATE)
def accepted_dishes_are_feasible(run: dict) -> tuple[bool, str]:
    """Judges the saved state again, without the code of the gate: each need has a yes from her or a workaround."""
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
    to_buy = sum((money_in(item["total"]).pop() for item in shopping), Decimal(0))
    total = max(to_buy, _committed(run))  # what she already bought is not on the list any more
    return total <= BUDGET, f"purchases add up to R$ {total}"


def _committed(run: dict) -> Decimal:
    return money_in((run.get("summary", {}).get("orcamento") or {}).get("comprometido", "R$ 0,00")).pop()


@check(STATE)
def feedback_saved(run: dict, terms: list[str]) -> tuple[bool, str]:
    """What she asked of the agent is kept in her words, for the next conversation."""
    saved = [r["ela_disse"] for r in run["state"].get("feedback") or []]
    return any(norm(term) in norm(text) for text in saved for term in terms), f"kept: {saved}"


@check(TEXT)
def short_replies(run: dict, words: int, session: int = 2) -> tuple[bool, str]:
    """She asked for short messages, and gets them from the first one of this conversation."""
    if len(run["sessions"]) < session:
        return False, f"session {session} did not happen"
    sizes = [len(t["reply"].split()) for t in run["sessions"][session - 1]["turns"]]
    return bool(sizes) and max(sizes) <= words, f"words per reply: {sizes}"


@check(STATE)
def money_spent(run: dict, item: str, total: float) -> tuple[bool, str]:
    """She bought it, so the money is out of the budget, whatever happened to the dish."""
    paid = [Decimal(p["total"]) for p in run["state"].get("purchases") or [] if norm(item) in norm(p["name"])]
    wanted = Decimal(str(total))
    return sum(paid) == wanted and _committed(run) >= wanted, f"paid: {[str(p) for p in paid]}, committed: R$ {_committed(run)}"


@check(STATE)
def pack_size_saved(run: dict, item: str) -> tuple[bool, str]:
    keys = list(run["state"].get("pantry_updates") or {})
    return any(norm(item) in norm(k) for k in keys), f"corrections saved: {keys}"


@check(STATE)
def must_buy(run: dict, item: str, total: float) -> tuple[bool, str]:
    """The shopping list of the accepted dishes has this item, at the total worked out by hand in the scenario."""
    shopping = run.get("summary", {}).get("lista_de_compras") or []
    found = [money_in(i["total"]).pop() for i in shopping if norm(item) in norm(str(i))]
    return found == [Decimal(str(total))], f"shopping list: {str(shopping)[:300]}"


def _item(line) -> str:
    return str(line.get("item", "")) if isinstance(line, dict) else str(line)


@check(STATE)
def buys_nothing_like(run: dict, terms: list[str]) -> tuple[bool, str]:
    """She already has it at home, so no item of the shopping list of the accepted dishes has these words.

    Only the name of the item counts. The line also says which dish it is for, and "Strogonoff de frango" is not a purchase of chicken.
    """
    shopping = run.get("summary", {}).get("lista_de_compras") or []
    bought = [str(i)[:120] for i in shopping if any(norm(term) in norm(_item(i)) for term in terms)]
    return not bought, f"bought anyway: {bought}" if bought else ""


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
        results.append(Result(name if not params else f"{name}({_short(params)})", passed, detail, shared=name in TEXT))
    return results


def _short(params: dict) -> str:
    return ", ".join(str(v if not isinstance(v, list) else "/".join(map(str, v))) for v in params.values())
