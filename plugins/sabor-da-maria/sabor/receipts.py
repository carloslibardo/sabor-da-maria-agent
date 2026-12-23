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

USUAL = Decimal("0.8"), Decimal("1.5")  # a price outside this part of the usual one is read back to her


class Unanswered(SaborError):
    """Nothing was written, and the question stays open until she answers it."""

    def __init__(self, problem: str, fix: str, item: str, question: dict) -> None:
        super().__init__(problem, fix)
        self.item, self.question = item, question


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
    source = purchases.source(sale.heard)
    if any(r.get("first") == source for r in mine):
        return Decimal(0)  # she already said yes to the total that this message made
    again = [r for r in mine if r.get("from") == source]
    if total := agreement.agreed(sale.heard, sale.name, sale.others):
        return _write(state, sale, mine, total)
    if asked := agreement.asked(sale.heard, sale.name, sale.others):
        raise _another_question(state, sale, mine, asked)
    if not again and returned(state, sale) and not shopping_talk.asked_total(sale.heard):
        raise _ask_in_all(state, sale, mine)
    paid = positive(sale.raw["paid"], f"quanto pagou em {sale.name}") if sale.raw.get("paid") else None
    if paid is not None:
        _check_paid(sale, paid, [r for r in mine if not r.get("cooked")] or _waiting(state, sale))
    if sale.raw.get("packs") or sale.raw.get("amount") or paid is not None:
        old, new, closes = _with_numbers(state, sale, mine, again, paid)
    elif again:  # the count of the same message, or an earlier call, already saved it
        old, new, closes = [], [], False
    else:
        old, new, closes = _by_the_list(state, sale, mine)
    if paid is None:
        _price_left_out(sale, new or again or [r for r in mine if not r.get("cooked")], mine)
    _read_back(state, sale, mine, old, new, paid, same_message=bool(again))
    if not (new or closes or again) and (ask := still_open(state, sale.item, sale.name)):
        raise ask
    purchases.replace(state, old, new, sale.heard)
    if closes or new:
        purchases.settled(state, sale.item, unpriced_only=not closes)
        another = purchases.waiting(state).get(sale.item, {}).get("new") and mine  # one more, and she has not agreed with it yet
        if old or not another or shopping_talk.in_all(sale.heard, sale.name, sale.others):
            purchases.answered(state, sale.item)
    return max(_quantity(new) - _quantity(old), Decimal(0))


def returned(state: dict, sale: Sale) -> bool:
    """She speaks of giving back something that the account has, so "você já comprou?" is not the question."""
    return bool(purchases.told(purchases.of_item(state, sale.item))) and shopping_talk.returned(
        sale.heard, sale.name, sale.others
    )


def counted_and_priced(sale: Sale) -> bool:
    """She answers about two items at once: "2 de cada, 9,50 no creme e 22 no requeijão"."""
    paid, others = sale.raw.get("paid"), [o for o in sale.others if norm(o) != norm(sale.name)]
    prices = shopping_talk.prices_by_name(sale.heard, sale.name, others)
    return bool(paid and sale.raw.get("packs") and shopping_talk.asked_total(sale.heard) and Decimal(str(paid)) in prices)


def only_sent_along(sale: Sale) -> bool:
    """A plain "sim" about another item, that the model sent with this one too. There is nothing to ask."""
    if any(sale.raw.get(k) for k in ("packs", "amount", "paid")) or shopping_talk.says_more_than_yes(sale.heard):
        return False
    return not shopping_talk.named(sale.heard.message, sale.name, sale.others)


def not_understood(state: dict, sale: Sale, bought: bool, with_others: bool) -> SaborError | None:
    """The account has this item, so "você já comprou?" would not say what changed. She is asked for the total."""
    mine, numbers = purchases.of_item(state, sale.item), any(sale.raw.get(k) for k in ("packs", "amount", "paid"))
    if not (sale.offer and purchases.told(mine)) or not (with_others or (bought and numbers and shopping_talk.adds(sale.heard))):
        return None
    packs = sale.raw.get("packs") if bought else None
    return _ask_in_all(state, sale, mine, stays=not bought, more=int(packs) * Decimal(sale.offer["price"]) if packs else None)


