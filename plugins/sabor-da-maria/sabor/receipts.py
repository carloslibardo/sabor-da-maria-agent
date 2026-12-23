"""What a purchase she tells about changes in the account.

The rule behind every case: money that she confirmed only leaves the account when she corrects it herself, and one purchase is charged once.
When her words fit two accounts, nothing is saved and she is asked how many.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from . import agreement, proof, purchases, shopping_talk
from .checks import SaborError, positive, whole
from .text import CENT, brl, norm, qty
from .units import to_base

USUAL = Decimal("0.6"), Decimal("1.7")  # a price outside this part of the usual one is read back to her


@dataclass(frozen=True)
class Sale:
    """One item of what she told, with what the account knows about it."""

    item: str
    name: str
    offer: dict
    planned: dict | None  # what the shopping list still asks
    raw: dict  # packs, amount and paid, as the model understood them
    heard: proof.Heard
    others: Collection[str]
    accept: Callable[[proof.Refusal | None], None]  # raises when her words do not have the number

    @property
    def by_weight(self) -> bool:
        return bool(self.offer.get("by_weight"))


def save(state: dict, sale: Sale) -> Decimal:
    """She bought it. Returns how much came home now."""
    mine = purchases.of_item(state, sale.item)
    again = [r for r in mine if r.get("from") == purchases.source(sale.heard)]
    if total := agreement.agreed(sale.heard, sale.name, sale.others):
        return _write(state, sale, mine, total)
    _not_a_yes(sale, mine)
    paid = positive(sale.raw["paid"], f"quanto pagou em {sale.name}") if sale.raw.get("paid") else None
    if paid is not None:
        _check_paid(sale, paid, [r for r in mine if not r.get("cooked")] or _waiting(state, sale))
    if sale.raw.get("packs") or sale.raw.get("amount") or paid is not None:
        old, new, closes = _with_numbers(state, sale, mine, again, paid)
    elif again:  # the count of the same message, or an earlier call, already saved it
        old, new, closes = [], [], False
    else:
        old, new, closes = _by_the_list(state, sale, mine)
    _read_back(sale, mine, old, new, paid, same_message=bool(again))
    purchases.replace(state, old, new, sale.heard)
    if closes or new:
        purchases.settled(state, sale.item, unpriced_only=not closes)
    return max(_quantity(new) - _quantity(old), Decimal(0))


def _write(state: dict, sale: Sale, mine: list[dict], agreed: agreement.Total) -> Decimal:
    """The account becomes what she read and agreed with. What a cooked dish used stays out, unless there is nothing else."""
    rows = [r for r in mine if not r.get("cooked")]
    cooked = not rows and not shopping_talk.beside_the_cooked(sale.heard)
    rows = mine if cooked else rows
    pack, had, money = Decimal(sale.offer["pack"]), _quantity(rows), _money(rows)
    if not sale.by_weight:
        had = sum(r["packs"] for r in rows) * pack
    quantity = agreed.packs * pack if agreed.quantity is None else agreed.quantity
    same = quantity == had and agreed.total == money
    if same and any(r.get("from") == purchases.source(sale.heard) for r in rows):
        return Decimal(0)  # this yes was already written
    if same or not agreed.packs:
        purchases.settled(state, sale.item)
        purchases.forget(state, rows) if not agreed.packs else purchases.confirm(rows, sale.heard)
        return Decimal(0)
    came = quantity - had
    if agreed.now and came > 0 and agreed.total > money:
        old, new = [], _built(sale, came, agreed.total - money, [])
        purchases.settled(state, sale.item, unpriced_only=not _covers(state, sale, came))
    else:
        old, new = rows, _built(sale, quantity, agreed.total, rows) | ({"cooked": True} if cooked and rows else {})
        purchases.settled(state, sale.item)
    count = state["pantry_updates"].get(sale.item, {}).get("from") or []
    if list(count[:2]) == [sale.heard.session, sale.heard.index - 1]:  # the message before her yes also told how much she has
        new["in_count"] = True
    purchases.replace(state, old, [new], sale.heard)
    return max(came, Decimal(0))


def _not_a_yes(sale: Sale, mine: list[dict]) -> None:
    """She read a total and did not agree. Without the right number, nothing is known."""
    heard = sale.heard
    if (
        agreement.was_asked(heard, sale.name, sale.others)
        and not proof.numbers(heard.message)
        and not shopping_talk.none_left(heard)
    ):
        raise _ask_in_all(sale, mine)


def _read_back(sale: Sale, mine: list[dict], old: list[dict], new: list[dict], paid: Decimal | None, same_message: bool) -> None:
    """She reads the new total before it is written, when she had confirmed another one, or when the price is far from the usual."""
    if not new:
        return
    heard, rows = sale.heard, [r for r in mine if not r.get("cooked")]
    cooked = bool(old) and all(r.get("cooked") for r in old)
    rows = mine if cooked else rows
    after = [r for r in rows if r not in old] + new
    usual = _quantity(new) / Decimal(sale.offer["pack"]) * Decimal(sale.offer["price"])
    odd = paid is not None and usual and not USUAL[0] <= paid / usual <= USUAL[1]
    answered = same_message or shopping_talk.asked_for_more(heard, sale.name, sale.others) or _is_total(sale)
    only_price = bool(old) and shopping_talk.only_pays(heard) and _quantity(old) == _quantity(new)
    if not odd and (answered or only_price or not purchases.told(rows)):
        return
    if (_quantity(after), _money(after)) == (_quantity(rows), _money(rows)):
        return
    now = _total(sale, new) if rows and not old else None
    beside = not cooked and any(r.get("cooked") for r in mine)
    raise _agree(sale, agreement.question(sale.name, _total(sale, after), sale.offer["unit"], now, beside), bought=True)


def _nothing_left(sale: Sale, mine: list[dict], gone: list[dict]) -> None:
    """The same before money that she had confirmed leaves the account."""
    if not purchases.told(gone):
        return
    beside = any(r.get("cooked") for r in mine) and not any(r.get("cooked") for r in gone)
    ask = agreement.question(sale.name, agreement.Total(0, None, _money(gone)), sale.offer["unit"], beside_cooked=beside)
    raise _agree(sale, ask, bought=False)


def _agree(sale: Sale, ask: str, bought: bool) -> SaborError:
    return SaborError(
        f"a conta de {sale.name} só muda com o sim dela",
        f"pergunte “{ask}” e, com a resposta em quote, chame purchase_done de novo com bought {'true' if bought else 'false'}",
    )


def _total(sale: Sale, rows: list[dict]) -> agreement.Total:
    return agreement.Total(sum(r["packs"] for r in rows), _quantity(rows) if sale.by_weight else None, _money(rows))


def _is_total(sale: Sale) -> bool:
    """She answers "no total, quantas?" with the number that is being saved."""
    if sale.by_weight:
        return bool(sale.raw.get("amount")) and shopping_talk.stayed_weight(sale.heard)
    packs = sale.raw.get("packs")
    return bool(packs) and shopping_talk.stayed(sale.heard, sale.raw.get("paid")) == int(packs)


def _check_paid(sale: Sale, paid: Decimal, mine: list[dict]) -> None:
    """She said this money, and it is for everything that came home."""
    heard, packs = sale.heard, sale.raw.get("packs") or shopping_talk.packages(sale.heard, sale.name, sale.others)
    size = to_base(positive(sale.raw["amount"], "quantidade"), sale.raw.get("unit") or "") if sale.raw.get("amount") else None
    base = size[0].quantity if size else Decimal(sale.offer["pack"]) * int(packs) if packs else None
    if base is None:  # she did not count them, so it is what the account or the list has
        base, packs = _quantity(mine), sum(int(r["packs"]) for r in mine)
    prices = []
    for each, by_size in shopping_talk.each_price(heard, sale.name, sale.others):
        times = base and (base / 1000 if by_size else Decimal(int(packs)) if packs else base / Decimal(sale.offer["pack"]))
        if times and times != 1:
            prices.append((each, times))
    if any(paid == each * times for each, times in prices):
        return
    for each, times in prices:
        if paid == each:
            raise SaborError(f"{brl(paid)} é o preço de cada um", f"envie em paid o total: {brl(paid * times)}")
    sale.accept(proof.said_price(heard, paid))


def _with_numbers(
    state: dict, sale: Sale, mine: list[dict], again: list[dict], paid: Decimal | None
) -> tuple[list[dict], list[dict], bool]:
    """The rows that go, the ones that take their place, and whether her words answer what was in doubt."""
    heard, waiting = sale.heard, _waiting(state, sale)
    known, guesses = purchases.told(mine), _guesses(mine, waiting)
    open_known = [r for r in known if not r.get("cooked")]
    more, answered = _more(sale), shopping_talk.answers(heard, sale.name, sale.others)
    in_all = shopping_talk.in_all(heard, sale.name, sale.others)
    size = _size(sale, again or guesses + waiting, known)
    if size is None and paid is None:
        return ([], [], False) if again else _by_the_list(state, sale, mine)
    if again:
        return again, [_built(sale, size, paid, again)], not more
    if mine and not _sure(sale, mine, more, in_all):
        raise _ask_in_all(sale, mine)
    if more:
        if paid is not None and known and shopping_talk.paid_in_all(heard, sale.name, sale.others):
            raise _ask_in_all(sale, mine)  # the price of the new ones, or of all of them
        if size is None:
            waiting = _one_reading(state, sale, waiting)
        new = _built(sale, size, paid, waiting) if size or waiting else None
        if not new:
            raise _ask_how_many(state, sale)
        return [], [new], answered  # what was in doubt is still a question
    if in_all or (paid is not None and size is None and shopping_talk.paid_in_all(heard, sale.name, sale.others)):
        old = [*open_known, *purchases.guessed(mine)] or known[-1:]
        if shopping_talk.beside_the_cooked(heard):
            old = [r for r in mine if not r.get("cooked")]
        if old and paid is None and size == _quantity(old):
            purchases.confirm(old, heard)
            return [], [], True  # the same that the account has
        return old, [_built(sale, size, paid, old or waiting) | ({} if waiting else _used(old))], True
    if shopping_talk.corrects(heard) and known:
        if len(open_known) > 1:
            raise _ask_in_all(sale, mine)
        old = open_known or known[-1:]
        return old, [_built(sale, size, paid, old) | _used(old)], size is not None
    if not known:
        if size is None:
            waiting = _one_reading(state, sale, waiting)
        if waiting and len(guesses) < len(purchases.guessed(mine)) and shopping_talk.only_pays(heard):
            raise _ask_in_all(sale, mine)  # the one that a cooked dish used, or the one of the list
        return guesses, [_built(sale, size, paid, guesses + waiting) | _used(guesses)], True
    if size is None:
        if not waiting and not shopping_talk.only_pays(heard) and not shopping_talk.corrects(heard):
            raise (
                _ask_how_many(state, sale) if not open_known else _ask_in_all(sale, mine)
            )  # the price of the first, or a new one
        if waiting and not shopping_talk.only_pays(heard):
            return [], [_built(sale, None, paid, _one_reading(state, sale, waiting))], True
        old = open_known or known[-1:]
        if waiting or len(old) > 1:
            raise _ask_in_all(sale, mine)
        return old, [_built(sale, None, paid, old) | _used(old)], False
    if paid is not None and shopping_talk.only_pays(heard) and size == _quantity(open_known):
        return open_known, [_built(sale, size, paid, open_known)], False  # what the same packages cost
    if waiting and not _mixed(waiting) and (not open_known or size == _quantity(waiting) != _quantity(open_known)):
        return [], [_built(sale, size, paid, waiting)], True  # the rest of the list
    raise _ask_how_many(state, sale)


def _by_the_list(state: dict, sale: Sale, mine: list[dict]) -> tuple[list[dict], list[dict], bool]:
    """She gave no number, so it is what the list asked, when only one amount fits."""
    waiting, more = _waiting(state, sale), _more(sale)
    known, guesses = purchases.told(mine), _guesses(mine, waiting)
    if known and (shopping_talk.only_those(sale.heard, sale.name, sale.others) or shopping_talk.asked_again(sale.heard)):
        _repeats(sale, [r for r in known if not r.get("cooked")] or known[-1:])
        return [], [], True
    if waiting:
        _one_reading(state, sale, waiting)
        in_doubt = purchases.doubts(state, sale.item)
        if known and in_doubt and not (more or shopping_talk.answers(sale.heard, sale.name, sale.others)):
            raise _ask_how_many(state, sale)
        _same_as_she_said(sale, waiting + ([] if known else guesses))
        purchases.confirm(guesses, sale.heard)
        return [], waiting, True
    if guesses:
        _same_as_she_said(sale, guesses)
        purchases.confirm(guesses, sale.heard)
        return [], [], True
    open_known = [r for r in known if not r.get("cooked")]
    if more or not open_known:
        raise _ask_how_many(state, sale)
    _same_as_she_said(sale, open_known)
    return [], [], False


def take_back(state: dict, sale: Sale) -> None:
    """She did not buy it. That closes what was open, and touches a purchase of the account only when she speaks of it."""
    mine, heard = purchases.of_item(state, sale.item), sale.heard
    known, guesses = purchases.told(mine), purchases.guessed(mine)
    open_known = [r for r in known if not r.get("cooked")]
    if agreement.agreed(heard, sale.name, sale.others):
        _write(state, sale, mine, agreement.agreed(heard, sale.name, sale.others))
        return
    _not_a_yes(sale, mine)
    speaks = shopping_talk.speaks_of(heard, sale.name, sale.others)
    open_guesses = [r for r in guesses if not r.get("cooked")] if speaks else []
    in_doubt = purchases.doubts(state, sale.item) if speaks or not shopping_talk.about_today(heard) else []
    corrects = shopping_talk.corrects(heard)
    had = shopping_talk.had_at_home(heard) and shopping_talk.sure(heard, sale.name, sale.others, ("primeira", "primeiro"))
    if shopping_talk.no_more(heard, sale.name, sale.others):
        if open_known and shopping_talk.only_those(heard, sale.name, sale.others):
            _repeats(sale, open_known)
        purchases.settled(state, sale.item)
        return
    if shopping_talk.asked_for_more(heard, sale.name, sale.others) and known and not shopping_talk.says_not_bought(heard):
        raise _ask_in_all(sale, mine)  # "Não, me enganei": about the new one, or about the first
    if shopping_talk.in_all(heard, sale.name, sale.others):  # "No total, quantas?" "Nenhuma"
        if proof.numbers(heard.message) - {Decimal(0)}:
            raise _ask_in_all(sale, mine, stays=True)
        old = [r for r in mine if not r.get("cooked")]
        old = old if old or shopping_talk.beside_the_cooked(heard) else known[-1:]
        if not shopping_talk.none_left(heard):
            _nothing_left(sale, mine, old)
        purchases.settled(state, sale.item)
        purchases.forget(state, old)
        return
    if had and (cooked := [r for r in guesses if r.get("cooked")]):
        purchases.forget(state, cooked)
        return
    if in_doubt or open_guesses:
        _all_of_them(sale, open_guesses + [r for r in in_doubt if r["total"]], sure=not open_guesses)
        if corrects and open_known:
            raise _ask_in_all(sale, mine, stays=True)
        purchases.settled(state, sale.item)
        purchases.forget(state, open_guesses)
        if not corrects:
            return
    if open_known:
        if not corrects and (sale.planned or not shopping_talk.denies_by_herself(heard, sale.name, sale.others)):
            return
        if len(open_known) > 1:
            raise _ask_in_all(sale, mine, stays=True)
        _all_of_them(sale, open_known)
        _nothing_left(sale, mine, open_known)
    elif not (in_doubt or open_guesses or sale.planned) and mine:  # only a cooked dish used it
        if corrects or (guesses and speaks and not shopping_talk.about_today(heard)):
            gone = guesses or known[-1:]
            _all_of_them(sale, gone)
            _nothing_left(sale, mine, gone)
            purchases.forget(state, gone)
            return
        raise SaborError(
            f"um prato que ela já fez usou {sale.name}, e a conta diz que ela comprou",
            f"pergunte “Afinal, você comprou {sale.name}?” e copie a resposta",
        )


# ------------------------------------------------------------------- the numbers


def _size(sale: Sale, expected: list[dict], known: list[dict]) -> Decimal | None:
    """How much she says that came home, in the unit of the price. Nothing when the number is only what the account already had."""
    pack, raw = Decimal(sale.offer["pack"]), sale.raw
    if raw.get("amount"):
        amount = positive(raw["amount"], f"quanto comprou de {sale.name}")
        size = to_base(amount, raw.get("unit") or "")
        if not size or size[1] != sale.offer["unit"]:
            raise SaborError(
                f"não sei converter “{raw.get('unit', '')}” para {sale.offer['unit']}", "use a mesma medida do preço"
            )
        sale.accept(proof.said_quantity(sale.heard, amount, raw["unit"]))
        if not sale.by_weight and size[0].quantity % pack:
            raise SaborError(
                f"{sale.name} vem em embalagem de {qty(pack, sale.offer['unit'])}", "envie packs, com quantas ela comprou"
            )
        return size[0].quantity
    if not raw.get("packs"):
        return None
    packs = whole(raw["packs"], f"pacotes de {sale.name}")
    said = shopping_talk.packages(sale.heard, sale.name, sale.others, raw.get("paid"))
    one_more = shopping_talk.one_more(sale.heard, sale.name, sale.others)
    in_words = (
        proof.said_number(sale.heard, packs) is None or packs == one_more
    )  # "1 creme", with 2 on the list, is not the whole list
    counts = [sum(r["packs"] for r in rows) for rows in ((expected,) if expected and in_words else (expected, known)) if rows]
    if said is None and packs in counts:
        return None
    if sale.by_weight:
        raise SaborError(f"{sale.name} é vendido por peso", "pergunte o peso e quanto ela pagou, e envie amount e paid")
    if packs not in (said, one_more):
        sale.accept(proof.said_number(sale.heard, packs))
    return packs * pack


def _built(sale: Sale, size: Decimal | None, paid: Decimal | None, base: list[dict]) -> dict:
    """The purchase with her numbers. What she did not say comes from ``base``."""
    if size is None:
        if not base:
            raise SaborError(f"não sei quanto de {sale.name} ela comprou", "pergunte quantos pacotes, e envie packs")
        _same_as_she_said(sale, base, paid)
        new = purchases.paid_instead(base, paid)
    elif sale.by_weight:
        new = purchases.weighed(sale.item, sale.offer, size, paid)
    else:
        new = purchases.of_offer(sale.item, sale.offer, int(size / Decimal(sale.offer["pack"])))
        if paid is None and base and len(purchases.told(base)) == len(base):  # at what she really paid for the ones she had
            had, money = _quantity(base), _money(base)
            usual = Decimal(sale.offer["price"]) / Decimal(sale.offer["pack"])
            paid = money * size / had if size <= had else money + (size - had) * usual
    if size is not None and paid is not None:
        new = purchases.paid_instead([new], _tidy(paid))
    in_count = {"in_count": True} if any(r.get("in_count") for r in base) else {}
    return {k: v for k, v in new.items() if k not in ("cooked", "from", "id")} | in_count


def _repeats(sale: Sale, rows: list[dict]) -> None:
    """She says again what the account has. "Comprei 1 só", when it has 3, is not that."""
    counts = {proof.number_word(w) for w in norm(sale.heard.message).split()} - {None}
    if counts and not sale.by_weight and sum(r["packs"] for r in rows) not in counts:
        raise _ask_in_all(sale, rows)
    _same_as_she_said(sale, rows)


def _same_as_she_said(sale: Sale, base: list[dict], paid: Decimal | None = None) -> None:
    """The model left out a number that she said, or a price by weight hides how much came home."""
    heard, quantity, unit = sale.heard, _quantity(base), sale.offer["unit"]
    packs, said = sum(r["packs"] for r in base), shopping_talk.packages(heard, sale.name, sale.others, paid)
    if not sale.by_weight and said is not None and said != packs:
        raise SaborError(f"ela disse {said} embalagem(ns) de {sale.name}, e não {packs}", f"envie packs {said}")
    weight = shopping_talk.weighs(heard, sale.name, sale.others)
    if weight and said is None:
        sizes = {quantity} if sale.by_weight else {quantity, Decimal(sale.offer["pack"])}
        if all(proof.said_quantity(heard, one, unit) for one in sizes):
            field = "amount, com o peso" if sale.by_weight else "packs, com quantas embalagens"
            raise SaborError(
                f"ela disse outra quantidade de {sale.name}, e não {qty(quantity, unit)}", f"envie {field} que ela falou"
            )
    elif sale.by_weight and paid is not None:
        usual = sum((Decimal(r["total"]) for r in base), Decimal(0))
        if abs(paid - usual) > usual * purchases.LIGHT:
            raise SaborError(
                f"não sei quanto de {sale.name} veio por esse dinheiro",
                f"pergunte “Quanto pesou {sale.name}?” e envie amount, com o peso, e paid",
            )


# ------------------------------------------------------------------- what is open


def _waiting(state: dict, sale: Sale) -> list[dict]:
    return ([sale.planned] if sale.planned else []) + [r for r in purchases.doubts(state, sale.item) if r["total"]]


def _covers(state: dict, sale: Sale, came: Decimal) -> bool:
    """What she has just bought is all that was in doubt. When it is less, she may have bought the rest too."""
    return came >= _quantity([r for r in purchases.doubts(state, sale.item) if r["total"]])


def _guesses(mine: list[dict], waiting: list[dict]) -> list[dict]:
    """What she tells now is about the list, when something is there, and not about what a cooked dish used."""
    return [r for r in purchases.guessed(mine) if not (waiting and r.get("cooked"))]


def _sure(sale: Sale, mine: list[dict], more: bool, in_all: bool) -> bool:
    """There is one way to read what she says about an item that already has purchases."""
    heard, packs = sale.heard, int(sale.raw["packs"]) if sale.raw.get("packs") else None
    if _is_total(sale):
        return True
    if shopping_talk.unclear_only(heard, sale.name, sale.others) or shopping_talk.corrects_another(heard, sale.name, sale.others):
        return False
    if not shopping_talk.sure(heard, sale.name, sale.others):
        return False
    have = sum(r["packs"] for r in mine if not r.get("cooked"))
    if shopping_talk.only_those(heard, sale.name, sale.others):
        return packs in (None, have)
    one_more, total = shopping_talk.one_more(heard, sale.name, sale.others), shopping_talk.in_total(heard)
    if one_more and total:
        return have + one_more == total and packs in (one_more, total)
    if more and packs and not one_more:  # "comprei mais, agora tenho 3": the 3 is not how many she bought now
        return packs == shopping_talk.packages(heard, sale.name, sale.others, sale.raw.get("paid"))
    return not (in_all and any(r.get("cooked") and r.get("told") for r in mine)) or shopping_talk.asked_total(heard)


def _more(sale: Sale) -> bool:
    packs = sale.raw.get("packs")
    return shopping_talk.more(sale.heard, sale.name, sale.others, int(packs) if packs else None)


def _all_of_them(sale: Sale, rows: list[dict], sure: bool = False) -> None:
    """She gave back, or did not buy, only a part, or it is not clear that it was all: what stays is hers to say."""
    if not rows:
        return
    heard, quantity = sale.heard, _quantity(rows)
    count = sale.raw.get("packs") or shopping_talk.packages(heard, sale.name, sale.others)
    have = sum(r["packs"] for r in rows)
    part = (count and int(count) < have) or (
        not sale.by_weight and shopping_talk.not_these(heard, sale.name, sale.others) - {have}
    )
    part = part or shopping_talk.gives_another_back(heard)
    if sale.by_weight or not (count or part):
        part = shopping_talk.weighs(heard, sale.name, sale.others) and proof.said_quantity(heard, quantity, sale.offer["unit"])
    if part or not (sure or shopping_talk.sure(heard, sale.name, sale.others)):
        raise _ask_in_all(sale, rows, stays=True)


def _mixed(waiting: list[dict]) -> bool:
    """Some of it left the list and may be bought, and a new dish asks for more. One yes does not say which."""
    return len({r.get("doubt", False) for r in waiting}) > 1


def _one_reading(state: dict, sale: Sale, waiting: list[dict]) -> list[dict]:
    if _mixed(waiting):
        raise _ask_how_many(state, sale)
    return waiting


def _quantity(rows: list[dict]) -> Decimal:
    return sum((Decimal(r["quantity"]) for r in rows), Decimal(0))


def _money(rows: list[dict]) -> Decimal:
    return sum((Decimal(r["total"] or 0) for r in rows), Decimal(0))


def _tidy(money: Decimal) -> Decimal:
    """R$ 40.00 is written as 40, like when she says it."""
    return money.quantize(CENT, ROUND_HALF_UP) if money % 1 else money.quantize(Decimal(1))


def _used(old: list[dict]) -> dict:
    return {"cooked": True} if old and all(r.get("cooked") for r in old) else {}


def _ask_how_many(state: dict, sale: Sale) -> SaborError:
    ask = purchases.how_many(state, {**sale.offer, "item": sale.item, "name": sale.name})
    field = "amount e paid" if sale.by_weight else "packs"
    return SaborError(f"não sei quantas compras de {sale.name} são, nem de quanto", f"pergunte “{ask}” e envie {field}")


def _ask_in_all(sale: Sale, mine: list[dict] = (), stays: bool = False) -> SaborError:
    total = "No total, fora o que você já usou nos pratos que fez," if any(r.get("cooked") for r in mine) else "No total,"
    stays = stays or shopping_talk.gives_back(sale.heard) or shopping_talk.asked_what_stayed(sale.heard)
    if sale.by_weight:
        ask = f"{total} quanto de {sale.name} {'ficou com você' if stays else 'você comprou'}, no peso, e quanto pagou?"
    else:
        ask = f"{total} quantas embalagens de {sale.name} {'ficaram com você' if stays else 'você comprou'}, e quanto pagou?"
    return SaborError(
        f"não sei de qual compra de {sale.name} ela está falando", f"pergunte “{ask}” e envie o total em packs ou amount, e paid"
    )
