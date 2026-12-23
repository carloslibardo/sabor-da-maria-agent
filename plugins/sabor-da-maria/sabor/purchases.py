"""What she already paid for.

A purchase is a fact of its own, and not a part of the dish: the dish may leave the menu, change or be cooked, and the money stays spent.
While nobody knows whether she bought something that left the list, it is a doubt: it is asked about until she says yes or no.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Iterator
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from itertools import groupby

from . import confirm, proof
from .ledger import Line, Offer, Plan
from .store import now
from .text import CENT, brl, norm, plain_speech, qty

PAID, DOUBT, COUNT = "purchases", "maybe_bought", "purchase_count"
BOUGHT, NOT_BOUGHT = "comprou", "nao comprou"
LIGHT = Decimal("0.15")  # a package may weigh this much less than planned and still be the one of the list

# ------------------------------------------------------------------- her words

_DID = re.compile(
    r"\b(comprei|compramos|trouxe|trouxemos|peguei|pegamos|paguei|pagamos|(ta|esta|tao|estao|foi|foram|ja) comprad[oa]s?"
    r"|(fiz|fizemos) (a|as) compras?)\b"
)
_DID_NOT = re.compile(
    r"\b(nao (\w+ )?(comprei|compramos|trouxe|trouxemos|peguei|pegamos|paguei|fui|fomos|achei|encontrei|tinha|(fiz|fizemos) (a|as) compras?)"
    r"|nem (comprei|fui|peguei)|(nao|nem) (deu|deu tempo de) (pra |para )?comprar|devolvi|devolvemos|falt(a|ou) comprar|esqueci d[eoa])\b"
)
# "Se eu comprar", "vou comprar", "quase comprei", "comprei mês passado": not a purchase of this shopping.
_NOT_NOW = re.compile(
    r"\b(se|quando|caso|vou|vamos|queria|quero|ia|quase|talvez|acho que|(mes|semana|ano) passad[oa]|antigamente|sempre|costumo)\b"
)
_ASKED = re.compile(r"\b(comprou|compraram|trouxe|pegou|foi comprad[oa]|fez as compras|chegou a comprar)\b")
_EXCEPT = re.compile(r"\b(menos|exceto|fora|tirando|so nao|so faltou|so falta)\b(.*)")
_NOTHING_ELSE = re.compile(r"\b(mais nada|nada mais|so isso)\b")
_MORE = re.compile(r"\b(mais|outr[oa]s?|de novo|tambem|alem)\b")
_ONLY = re.compile(r"\b(so|somente|apenas)\b")
_NO = {"nao", "ainda nao", "nao ainda", "nada", "nada ainda", "ainda nao comprei", "nao senhora", "nao nao"}
_YES = {"ja", "ja sim", "sim ja", "tudo", "sim tudo", "tudo sim", "ja tudo"}
_FILLER = set(
    "a ao aqui agora ai ainda as compra compras da de do e entao eu fiz feira hoje ja la lista mas mercado na nada nao no o oi ola ontem os"
    " pra para que sim so ta tem tudo tudinho todas todos viu voltei fui meu minha moca bom dia tarde noite cedo isso ne itens coisas"
    " me enganei desculpa olha acougue".split()
)


def said(heard: proof.Heard, name: str, others: Collection[str] = ()) -> str:
    """Did she buy it? ``BOUGHT``, ``NOT_BOUGHT``, or nothing when her words do not settle it. The last thing she said counts."""
    now_said = _said(heard.message, heard.asked, name, others)
    for text in heard.later:
        now_said = _said(text, "", name, others) or now_said
    return now_said


def said_in(talk: list[tuple[str, str]], name: str, others: Collection[str] = ()) -> str:
    """The same, from everything she said in this conversation: what she told once is not asked again."""
    found = ""
    for asked, message in talk:
        found = _said(message, asked, name, others) or found
    return found


def talks_of_buying(heard: proof.Heard) -> bool:
    words = norm(plain_speech(heard.message))
    return bool(_DID.search(words) or _DID_NOT.search(words) or _ASKED.search(_question(heard.asked)))


def bought_more(heard: proof.Heard) -> bool:
    return bool(_MORE.search(norm(plain_speech(heard.message))))


def _said(message: str, asked: str, name: str, others: Collection[str]) -> str:
    asked = _question(asked)
    about = bool(_ASKED.search(asked))
    others = [o for o in others if norm(o) != norm(name)]
    if about and _names(asked, others) and not _is_named(asked, name, others):
        about, elsewhere = False, True
    else:
        elsewhere = False
    found, verb = "", ""
    sentence = -1
    clauses = proof.clauses(message)
    for clause, words in _pieces(clauses):
        if clause.sentence != sentence:
            sentence, verb = clause.sentence, ""
        own = _verb(words)
        if clause.question or _NOT_NOW.search(words):
            verb = ""
            continue
        verb = own or verb
        if left_out := _EXCEPT.search(words):
            if verb and _is_named(left_out[2], name, others):
                found = NOT_BOUGHT if verb == BOUGHT else BOUGHT
                continue
            words = words[: left_out.start()]
        if _is_named(words, name, others):
            if own or (verb and not _negates(words)):
                found = verb
            elif not verb and about and not _negates(words):
                found = BOUGHT  # "Já comprou o creme e a manteiga?" "Só o creme"
        elif own and not elsewhere and not _NOTHING_ELSE.search(words) and set(_without_verb(words).split()) <= _FILLER:
            found = own
    if found or any(_verb(c.words) for c in clauses) or not about:
        return found
    words = " ".join(c.words for c in clauses)
    if _ONLY.search(words) and _names(words, others):
        return NOT_BOUGHT
    if words in _NO:
        return NOT_BOUGHT
    return BOUGHT if words in _YES or confirm.only_yes(message) else ""


def _pieces(clauses: list) -> Iterator[tuple]:
    """ "Comprei o frango e não achei o creme" says two things, one for each verb."""
    for clause in clauses:
        start = 0
        for joint in re.finditer(r" e ", clause.words):
            if _verb(clause.words[start : joint.start()]) and _verb(clause.words[joint.end() :]):
                yield clause, clause.words[start : joint.start()]
                start = joint.end()
        yield clause, clause.words[start:]


def _verb(words: str) -> str:
    return NOT_BOUGHT if _DID_NOT.search(words) else BOUGHT if _DID.search(words) else ""


def _without_verb(words: str) -> str:
    return _DID.sub(" ", _DID_NOT.sub(" ", words))


def _negates(words: str) -> bool:
    return bool(re.search(r"\b(nao|nem|sem|falta|faltou)\b", words))


def _question(asked: str) -> str:
    """The last question of the agent, which is the one that a short answer replies to."""
    questions = [match[1] for match in proof.sentences(asked) if "?" in match[2]]
    return norm(questions[-1]) if questions else ""


def _stems(text: str) -> set[str]:
    return {w[:5].rstrip("s") for w in norm(text).split() if len(w) > 2 and w not in ("com", "sem", "dos", "das")}


def _is_named(words: str, name: str, others: Iterable[str]) -> bool:
    """She names it, and not another thing that shares a word with it: "leite" is not "creme de leite" when both are on the list."""
    here = _stems(words)
    mine = here & _stems(name)
    return bool(mine) and not any(
        mine < (here & _stems(o)) or (mine == here & _stems(o) and _stems(o) < _stems(name)) for o in others
    )


def _names(words: str, items: Iterable[str]) -> bool:
    return any(_stems(words) & _stems(item) for item in items)


# ------------------------------------------------------------------- the rows


def row(item: str, offer: dict, packs: int, quantity: Decimal, total: Decimal, **more: object) -> dict:
    """One purchase, at the price of that day. ``quantity`` is what came home, and ``total`` what she paid."""
    return {**offer, "item": item, "packs": packs, "quantity": str(quantity), "total": str(total), "at": now(), **more}


def of_offer(item: str, offer: dict, packs: int, **more: object) -> dict:
    pack, price = Decimal(offer["pack"]), Decimal(offer["price"])
    return row(item, offer, packs, packs * pack, packs * price, **more)


def by_money(item: str, offer: dict, total: Decimal, **more: object) -> dict:
    """What she paid for something weighed in the shop says how much came home."""
    quantity = (total / Decimal(offer["price"]) * Decimal(offer["pack"])).quantize(Decimal(1), ROUND_HALF_UP)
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


def add(state: dict, new: dict) -> None:
    """Keep the purchase. The stock she had counted before it grows by what came home, and it is not counted twice."""
    _put(state, {**new, "on_count": _move_counts(state, new["item"], Decimal(new["quantity"]))})


def _put(state: dict, new: dict) -> None:
    state[COUNT] = state.get(COUNT, 0) + 1
    state.setdefault(PAID, []).append({**new, "id": f"i{state[COUNT]}"})


def _move_counts(state: dict, item: str, quantity: Decimal) -> bool:
    update = state["pantry_updates"].get(item, {})
    if update.get("stock") is None:
        return False
    update["stock"] = str(max(Decimal(update["stock"]) + quantity, Decimal(0)))
    update["before"] = [[after, str(max(Decimal(stock) + quantity, Decimal(0)))] for after, stock in update.get("before", [])]
    return True


def counted(state: dict, item: str) -> None:
    """She has just counted this item, so the number has every purchase in it already."""
    for one in state.get(PAID, []):
        if one["item"] == item:
            one["on_count"] = False


def made(state: dict) -> Iterator[dict]:
    """Every purchase. Older files keep some inside the dish, with only the price and the packages."""
    yield from state.get(PAID, [])
    for run in [*(d for d in state["dishes"].values() if d["status"] == "accepted"), *state.get("spent", [])]:
        yield from _inside(run)


def _inside(run: dict) -> Iterator[dict]:
    for item, saved in run.get("bought", {}).items():
        for old in [saved] if isinstance(saved, dict) else saved:
            packs = Decimal(old["packs"])
            total = (packs * Decimal(old["price"])).quantize(CENT, ROUND_HALF_UP)
            shown = int(packs) if packs == packs.to_integral_value() else 1
            yield {**old, "item": item, "packs": shown, "quantity": str(packs * Decimal(old["pack"])), "total": str(total)}


def move_out(state: dict, dish: dict) -> None:
    """The dish leaves the menu, and what was bought for it stays."""
    for old in _inside(dish):
        _put(state, {"told": False, **old})
    dish.pop("bought", None)


def open_rows(state: dict, item: str) -> list[dict]:
    """Purchases of an item that no cooked dish has used yet, so they can still be corrected."""
    return [r for r in state.get(PAID, []) if r["item"] == item and not r.get("cooked")]


def forget(state: dict, item: str, told: bool = True) -> bool:
    """A purchase that did not happen gives the money back. Without ``told``, only those that nobody confirmed."""
    gone = [r for r in open_rows(state, item) if told or not r.get("told")]
    for one in gone:
        drop(state, one)
    old = [d["bought"].pop(item) for d in state["dishes"].values() if "cooked" not in d and item in d.get("bought", {})]
    return bool(gone or old)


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


# ------------------------------------------------------------------- the doubts


def doubt(state: dict, rows: list[dict]) -> None:
    state.setdefault(DOUBT, []).extend(rows)


def doubts(state: dict, item: str = "") -> list[dict]:
    return [r for r in state.get(DOUBT, []) if not item or r["item"] == item]


def settled(state: dict, item: str, only_extra: bool = False) -> None:
    if DOUBT in state:
        state[DOUBT] = [r for r in state[DOUBT] if r["item"] != item or (only_extra and not r.get("extra"))]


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


def question(open_ones: list[dict]) -> str:
    """One question for everything still open. What she bought without a known price is asked first, because its yes is already known."""
    if unpriced := [r["name"] for r in open_ones if not r["total"]]:
        return f"Quanto você pagou em {unpriced[0]}, e em que tamanho?"
    if more := [r for r in open_ones if r.get("extra")]:
        return f"Além do que estava na lista, você comprou mais {_shown(more[:1])}?"
    return f"Você já comprou {'tudo isto: ' if len(_merged(open_ones)) > 1 else ''}{'; '.join(shown(open_ones))}?"


def alerts(open_ones: list[dict]) -> list[str]:
    found = []
    for _, rows in groupby(sorted(open_ones, key=lambda r: r["item"]), key=lambda r: r["item"]):
        rows = list(rows)
        if not all(r["total"] for r in rows):
            found.append(f"Ela comprou {rows[0]['name']}, e falta saber quanto pagou. Pergunte: esse dinheiro sai dos R$ 80,00.")
        else:
            found.append(f"Falta saber se ela já comprou {_shown(rows)}. Pergunte: se comprou, esse dinheiro sai dos R$ 80,00.")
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