def what_stayed(state: dict, sale: Sale) -> SaborError:
    return _ask_in_all(state, sale, purchases.of_item(state, sale.item), stays=True)


def still_open(state: dict, item: str, name: str) -> Unanswered | None:
    """What she said changes nothing, so a question that waits for her is still not answered."""
    if ask := agreement.still_open(state, item):
        fix = f"pergunte “{ask}” e envie a resposta com purchase_done"
        return Unanswered(f"a conta de {name} ainda espera uma resposta dela", fix, item, purchases.waiting(state)[item])
    return None


def _price_left_out(sale: Sale, rows: list[dict], mine: list[dict]) -> None:
    """She said what it cost, and the account would have another number."""
    said, total, packs = (
        shopping_talk.told_prices(sale.heard, sale.name, sale.others),
        _money(rows),
        sum(r["packs"] for r in rows),
    )
    # A number without the currency may be how many: "foi 2 no mercado e 1 na feira", "eram 2 pacotes, e não 3".
    known = packs + sum(r["packs"] for r in mine)
    said = said or {n for n in shopping_talk.bare_prices(sale.heard, sale.name, sale.others) if n > known}
    if rows and not all(total in (price, price * packs) for price in said):
        raise SaborError(f"ela disse quanto pagou em {sale.name}", "envie em paid o total que ela pagou, com packs ou amount")


def keep_question(state: dict, refused: SaborError) -> None:
    if isinstance(refused, Unanswered):
        purchases.wait(state, refused.item, refused.question)


def _write(state: dict, sale: Sale, mine: list[dict], agreed: agreement.Total) -> Decimal:
    """The account becomes what she read and agreed with. What a cooked dish used stays out, unless there is nothing else."""
    rows, cooked, had = _in_account(sale, mine)
    pack, money = Decimal(sale.offer["pack"]), _money(rows)
    quantity = agreed.packs * pack if agreed.quantity is None else agreed.quantity
    first = purchases.waiting(state).get(sale.item, {}).get("source")
    purchases.answered(state, sale.item)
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
    purchases.replace(state, old, [new | ({"first": first} if first else {})], sale.heard)
    return max(came, Decimal(0))


def _in_account(sale: Sale, mine: list[dict]) -> tuple[list[dict], bool, Decimal]:
    """The rows that a total is about, whether a cooked dish used them, and how much they are."""
    rows = [r for r in mine if not r.get("cooked")]
    cooked = not rows and not shopping_talk.beside_the_cooked(sale.heard)
    rows = mine if cooked else rows
    had = _quantity(rows) if sale.by_weight else sum(r["packs"] for r in rows) * Decimal(sale.offer["pack"])
    return rows, cooked, had


def _another_question(state: dict, sale: Sale, mine: list[dict], asked: agreement.Total) -> SaborError:
    """The next question. The one that she has just said no to is not asked again: then only she knows the total."""
    one = _corrected(state, sale, mine, asked)
    same = isinstance(one, Unanswered) and norm(one.question["ask"]) in norm(sale.heard.asked)
    return _ask_in_all(state, sale, mine) if same and shopping_talk.says_no(sale.heard) else one


