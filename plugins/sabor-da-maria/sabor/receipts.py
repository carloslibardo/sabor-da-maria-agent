"""What a purchase she tells about changes in the account.

The rule behind every case: money that she confirmed only leaves the account when she corrects it herself, and one purchase is charged once.
When her words fit two accounts, nothing is saved and she is asked how many.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from decimal import Decimal

from . import proof, purchases, shopping_talk
from .checks import SaborError, positive, whole
from .text import qty
from .units import to_base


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
    paid = positive(sale.raw["paid"], f"quanto pagou em {sale.name}") if sale.raw.get("paid") else None
    if paid is not None:
        sale.accept(proof.said_price(sale.heard, paid))
    if sale.raw.get("packs") or sale.raw.get("amount") or paid is not None:
        old, new, closes = _with_numbers(state, sale, mine, again, paid)
    elif again:  # the count of the same message, or an earlier call, already saved it
        old, new, closes = [], [], False
    else:
        old, new, closes = _by_the_list(state, sale, mine)
    purchases.replace(state, old, new, sale.heard)
    if closes or new:
        purchases.settled(state, sale.item, unpriced_only=not closes)
    return sum((Decimal(r["quantity"]) for r in new), Decimal(0))


def _with_numbers(
    state: dict, sale: Sale, mine: list[dict], again: list[dict], paid: Decimal | None
) -> tuple[list[dict], list[dict], bool]:
    """The rows that go, the ones that take their place, and whether her words answer what was in doubt."""
    heard, waiting = sale.heard, _waiting(state, sale)
    known, guesses = purchases.told(mine), purchases.guessed(mine)
    open_known = [r for r in known if not r.get("cooked")]
    more, answered = shopping_talk.more(heard), shopping_talk.answers(heard, sale.name, sale.others)
    size = _size(sale, again or guesses + waiting, known)
    if size is None and paid is None:
        return ([], [], False) if again else _by_the_list(state, sale, mine)
    if again:
        return again, [_built(sale, size, paid, again)], not more
    if more:
        if size is None:
            waiting = _one_reading(state, sale, waiting)
        new = _built(sale, size, paid, waiting) if size or waiting else None
        if not new:
            raise _ask_how_many(state, sale)
        return [], [new], answered or all(r.get("extra") for r in purchases.doubts(state, sale.item))
    if shopping_talk.in_all(heard) or (paid is not None and size is None and shopping_talk.paid_in_all(heard)):
        old = [*open_known, *guesses] or known[-1:]
        return old, [_built(sale, size, paid, old or waiting) | _used(old)], True
    if shopping_talk.corrects(heard) and known:
        if len(open_known) > 1:
            raise _ask_in_all(sale)
        old = open_known or known[-1:]
        return old, [_built(sale, size, paid, old) | _used(old)], size is not None
    if not known:
        if size is None:
            waiting = _one_reading(state, sale, waiting)
        return guesses, [_built(sale, size, paid, guesses + waiting) | _used(guesses)], True
    if size is None:
        if waiting and not shopping_talk.only_pays(heard):
            return [], [_built(sale, None, paid, _one_reading(state, sale, waiting))], True
        old = open_known or known[-1:]
        if waiting or len(old) > 1:
            raise _ask_in_all(sale)
        return old, [_built(sale, None, paid, old) | _used(old)], False
    if waiting and not _mixed(waiting) and (not open_known or size == _quantity(waiting) != _quantity(open_known)):
        return [], [_built(sale, size, paid, waiting)], True  # the rest of the list
    raise _ask_how_many(state, sale)


def _by_the_list(state: dict, sale: Sale, mine: list[dict]) -> tuple[list[dict], list[dict], bool]:
    """She gave no number, so it is what the list asked, when only one amount fits."""
    waiting, more = _waiting(state, sale), shopping_talk.more(sale.heard)
    known, guesses = purchases.told(mine), purchases.guessed(mine)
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
    """She did not buy it. That closes what was open, and touches a confirmed purchase only when she speaks of it."""
    mine, heard = purchases.of_item(state, sale.item), sale.heard
    known, guesses = purchases.told(mine), purchases.guessed(mine)
    open_known = [r for r in known if not r.get("cooked")]
    open_guesses = [r for r in guesses if not r.get("cooked")]
    in_doubt, corrects = purchases.doubts(state, sale.item), shopping_talk.corrects(heard)
    if shopping_talk.asked_for_more(heard) and not corrects:
        purchases.settled(state, sale.item)
        return
    if shopping_talk.had_at_home(heard) and len(guesses) > len(open_guesses):  # the one that a cooked dish used
        purchases.forget(state, [r for r in guesses if r.get("cooked")])
        return
    if in_doubt or open_guesses:
        purchases.settled(state, sale.item)
        purchases.forget(state, open_guesses)
        if not corrects:
            return
    if open_known:
        if not corrects and (sale.planned or not shopping_talk.denies_by_herself(heard, sale.name, sale.others)):
            return
        if len(open_known) > 1:
            raise _ask_in_all(sale)
        purchases.forget(state, open_known)
    elif not (in_doubt or open_guesses):
        if guesses:
            purchases.forget(state, guesses)
        elif known and corrects:
            purchases.forget(state, known[-1:])
        elif known and not sale.planned:
            raise SaborError(
                f"ela já tinha contado que comprou {sale.name}, e um prato feito usou",
                f"pergunte “Você tinha me contado que comprou {sale.name}. Eu me enganei?” e copie a resposta",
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
    said = shopping_talk.packages(sale.heard, sale.name, sale.others)
    if said is None and packs in (sum(r["packs"] for r in rows) for rows in (expected, known) if rows):
        return None
    if sale.by_weight:
        raise SaborError(f"{sale.name} é vendido por peso", "pergunte o peso e quanto ela pagou, e envie amount e paid")
    if said != packs:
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
    if size is not None and paid is not None:
        new = purchases.paid_instead([new], paid)
    in_count = {"in_count": True} if any(r.get("in_count") for r in base) else {}
    return {k: v for k, v in new.items() if k not in ("cooked", "from", "id")} | in_count


def _same_as_she_said(sale: Sale, base: list[dict], paid: Decimal | None = None) -> None:
    """The model left out a number that she said, or a price by weight hides how much came home."""
    heard, quantity, unit = sale.heard, _quantity(base), sale.offer["unit"]
    packs, said = sum(r["packs"] for r in base), shopping_talk.packages(heard, sale.name, sale.others)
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


def _mixed(waiting: list[dict]) -> bool:
    """Some of it left the list and may be bought, and a new dish asks for more. One yes does not say which."""
    return len({r.get("doubt", False) for r in waiting}) > 1


def _one_reading(state: dict, sale: Sale, waiting: list[dict]) -> list[dict]:
    if _mixed(waiting):
        raise _ask_how_many(state, sale)
    return waiting


def _quantity(rows: list[dict]) -> Decimal:
    return sum((Decimal(r["quantity"]) for r in rows), Decimal(0))


def _used(old: list[dict]) -> dict:
    return {"cooked": True} if old and all(r.get("cooked") for r in old) else {}


def _ask_how_many(state: dict, sale: Sale) -> SaborError:
    ask = purchases.how_many(state, {**sale.offer, "item": sale.item, "name": sale.name})
    field = "amount e paid" if sale.by_weight else "packs"
    return SaborError(f"não sei quantas compras de {sale.name} são, nem de quanto", f"pergunte “{ask}” e envie {field}")


def _ask_in_all(sale: Sale) -> SaborError:
    ask = f"No total, quanto você comprou de {sale.name}, e quanto pagou?"
    return SaborError(
        f"não sei de qual compra de {sale.name} ela está falando", f"pergunte “{ask}” e envie o total em packs ou amount, e paid"
    )
