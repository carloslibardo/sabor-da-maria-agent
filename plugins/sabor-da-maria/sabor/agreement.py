"""The new total that she reads before the account changes, and her yes to it.

Her first words only make a proposal. What is written comes from the question that she said yes to, so a wrong reading of her words is something
that she sees and corrects, and never money that disappears or is charged twice.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal

from . import confirm, proof, purchases, shopping_talk
from .text import brl, money_in, norm, plain_speech
from .units import to_base


@dataclass(frozen=True)
class Total:
    """Everything of one item in the account. ``now`` is the part of it that she has just bought."""

    packs: int
    quantity: Decimal | None  # only for what is sold by weight
    total: Decimal
    now: bool = False


_WEIGHT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kg|g|l|ml)\b", re.IGNORECASE)
_NOW = re.compile(r",?\s*com [^,]*?\bde agora\b,?", re.IGNORECASE)
_BOUGHT = re.compile(r"\b(?:comprou|ficou com|ficaram)\b", re.IGNORECASE)
_COUNT = re.compile(rf"\b(\w+) {shopping_talk.PACKAGE}")
_NONE = re.compile(r"\bnenhuma?\b")
_NOT_ONLY_YES = re.compile(r"\b(nao|nem|mas|so|mais|menos|outr[oa]s?|acho|devolvi|talvez)\b")
_ONE_MORE = re.compile(
    r"\be (?:(?:agora|hoje|ontem|depois|tambem) )?(?:comprei|peguei|trouxe|mais)\b"
)  # "sim, e comprei mais 2 frangos" is another purchase
_SAYS_AGAIN = set(
    "comprei paguei gastei foram sao fiquei com em no total deu por r reais".split()
)  # "sim, comprei 3 e paguei 13 reais"
_IN_ALL = re.compile(r"\b(?:fiquei com|no total|ao todo)(?: (?:sao|foram|deu|comprei|paguei|gastei|r))* (\w+)")
_STORY = re.compile(
    rf"\b(?:comprei|peguei) (\w+)(?: {shopping_talk.PACKAGE})?,?(?: e)?(?: depois)? devolvi (\w+)(?: {shopping_talk.PACKAGE})?,?",
    re.IGNORECASE,
)


def question(name: str, after: Total, unit: str, now: Total | None = None, beside_cooked: bool = False) -> str:
    opening = f"No total, {shopping_talk.BESIDE_COOKED}," if beside_cooked else "No total,"
    if not after.packs:
        return f"{opening} você não ficou com nenhuma embalagem de {name}, e {brl(after.total)} saem da conta, certo?"
    part = f" com {_amount(now, unit)[0]} de agora," if now else ""
    return f"{opening}{part} você comprou {' '.join(_amount(after, unit))} de {name} e pagou {brl(after.total)}, certo?"


def agreed(heard: proof.Heard, name: str, others: Collection[str]) -> Total | None:
    """The total that she said yes to. A yes that may be about another question, or that brings something else, is not one."""
    asked = _questions(heard.asked)
    mine = [q for q in asked if shopping_talk.named(q, name, others)]
    if len(mine) != 1 or not all(_read(q) for q in asked):
        return None
    total = _read(mine[0])
    return total if _yes(heard, name, others, total) else None


def asked(heard: proof.Heard, name: str, others: Collection[str]) -> Total | None:
    """The total that she had just read, whatever she answered."""
    return next((total for q in _questions(heard.asked) if (total := _read(q)) and shopping_talk.named(q, name, others)), None)


def of_rows(rows: list[dict]) -> Total:
    by_weight = any(r.get("by_weight") for r in rows)
    quantity = sum((Decimal(r["quantity"]) for r in rows), Decimal(0))
    return Total(
        sum(r["packs"] for r in rows), quantity if by_weight else None, sum((Decimal(r["total"] or 0) for r in rows), Decimal(0))
    )


def open_total(name: str, by_weight: bool, beside_cooked: bool = False, stays: bool = False) -> str:
    """The question for when nobody knows the total."""
    opening = f"No total, {shopping_talk.BESIDE_COOKED}," if beside_cooked else "No total,"
    if by_weight:
        return f"{opening} quanto de {name} {'ficou com você' if stays else 'você comprou'}, no peso, e quanto pagou?"
    return f"{opening} quantas embalagens de {name} {'ficaram com você' if stays else 'você comprou'}, e quanto pagou?"


def base(state: dict, item: str) -> list:
    """What the account had when the question was made."""
    rows = purchases.open_rows(state, item)
    return [len(purchases.of_item(state, item)), len(rows), str(of_rows(rows).total)]


def still_open(state: dict, item: str = "") -> str:
    """The first question that she has not answered. When the account changed after it, the question is made again."""
    for key, one in purchases.waiting(state).items():
        if item and key != item:
            continue
        if one["base"] == base(state, key):
            return one["ask"]
        rows, cooked = purchases.open_rows(state, key), len(purchases.open_rows(state, key)) < len(purchases.of_item(state, key))
        if not one.get("new"):
            return open_total(one["name"], one["by_weight"], cooked)
        now = of_rows([one["new"]]) if rows else None
        return question(one["name"], of_rows([*rows, one["new"]]), one["unit"], now, cooked)
    return ""


def alerts(state: dict) -> list[str]:
    return [
        f"Falta a resposta dela sobre {one['name']}, e a conta ainda não mudou. Pergunte “{still_open(state, item)}” e guarde com purchase_done."
        for item, one in purchases.waiting(state).items()
    ]


def _amount(part: Total, unit: str) -> tuple[str, ...]:
    if part.quantity is None:
        return (str(part.packs), "embalagem" if part.packs == 1 else "embalagens")
    big = unit in ("g", "ml") and part.quantity >= 1000
    number = format((part.quantity / 1000 if big else part.quantity).normalize(), "f").replace(".", ",")
    return (f"{number} {({'g': 'kg', 'ml': 'L'}[unit]) if big else unit}",)


def _questions(asked: str) -> list[str]:
    """The questions, each with the sentence before it when it is only "certo?"."""
    found, before = [], ""
    for match in proof.sentences(asked):
        text = match[1].strip()
        if "?" in match[2]:
            found.append(text if _BOUGHT.search(text) or len(norm(text).split()) > 3 else f"{before} {text}")
        before = text
    return found


def _read(asked: str) -> Total | None:
    words = norm(asked)
    if "no total" not in words or re.search(r"\bquant[oa]s?\b", words) or not _BOUGHT.search(asked):
        return None
    now = bool(_NOW.search(asked))
    text = _BOUGHT.split(_NOW.sub(" ", asked), maxsplit=1)[-1]
    money = money_in(text)
    if len(money) != 1:
        return None
    if _NONE.search(norm(text)):
        return Total(0, None, money.pop())
    counts = {value for word in _COUNT.findall(norm(text)) if (value := proof.number_word(word)) is not None}
    if len(counts) == 1:
        return Total(counts.pop(), None, money.pop(), now)
    weight = _WEIGHT.search(text)
    size = to_base(Decimal(weight[1].replace(",", ".")), weight[2]) if weight and not counts else None
    return Total(1, size[0].quantity, money.pop(), now) if size else None


def _yes(heard: proof.Heard, name: str, others: Collection[str], total: Total) -> bool:
    if confirm.only_yes(heard.message):
        return True
    message = _without_the_story(plain_speech(heard.message), total)
    words = norm(message)
    if _ONE_MORE.search(words) and shopping_talk.named(message, name, others):
        return False
    if (now := _NOW.search(heard.asked)) and (more := re.search(r"\bmais (\w+)", words)) and _same_count(more[1], now[0]):
        words = words.replace(more[0], " ")  # "isso, comprei mais 1"
    if _NONE.search(norm(heard.asked)):
        words = re.sub(r"\bdevolvi( tudo| todos| todas)?\b", " ", words)  # "sim, devolvi"
    if _NOT_ONLY_YES.search(words) or "?" in heard.message or _another_total(words, total):
        return False
    if not confirm.may_be_yes(message, heard.asked) and not _says_it_all(message, total):
        return False
    return not shopping_talk.unknown_beside(words, confirm.YES_WORDS | _SAYS_AGAIN | set(norm(name).split()))


def _without_the_story(message: str, total: Total) -> str:
    """ "Comprei 3, devolvi 1, fiquei com 2" is the total that she read, told from the beginning."""

    def same(found: re.Match) -> str:
        bought, back = proof.number_word(norm(found[1])), proof.number_word(norm(found[2]))
        return " " if bought is not None and back is not None and bought - back == total.packs else found[0]

    return _STORY.sub(same, message)


def _another_total(words: str, total: Total) -> bool:
    """ "Sim, fiquei com 2", when she read 5. The 2 was in the question too, as what she bought now."""
    counts = {value for word in _IN_ALL.findall(words) if (value := proof.number_word(word)) is not None}
    return bool(counts - {total.packs, int(total.total)})


def _says_it_all(message: str, total: Total) -> bool:
    """ "São 3 caixinhas e deu R$ 13,50" has no yes, and it is the same total that she read."""
    counts = {value for word in _COUNT.findall(norm(message)) if (value := proof.number_word(word)) is not None}
    return total.quantity is None and counts == {total.packs} and money_in(message) == {total.total}


def _same_count(said: str, now: str) -> bool:
    counts = {value for word in norm(now).split() if (value := proof.number_word(word)) is not None}
    return proof.number_word(said) in counts