def _corrected(state: dict, sale: Sale, mine: list[dict], asked: agreement.Total) -> SaborError:
    """She read a total and did not say only yes. Whatever she said makes another question, and never a purchase."""
    heard, (rows, cooked, had) = sale.heard, _in_account(sale, mine)
    pack, money = Decimal(sale.offer["pack"]), _money(rows)
    if asked.packs and shopping_talk.gives_back(heard):
        return _ask_in_all(state, sale, mine, stays=True)
    count, paid = _her_numbers(sale)
    if count is None and paid is None:
        if proof.numbers(heard.message) - proof.numbers(heard.asked) - {Decimal(0)}:
            return SaborError(
                f"ela corrigiu a conta de {sale.name}", "envie em packs, amount ou paid os números que ela disse agora"
            )
        if shopping_talk.says_no(heard) or not (ask := agreement.still_open(state, sale.item)):
            return _ask_in_all(state, sale, mine)
        return _again(state, sale, ask)
    if not asked.packs and not shopping_talk.says_what_stayed(heard):
        return _ask_in_all(state, sale, mine, stays=True)
    size = asked.packs * pack if asked.quantity is None else asked.quantity
    came = size - had if asked.now else None  # nothing when the question was only about the total
    after = count
    if came is not None and not shopping_talk.says_total(heard):
        today = shopping_talk.only_now(heard) or shopping_talk.adds(heard)
        if count is None:
            whole = _near(paid, asked.total) and paid > money and not today
            if not whole and not (today or paid <= money or _near(paid, asked.total - money)):
                return _ask_in_all(state, sale, mine)
            return _proposed(state, sale, mine, rows, [], _built(sale, came, paid - money if whole else paid, []))
        if count == had and not today and (paid == money or (paid is None and shopping_talk.says_only(heard))):
            return _ask_in_all(state, sale, mine)  # "Não, foram só 3", with 3 in the account: there was no new purchase
        if today or count <= had or count == came or (count == size and shopping_talk.says_no(heard)):
            if count == came and paid is None and not today:
                return _ask_in_all(state, sale, mine)  # "Não, só 1": the new one, or all that she has
            if paid is not None and paid > money and _near(paid, money + _usual(sale, count)):
                paid -= money
            return _proposed(state, sale, mine, rows, [], _built(sale, count, paid, []))
    if after is None:
        after = size
    new = _built(sale, after, paid, rows) | ({"cooked": True} if cooked and rows else {})
    return _proposed(state, sale, mine, rows, rows, new)


def _her_numbers(sale: Sale) -> tuple[Decimal | None, Decimal | None]:
    """How much and how much money, when she said them in this message."""
    raw, heard = sale.raw, sale.heard
    paid = positive(raw["paid"], f"quanto pagou em {sale.name}") if raw.get("paid") else None
    if paid is not None:
        _check_paid(sale, paid, [])
    elif shopping_talk.told_prices(heard, sale.name, sale.others) - proof.prices(heard.asked):
        raise SaborError(
            f"ela disse quanto pagou em {sale.name}", "envie em paid o valor que ela disse, com packs ou amount se ela disse"
        )
    if raw.get("packs") and not sale.by_weight:
        packs = whole(raw["packs"], f"pacotes de {sale.name}")
        if not shopping_talk.adds_up(heard, packs):
            sale.accept(proof.said_number(heard, packs))
        return packs * Decimal(sale.offer["pack"]), paid
    return _size(sale, [], []) if raw.get("amount") else None, paid


def _near(paid: Decimal, usual: Decimal) -> bool:
    return usual > 0 and USUAL[0] <= paid / usual <= USUAL[1]


def _usual(sale: Sale, quantity: Decimal) -> Decimal:
    return quantity / Decimal(sale.offer["pack"]) * Decimal(sale.offer["price"])


