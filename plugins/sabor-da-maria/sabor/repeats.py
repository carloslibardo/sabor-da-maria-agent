"""Finds a price that the agent asks for although she already gave it.

No tool refuses a repeated question, so without this it leaves no trace. It is only noted: a person reads it and decides what to change.
"""

from __future__ import annotations

import re
from collections.abc import Collection

from .text import norm

LOG = "repeats.jsonl"
_COST = re.compile(r"\b(quanto (voce )?(custa|custou|ta|esta|sai|fica|paga|pagou)|(qual|que) (e )?o preco|preco d[aeo])\b")
_SELLING = re.compile(r"\b(vender|cobrar|cobra)\b")  # the price of her dish, and not of what she buys
_ENDS = re.compile(r"(?<=[!?\n])|(?<=\.)(?!\d)")


def asked_again(reply: str, known: Collection[str], names: Collection[str]) -> list[str]:
    """Items of ``known`` whose price ``reply`` asks for. ``names`` are all the items in the conversation."""
    parts = [part.strip() for part in _ENDS.split(reply) if part.strip()]
    found = []
    for at, part in enumerate(parts):
        words = norm(part)
        if not part.endswith("?") or not _COST.search(words) or _SELLING.search(words):
            continue
        # "Agora só falta o parmesão. Quanto custa o pacote?": the item may be in the sentence before
        items = _items(words, names) or (_items(norm(parts[at - 1]), names) if at else set())
        found += [name for name in known if name in items and name not in found]
    return found


def _items(words: str, names: Collection[str]) -> set[str]:
    """Items named in the text, by the full name or by a first word that no other item shares."""
    heads = [norm(name).split()[0] for name in names if norm(name)]
    found = set()
    for name in names:
        full = norm(name)
        if not full:
            continue
        head = full.split()[0]
        if f" {full} " in f" {words} " or (heads.count(head) == 1 and f" {head} " in f" {words} "):
            found.add(name)
    return found
