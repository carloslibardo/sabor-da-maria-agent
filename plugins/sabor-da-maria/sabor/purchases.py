"""What she already paid for.

A purchase is a fact of its own, and not a part of the dish: the dish may leave the menu, change or be cooked, and the money stays spent.
While nobody knows whether she bought something that left the list, it is a doubt: it is asked about until she says yes or no.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from . import proof
from .ledger import Line, Offer, Plan
from .store import now
from .text import CENT, brl, qty

PAID, DOUBT, COUNT = "purchases", "maybe_bought", "purchase_count"
OPEN = "to_confirm"  # questions about a purchase that she has not answered
LIGHT = Decimal("0.15")  # a package may weigh this much less than planned and still be the one of the list

# ------------------------------------------------------------------- the rows


def row(item: str, offer: dict, packs: int, quantity: Decimal, total: Decimal, **more: object) -> dict:
    """One purchase, at the price of that day. ``quantity`` is what came home, and ``total`` what she paid."""
    return {**offer, "item": item, "packs": packs, "quantity": str(quantity), "total": str(total), "at": now(), **more}


def of_offer(item: str, offer: dict, packs: int, **more: object) -> dict:
    pack, price = Decimal(offer["pack"]), Decimal(offer["price"])
    return row(item, offer, packs, packs * pack, packs * price, **more)


def weighed(item: str, offer: dict, quantity: Decimal, total: Decimal | None = None, **more: object) -> dict:
    """Something sold by weight. Without what she paid, it costs what she told for a kilo."""
    if total is None:
        total = (quantity / Decimal(offer["pack"]) * Decimal(offer["price"])).quantize(CENT, ROUND_HALF_UP)
    return row(item, offer, 1, quantity, total, **more)


def on_the_list(plans: Iterable[Plan], offers: dict) -> dict[str, dict]:
    """What the accepted dishes still have to buy, one row for each item."""
    found: dict[str, dict] = {}
    for line in (line for plan in plans for line in plan.lines if line.packs):
        item, same = line.need.key, found.get(line.need.key)
        packs, quantity, total = line.packs, line.bought, line.purchase_total
        if same:
            packs, quantity = packs + same["packs"], quantity + Decimal(same["quantity"])
            total += Decimal(same["total"])
        found[item] = row(item, offers[item], packs, quantity, total)
    return found


def off_the_list(before: dict[str, dict], after: dict[str, dict]) -> list[dict]:
    """What left the list. She may have bought it already, so it cannot leave the account in silence."""
    found = []
    for item, was in before.items():
        left = after.get(item, {"packs": 0, "quantity": 0, "total": 0})
        money, quantity = (Decimal(was[k]) - Decimal(left[k]) for k in ("total", "quantity"))
        if money > 0 and quantity > 0:
            found.append(row(item, was, max(1, was["packs"] - left["packs"]), quantity, money))
    return found


def paid_instead(old: list[dict], total: Decimal) -> dict:
    """The same things with the money she really paid, which is also what each gram of them costs."""
    first, quantity = old[0], sum(Decimal(r["quantity"]) for r in old)
    packs = sum(r["packs"] for r in old)
    return {**first, "packs": packs, "quantity": str(quantity), "total": str(total), "pack": str(quantity), "price": str(total)}


def source(heard: proof.Heard) -> list:
    """The message that a purchase came from. The text is there because a long conversation is summarised, and the positions change."""
    return [heard.session, heard.index, heard.message]


def add(state: dict, new: dict, counted_with_it: bool = False) -> None:
    """Keep the purchase. The stock she had counted before it grows by what came home, unless that count already had it."""
    state[COUNT] = state.get(COUNT, 0) + 1
    on_count = not counted_with_it and _move_counts(state, new["item"], Decimal(new["quantity"]))
    state.setdefault(PAID, []).append({**new, "on_count": on_count, "id": f"i{state[COUNT]}"})


def replace(state: dict, old: list[dict], new: list[dict], heard: proof.Heard) -> None:
    """She told it better: ``new`` takes the place of ``old``, and the stock is not touched twice."""
    count = state["pantry_updates"].get(new[0]["item"], {}) if new else {}
    in_count = "stock" in count and (
        count.get("from") == source(heard)
        or any(not r.get("on_count") for r in old)
        or any(r.get("in_count") for r in new)
        or any(r.get("in_count") and not r["total"] for r in doubts(state, new[0]["item"]))
    )
    for one in old:
        drop(state, one)
    for one in new:
        fields = {k: v for k, v in one.items() if k not in ("in_count", "extra", "doubt")}
        add(state, {**fields, "told": True, "from": source(heard)}, in_count)


def _move_counts(state: dict, item: str, quantity: Decimal) -> bool:
    update = state["pantry_updates"].get(item, {})
    if update.get("stock") is None:
        return False
    update["stock"] = str(max(Decimal(update["stock"]) + quantity, Decimal(0)))
    update["before"] = [[after, str(max(Decimal(stock) + quantity, Decimal(0)))] for after, stock in update.get("before", [])]
    return True


def counted(state: dict, item: str) -> None:
    """She has just counted this item, so the number has every purchase in it already, also the ones in doubt."""
    for one in of_item(state, item):
        one["on_count"] = False
    for one in doubts(state, item):
        one["in_count"] = True


def adopt(state: dict) -> None:
    """Older files keep some purchases inside the dish, with only the price and the packages. From here on they are like the others."""
    for run in [*(d for d in state["dishes"].values() if d["status"] == "accepted"), *state.get("spent", [])]:
        for item, saved in run.pop("bought", {}).items():
            for old in [saved] if isinstance(saved, dict) else saved:
                packs = Decimal(old["packs"])
                total = (packs * Decimal(old["price"])).quantize(CENT, ROUND_HALF_UP)
                shown = int(packs) if packs == packs.to_integral_value() else 1
                used = {"cooked": True} if "cooked" in run else {}
                new = row(item, old, shown, packs * Decimal(old["pack"]), total, told=False, **used)
                add(state, new, counted_with_it=True)


def of_item(state: dict, item: str) -> list[dict]:
    return [r for r in state.get(PAID, []) if r["item"] == item]


def open_rows(state: dict, item: str) -> list[dict]:
    """Purchases of an item that no cooked dish has used yet."""
    return [r for r in of_item(state, item) if not r.get("cooked")]


def told(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r.get("told")]


def guessed(rows: list[dict]) -> list[dict]:
    """The agent took them as made, and she has not confirmed them."""
    return [r for r in rows if not r.get("told")]


def confirm(rows: list[dict], heard: proof.Heard) -> None:
    """She says that they happened."""
    for one in guessed(rows):
        one.update(told=True, **{"from": source(heard)})


def forget(state: dict, rows: list[dict]) -> None:
    """Purchases that did not happen give the money back."""
    for one in rows:
        drop(state, one)


def drop(state: dict, one: dict) -> None:
    state[PAID].remove(one)
    if one.get("on_count"):
        _move_counts(state, one["item"], -Decimal(one["quantity"]))


def used_in(state: dict, items: Collection[str]) -> None:
    """The dish was cooked with them. From now on, another package is another purchase."""
    for one in state.get(PAID, []):
        if one["item"] in items:
            one["cooked"] = True


def packages(rise: Decimal, pack: Decimal) -> int:
    """How many closed packages explain that much more at home, when each may weigh a little less."""
    return max(1, int((rise / pack - LIGHT).to_integral_value(ROUND_CEILING)))


# ------------------------------------------------------------------- the questions without an answer


def waiting(state: dict) -> dict[str, dict]:
    """What she told and is not in the account yet, by item, with the question that she still has to answer."""
    return state.get(OPEN, {})


def wait(state: dict, item: str, question: dict) -> None:
    """Keep the question. One without its own money keeps the money that was already waiting."""
    held = waiting(state).get(item, {}).get("money", "0")
    state.setdefault(OPEN, {})[item] = {**question, "money": question["money"] or held}


def answered(state: dict, item: str) -> None:
    waiting(state).pop(item, None)


def held(state: dict) -> Decimal:
    """Money that she may have spent, by the questions that are open."""
    return sum((Decimal(q["money"]) for q in waiting(state).values()), Decimal(0))


# ------------------------------------------------------------------- the doubts


def doubt(state: dict, rows: list[dict]) -> None:
    state.setdefault(DOUBT, []).extend({**r, "doubt": True} for r in rows)


def doubts(state: dict, item: str = "") -> list[dict]:
    return [r for r in state.get(DOUBT, []) if not item or r["item"] == item]


def settled(state: dict, item: str, unpriced_only: bool = False) -> None:
    if DOUBT in state:
        state[DOUBT] = [r for r in state[DOUBT] if r["item"] != item or (unpriced_only and r["total"])]


def covered(open_ones: list[dict], lines: list[Line]) -> list[dict]:
    """Doubts that this dish answers: it buys the same thing, for no less money, so the amount is in the account again."""
    buys: dict[str, Decimal] = {}
    for line in lines:
        buys[line.need.key] = buys.get(line.need.key, Decimal(0)) + line.purchase_total
    found = []
    for one in open_ones:
        if one["total"] and buys.get(one["item"], Decimal(0)) >= Decimal(one["total"]):
            buys[one["item"]] -= Decimal(one["total"])
            found.append(one)
    return found


def at_risk(open_ones: list[dict]) -> Decimal:
    return sum((Decimal(r["total"]) for r in open_ones if r["total"]), Decimal(0))


def question(state: dict, planned: Collection[str], item: str = "") -> str:
    """One question for what is still open. What she bought without a known price is asked first, because its yes is already known."""
    open_ones = doubts(state, item)
    if unpriced := [r["name"] for r in open_ones if not r["total"]]:
        return f"Quanto você pagou em {unpriced[0]}, e em que tamanho?"
    plain = []
    for rows in _merged(open_ones):
        key = rows[0]["item"]
        if key in planned:
            return how_many(state, rows[0])
        if told(of_item(state, key)):
            return f"Além do que você já tinha me contado, você comprou mais {_shown(rows)}?"
        plain.append(rows)
    return f"Você já comprou {'tudo isto: ' if len(plain) > 1 else ''}{'; '.join(_shown(rows) for rows in plain)}?"


def how_many(state: dict, offer: dict) -> str:
    """For when a yes would not say how much money left."""
    known = told(of_item(state, offer["item"]))
    besides, already = ("Além do que você já tinha me contado, ", "") if known else ("", "já ")
    if offer.get("by_weight"):
        ask = f"{besides}quanto de {offer['name']} você {already}comprou, no peso, e quanto pagou?"
    else:
        ask = f"{besides}quantas embalagens de {offer['name']} você {already}comprou?"
    return ask[0].upper() + ask[1:]


def alerts(state: dict, planned: Collection[str]) -> list[str]:
    found = []
    for rows in sorted(_merged(doubts(state)), key=lambda same: same[0]["item"]):
        name, ask = rows[0]["name"], question(state, planned, rows[0]["item"])
        if not all(r["total"] for r in rows):
            found.append(f"Ela comprou {name}, e falta saber quanto pagou. Pergunte: esse dinheiro sai dos R$ 80,00.")
        else:
            found.append(
                f"Falta saber se ela já comprou {_shown(rows)}. Pergunte “{ask}”: se comprou, esse dinheiro sai dos R$ 80,00."
            )
    return found


# ------------------------------------------------------------------- how they are shown


def shown(rows: Iterable[dict]) -> list[str]:
    return [_shown(same) for same in _merged(rows)]


def _merged(rows: Iterable[dict]) -> list[list[dict]]:
    found: dict[str, list[dict]] = {}
    for one in rows:
        found.setdefault(one["item"], []).append(one)
    return list(found.values())


def _shown(rows: list[dict]) -> str:
    first, total = rows[0], sum(Decimal(r["total"] or 0) for r in rows)
    quantity = sum(Decimal(r["quantity"]) for r in rows)
    amount = (
        f"cerca de {qty(quantity, first['unit'])}" if first.get("by_weight") else f"{sum(r['packs'] for r in rows)} embalagem(ns)"
    )
    return f"{first['name']}: {amount}, {brl(total)}"


def as_offer(one: dict) -> Offer:
    return Offer(one["name"], Decimal(one["pack"]), one["unit"], Decimal(one["price"]), one["source"])