def _read_back(
    state: dict, sale: Sale, mine: list[dict], old: list[dict], new: list[dict], paid: Decimal | None, same_message: bool
) -> None:
    """She reads the new total before it is written, when she had confirmed another one, or when the price is far from the usual."""
    if not new:
        return
    heard, rows = sale.heard, [r for r in mine if not r.get("cooked")]
    cooked = bool(old) and all(r.get("cooked") for r in old)
    rows = mine if cooked else rows
    after, usual = [r for r in rows if r not in old] + new, _usual(sale, _quantity(new))
    each = paid in shopping_talk.maybe_each(heard, sale.name, sale.others) and _quantity(new) != Decimal(sale.offer["pack"])
    odd = paid is not None and ((usual and not _near(paid, usual)) or each)
    in_parts = shopping_talk.adds_up(heard, sale.raw.get("packs"))
    answered = (
        same_message
        or (shopping_talk.asked_for_more(heard, sale.name, sale.others) and not in_parts)
        or (_is_total(sale) and not _loose(sale))
    )
    only_price = bool(old) and shopping_talk.only_pays(heard) and _quantity(old) == _quantity(new)
    waits = purchases.waiting(state).get(sale.item)
    crossed = (
        waits and waits["source"] != purchases.source(heard) and (shopping_talk.adds(heard) or shopping_talk.only_now(heard))
    )
    if not odd and not crossed and (answered or only_price or not purchases.told(rows)):
        return
    if (_quantity(after), _money(after)) == (_quantity(rows), _money(rows)):
        return
    raise _proposed(state, sale, mine, rows, old, new[0])


def _proposed(state: dict, sale: Sale, mine: list[dict], rows: list[dict], old: list[dict], new: dict) -> SaborError:
    """The question with the total that the account will have after her yes."""
    waits = purchases.waiting(state).get(sale.item, {})
    unknown = waits and (Decimal(waits["money"] or 0) or waits["new"] or purchases.doubts(state, sale.item))
    if not old and unknown and waits["source"] != purchases.source(sale.heard) and shopping_talk.tells_another(sale.heard):
        both = Decimal(waits["money"] or 0) + _money([new])
        return _ask_in_all(state, sale, mine, more=both)  # one more, and she has not agreed with the one before it
    after = [r for r in rows if r not in old] + [new]
    now = _total(sale, [new]) if rows and not old else None
    beside = any(r.get("cooked") for r in mine) and not any(r.get("cooked") for r in rows)
    ask = agreement.question(sale.name, _total(sale, after), sale.offer["unit"], now, beside)
    more = max(_money(after) - _money(rows), Decimal(0))
    return _agree(state, sale, ask, True, more, None if old else new)


def _nothing_left(state: dict, sale: Sale, mine: list[dict], gone: list[dict]) -> None:
    """The same before money that she had confirmed leaves the account."""
    if not purchases.told(gone):
        return
    beside = any(r.get("cooked") for r in mine) and not any(r.get("cooked") for r in gone)
    ask = agreement.question(sale.name, agreement.Total(0, None, _money(gone)), sale.offer["unit"], beside_cooked=beside)
    raise _agree(state, sale, ask, False)


def _agree(state: dict, sale: Sale, ask: str, bought: bool, more: Decimal = Decimal(0), new: dict | None = None) -> Unanswered:
    return Unanswered(
        f"a conta de {sale.name} só muda com o sim dela",
        f"pergunte “{ask}” e, com a resposta em quote, chame purchase_done de novo com bought {'true' if bought else 'false'}",
        sale.item,
        _question(state, sale, ask, more, new),
    )


def _again(state: dict, sale: Sale, ask: str) -> Unanswered:
    fix = f"ela não disse sim. Pergunte de novo “{ask}” e envie a resposta com purchase_done"
    return Unanswered(f"a conta de {sale.name} só muda com o sim dela", fix, sale.item, purchases.waiting(state)[sale.item])


def _question(state: dict, sale: Sale, ask: str, more: Decimal | None = None, new: dict | None = None) -> dict:
    return {
        "name": sale.name,
        "ask": ask,
        "money": "" if more is None else str(more),
        "new": new,
        "unit": sale.offer.get("unit", ""),
        "by_weight": sale.by_weight,
        "base": agreement.base(state, sale.item),
        "source": purchases.source(sale.heard),
    }


def _total(sale: Sale, rows: list[dict]) -> agreement.Total:
    return agreement.Total(sum(r["packs"] for r in rows), _quantity(rows) if sale.by_weight else None, _money(rows))


