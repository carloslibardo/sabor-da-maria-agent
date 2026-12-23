"""The new total that she reads before the account changes, and her yes to it.

Her first words only make a proposal. What is written comes from the question that she said yes to, so a wrong reading of her words is something
that she sees and corrects, and never money that disappears or is charged twice.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal

from . import confirm, proof, shopping_talk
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
    if len(mine) != 1 or not all(_read(q) for q in asked) or not _yes(heard):
        return None
    return _read(mine[0])


def was_asked(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    return any(_read(q) and shopping_talk.named(q, name, others) for q in _questions(heard.asked))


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


def _yes(heard: proof.Heard) -> bool:
    if confirm.only_yes(heard.message):
        return True
    words = norm(plain_speech(heard.message))
    if _NOT_ONLY_YES.search(words) or "?" in heard.message or not confirm.may_be_yes(heard.message, heard.asked):
        return False
    return not shopping_talk.unknown_beside(words, confirm.YES_WORDS)
