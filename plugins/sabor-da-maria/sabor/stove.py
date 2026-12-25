"""How many burners she uses is not how many she can use.

Asked how many she can use at the same time, she may answer for the dish they were talking about: "tem 4 bocas, e eu uso 2 delas". A limit of 2
hides the dishes that need 3, so the agent asks for the number once more, about the whole stove. The proof of the number is the same as always.
"""

from __future__ import annotations

import re

from .proof import number_word
from .text import norm

QUESTION = "Contando todas, quantas bocas do seu fogão acendem ao mesmo tempo?"
_COUNT = r"(\d+|uma|duas|tres|quatro|cinco|seis)"
_HAS = re.compile(rf"\b{_COUNT} bocas\b|\bfogao (?:tem|de|e de) {_COUNT}\b")
_USES = re.compile(
    rf"\b(?:uso|costumo usar|vou usar) (?:umas |as )?{_COUNT}\b(?= bocas?\b| delas\b| nes[st][ea]\b| ao mesmo tempo\b| juntas\b| sem problema\b|$)"
)
_ALL = re.compile(r"\btodas\b")
# A limit, a defect, a reason, or another stove: then the smaller number is the answer.
_LIMIT = re.compile(
    r"\b(?:so|somente|apenas|maximo|nem|nao|mas|porque|pois|por causa|menos|tirando|exceto|quebr\w*|entup\w*|estrag\w*|queim(?:ou|ad\w*)|pif\w*"
    r"|defeito|falh\w*|vaza\w*|frac[ao]s?|ruim|ruins|outras?|resto|pede|precisa|irma|vizinha|mae|filha|sogra)\b"
)


def only_uses(message: str) -> int | None:
    """How many she says she uses, when she has more burners than that and gives no reason for the smaller number."""
    sentences = [norm(s) for s in re.split(r"[.!?;\n]+", message)]
    uses = [number_word(m[1]) for s in sentences for m in _USES.finditer(s.strip())]
    if not uses:
        return None
    about = " ".join(s for s in sentences if re.search(r"\b(?:bocas?|fogao)\b", s) or _USES.search(s.strip()))
    fewest = min(uses)
    more = any((number_word(m[1] or m[2]) or 0) > fewest for m in _HAS.finditer(about))
    return fewest if (more or _ALL.search(about)) and not _LIMIT.search(about) else None


def asked_for_all(asked: str) -> bool:
    """The question about the whole stove was already asked, also when the agent changed a word of it."""
    return bool(re.search(r"\bquantas\b[^?]*\b(?:acend|funciona)", norm(asked)))