def _is_total(sale: Sale) -> bool:
    """She answers "no total, quantas?" with the number that is being saved."""
    if sale.by_weight:
        return bool(sale.raw.get("amount")) and shopping_talk.stayed_weight(sale.heard)
    packs = sale.raw.get("packs")
    return bool(packs) and shopping_talk.stayed(sale.heard, sale.raw.get("paid")) == int(packs)


def _loose(sale: Sale) -> bool:
    """ "Quantas ficaram com você, e quanto pagou?" "Comprei 2": what stayed, or 2 that she bought after it."""
    return not sale.raw.get("paid") and shopping_talk.asked_what_stayed(sale.heard) and shopping_talk.says_bought(sale.heard)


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
    maybe = [
        (each, base / Decimal(sale.offer["pack"])) for each in shopping_talk.maybe_each(heard, sale.name, sale.others) if base
    ]
    if any(paid == each * times for each, times in [*prices, *maybe]):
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
    summed = shopping_talk.adds_up(heard, sale.raw.get("packs"))
    in_all = in_all or summed
    plain = more and sale.raw.get("packs") and shopping_talk.more_of(heard, sale.name) == int(sale.raw["packs"])
    if mine and not (summed or plain or _sure(sale, mine, more, in_all)):
        raise _ask_in_all(state, sale, mine)
    if more:
        if paid is not None and known and shopping_talk.paid_in_all(heard, sale.name, sale.others):
            raise _ask_in_all(state, sale, mine)  # the price of the new ones, or of all of them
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
            if _loose(sale):
                raise _proposed(state, sale, mine, old, old, _built(sale, size, None, old))
            purchases.confirm(old, heard)
            return [], [], True  # the same that the account has
        return old, [_built(sale, size, paid, old or waiting) | ({} if waiting else _used(old))], True
    if shopping_talk.corrects(heard) and known:
        if len(open_known) > 1:
            raise _ask_in_all(state, sale, mine)
        old = open_known or known[-1:]
        return old, [_built(sale, size, paid, old) | _used(old)], size is not None
    if not known:
        if size is None:
            waiting = _one_reading(state, sale, waiting)
        if waiting and len(guesses) < len(purchases.guessed(mine)) and shopping_talk.only_pays(heard):
            raise _ask_in_all(state, sale, mine)  # the one that a cooked dish used, or the one of the list
        return guesses, [_built(sale, size, paid, guesses + waiting) | _used(guesses)], True
    if size is None:
        if not waiting and not shopping_talk.only_pays(heard) and not shopping_talk.corrects(heard):
            raise (
                _ask_how_many(state, sale) if not open_known else _ask_in_all(state, sale, mine)
            )  # the price of the first, or a new one
        if waiting and not shopping_talk.only_pays(heard):
            return [], [_built(sale, None, paid, _one_reading(state, sale, waiting))], True
        old = open_known or known[-1:]
        if waiting or len(old) > 1:
            raise _ask_in_all(state, sale, mine)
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
        _repeats(state, sale, [r for r in known if not r.get("cooked")] or known[-1:])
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
    if shopping_talk.only_now(sale.heard) and not shopping_talk.answers(sale.heard, sale.name, sale.others):
        raise _ask_in_all(state, sale, mine)  # "Agora comprei 3", with 3 in the account: the same, or 3 more
    return [], [], False


