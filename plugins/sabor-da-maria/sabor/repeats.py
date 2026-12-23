"""Finds a price that the agent asks for although she already gave it.

No tool refuses a repeated question, so without this it leaves no trace. It is only noted: a person reads it and decides what to change.
"""

from __future__ import annotations

import re
from collections.abc import Collection

from .text import norm

LOG = "repeats.jsonl"
_COST = re.compile(
    r"\b(quanto (voce )?(custa|custam|custou|ta|esta|sai|fica|paga|pagou)|(qual|que) (e )?o (preco|valor)|(preco|valor) d[aeo]s?)\b"
)
_CONFIRMS = re.compile(r"\bcom o (preco|valor) d[aeo]s?\b")  # "com o preço do bacon a R$ 20,00, quer fazer?"
_NAMES_NOTHING = re.compile(  # "quanto custa o pacote de 150 g no seu mercado?": what it is stands in the sentence before
    r"\b(quanto|voce|custa|custam|custou|ta|esta|sai|fica|paga|pagou|qual|que|e|o|a|os|as|um|uma|de|do|da|no|na|em|por|ele|ela|cada|preco|valor"
    r"|pacotes?|embalage\w+|quilo|kilo|kg|g|gramas?|litro|ml|l|tamanho|seu|sua|mercado|onde|compra|ai|aqui|hoje|perto|mais|menos|ou|\d+)\b"
)
_SELLING = re.compile(r"\b(vender|cobrar|cobra)\b")  # the price of her dish, and not of what she buys
_ENDS = re.compile(r"(?<=[!?\n])|(?<=\.)(?!\d)")


def asked_again(reply: str, known: Collection[str], names: Collection[str]) -> list[str]:
    """Items of ``known`` whose price ``reply`` asks for. ``names`` are all the items in the conversation."""
    parts = [part.strip() for part in _ENDS.split(reply) if part.strip()]
    found = []
    for at, part in enumerate(parts):
        words = norm(part)
        if not part.endswith("?") or not _COST.search(_CONFIRMS.sub(" ", words)) or _SELLING.search(words):
            continue
        # "Agora só falta o parmesão. Quanto custa o pacote?": the item may be in the sentence before
        items = _items(words, names)
        if not items and at and not _NAMES_NOTHING.sub(" ", words).split():
            items = _items(norm(parts[at - 1]), names)
        found += [name for name in known if name in items and name not in found]
    return found


def _items(words: str, names: Collection[str]) -> set[str]:
    """Items named in the text, by the full name or by a word that no other item has."""
    said = set(words.split())
    parts = {name: {w for w in norm(name).split() if len(w) > 2} for name in names}
    found = set()
    for name, mine in parts.items():
        full = norm(name)
        others = set().union(*(theirs for other, theirs in parts.items() if other != name))
        if full and (f" {full} " in f" {words} " or (mine - others) & said):
            found.add(name)
    return found