def take_back(state: dict, sale: Sale) -> None:
    """She did not buy it. That closes what was open, and touches a purchase of the account only when she speaks of it."""
    mine, heard = purchases.of_item(state, sale.item), sale.heard
    known, guesses = purchases.told(mine), purchases.guessed(mine)
    open_known = [r for r in known if not r.get("cooked")]
    if total := agreement.agreed(heard, sale.name, sale.others):
        _write(state, sale, mine, total)
        return
    if not mine and shopping_talk.answers(heard, sale.name, sale.others) and shopping_talk.none_left(heard):
        purchases.answered(state, sale.item)  # "Quantas você já comprou?" "Nenhuma"
    asked = agreement.asked(heard, sale.name, sale.others)
    if asked and shopping_talk.none_left(heard) and asked.packs and not shopping_talk.says_not_bought(heard):
        _nothing_left(state, sale, mine, _in_account(sale, mine)[0])
    if asked and not shopping_talk.none_left(heard) and not shopping_talk.no_more(heard, sale.name, sale.others):
        raise _another_question(state, sale, mine, asked)
    speaks = shopping_talk.speaks_of(heard, sale.name, sale.others)
    open_guesses = [r for r in guesses if not r.get("cooked")] if speaks else []
    in_doubt = purchases.doubts(state, sale.item) if speaks or not shopping_talk.about_today(heard) else []
    corrects = shopping_talk.corrects(heard)
    had = shopping_talk.had_at_home(heard) and shopping_talk.sure(heard, sale.name, sale.others, ("primeira", "primeiro"))
    if shopping_talk.no_more(heard, sale.name, sale.others):
        if open_known and shopping_talk.only_those(heard, sale.name, sale.others):
            _repeats(state, sale, open_known)
        purchases.settled(state, sale.item)
        purchases.answered(state, sale.item)
        return
    if shopping_talk.asked_for_more(heard, sale.name, sale.others) and known and not shopping_talk.says_not_bought(heard):
        raise _ask_in_all(state, sale, mine)  # "Não, me enganei": about the new one, or about the first
    if shopping_talk.in_all(heard, sale.name, sale.others):  # "No total, quantas?" "Nenhuma"
        if proof.numbers(heard.message) - {Decimal(0)}:
            raise _ask_in_all(state, sale, mine, stays=True)
        old = [r for r in mine if not r.get("cooked")]
        old = old if old or shopping_talk.beside_the_cooked(heard) else known[-1:]
        if not shopping_talk.none_left(heard):
            _nothing_left(state, sale, mine, old)
        purchases.settled(state, sale.item)
        purchases.forget(state, old)
        purchases.answered(state, sale.item)
        return
    if had and (cooked := [r for r in guesses if r.get("cooked")]):
        purchases.forget(state, cooked)
        return
    if in_doubt or open_guesses:
        _all_of_them(state, sale, open_guesses + [r for r in in_doubt if r["total"]], sure=not open_guesses)
        if corrects and open_known:
            raise _ask_in_all(state, sale, mine, stays=True)
        purchases.settled(state, sale.item)
        purchases.forget(state, open_guesses)
        if not corrects:
            return
    if open_known:
        if not corrects and (sale.planned or not shopping_talk.denies_by_herself(heard, sale.name, sale.others)):
            if ask := still_open(state, sale.item, sale.name):
                raise ask
            return
        if len(open_known) > 1:
            raise _ask_in_all(state, sale, mine, stays=True)
        _all_of_them(state, sale, open_known)
        _nothing_left(state, sale, mine, open_known)
    elif not (in_doubt or open_guesses or sale.planned) and mine:  # only a cooked dish used it
        if corrects or (guesses and speaks and not shopping_talk.about_today(heard)):
            gone = guesses or known[-1:]
            _all_of_them(state, sale, gone)
            _nothing_left(state, sale, mine, gone)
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
    if said is None and packs in counts and not _is_total(sale):  # "fiquei com 1" is not what is still on the list
        return None
    if sale.by_weight:
        raise SaborError(f"{sale.name} é vendido por peso", "pergunte o peso e quanto ela pagou, e envie amount e paid")
    if packs not in (said, one_more) and not shopping_talk.adds_up(sale.heard, packs):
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


def _repeats(state: dict, sale: Sale, rows: list[dict]) -> None:
    """She says again what the account has. "Comprei 1 só", when it has 3, is not that."""
    counts = {proof.number_word(w) for w in norm(sale.heard.message).split()} - {None}
    if counts and not sale.by_weight and sum(r["packs"] for r in rows) not in counts:
        raise _ask_in_all(state, sale, rows)
    _same_as_she_said(sale, rows)


def _same_as_she_said(sale: Sale, base: list[dict], paid: Decimal | None = None) -> None:
    """The model left out a number that she said, or a price by weight hides how much came home."""
    heard, quantity, unit = sale.heard, _quantity(base), sale.offer["unit"]
    packs, said = sum(r["packs"] for r in base), shopping_talk.packages(heard, sale.name, sale.others, paid)
    if not sale.by_weight and said is not None and said != packs:
        raise SaborError(f"ela disse {said} embalagem(ns) de {sale.name}, e não {packs}", f"envie packs {said}")
    pieces = None if sale.by_weight or said is not None else shopping_talk.pieces_of(heard, sale.name)
    if pieces and pieces != packs:
        raise SaborError(
            f"ela disse {pieces} de {sale.name}, e a lista pede {packs} embalagem(ns)",
            f"envie packs {pieces} se são embalagens. Se não souber, pergunte “Quantas embalagens de {sale.name} você comprou?”",
        )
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


def _all_of_them(state: dict, sale: Sale, rows: list[dict], sure: bool = False) -> None:
    """She gave back, or did not buy, only a part, or it is not clear that it was all: what stays is hers to say."""
    if not rows:
        return
    heard, quantity = sale.heard, _quantity(rows)
    count = sale.raw.get("packs") or shopping_talk.packages(heard, sale.name, sale.others)
    have = sum(r["packs"] for r in rows)
    part = (count and int(count) < have) or (
        not sale.by_weight and shopping_talk.not_these(heard, sale.name, sale.others) - {have}
    )
    part = part or shopping_talk.gives_another_back(heard) or bool(shopping_talk.only_some(heard, sale.name, sale.others))
    if sale.by_weight or not (count or part):
        part = shopping_talk.weighs(heard, sale.name, sale.others) and proof.said_quantity(heard, quantity, sale.offer["unit"])
    if part or not (sure or shopping_talk.sure(heard, sale.name, sale.others)):
        raise _ask_in_all(state, sale, rows, stays=True)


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
    problem = f"não sei quantas compras de {sale.name} são, nem de quanto"
    return Unanswered(problem, f"pergunte “{ask}” e envie {field}", sale.item, _question(state, sale, ask))


def _what_she_kept(state: dict, sale: Sale) -> SaborError | None:
    """ "Devolvi 1, fiquei com 2 e paguei 40": she already answered what would be asked, so she only reads the new total."""
    packs, paid, heard = sale.raw.get("packs"), sale.raw.get("paid"), sale.heard
    if sale.by_weight or not packs or not paid or shopping_talk.kept(heard) != int(packs):
        return None
    if proof.said_price(heard, positive(paid, f"quanto pagou em {sale.name}")):
        return None
    mine = purchases.of_item(state, sale.item)
    rows, cooked, _ = _in_account(sale, mine)
    new = _built(sale, int(packs) * Decimal(sale.offer["pack"]), positive(paid, "paid"), rows)
    return _proposed(state, sale, mine, rows, rows, new | ({"cooked": True} if cooked and rows else {}))


def _ask_in_all(state: dict, sale: Sale, mine: list[dict] = (), stays: bool = False, more: Decimal | None = None) -> SaborError:
    if returned(state, sale) and (all_said := _what_she_kept(state, sale)):
        return all_said
    stays = stays or returned(state, sale) or shopping_talk.gives_back(sale.heard) or shopping_talk.asked_what_stayed(sale.heard)
    ask = agreement.open_total(sale.name, sale.by_weight, any(r.get("cooked") for r in mine), stays)
    return Unanswered(
        f"não sei de qual compra de {sale.name} ela está falando",
        f"pergunte “{ask}” e envie o total em packs ou amount, e paid",
        sale.item,
        _question(state, sale, ask, more),
    )
