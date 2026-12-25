"""How many burners she uses is not how many she can use.

Asked how many she can use at the same time, she may answer for the dish they were talking about: "tem 4 bocas, e eu uso 2 delas". A limit of 2
hides the dishes that need 3, so the agent asks once about the whole stove. What she answers to that is the number.
"""

from __future__ import annotations

import re

from .confirm import PLAIN_YES, YES_WORDS
from .proof import number_word
from .text import norm, plain_speech

_ALL_OF = "Dá para usar as {} bocas ao mesmo tempo?"
_HOW_MANY = "Quantas bocas o seu fogão tem, e todas acendem ao mesmo tempo?"
_COUNT = r"(\d+|uma|duas|tres|quatro|cinco|seis)"
_ASKED_ALL = re.compile(rf"\bda para usar as {_COUNT} bocas ao mesmo tempo\b")
_HAS = re.compile(rf"\b{_COUNT} bocas\b|\bfogao (?:tem|de|e de) {_COUNT}\b")
_USES = re.compile(
    rf"\b(?:uso|costumo usar|vou usar)\s+(?:umas\s+|as\s+)?{_COUNT}\b(?!\s+(?:horas?|minutos?|vez|vezes|kg|g|quilos?|panelas?))"
)
_ALL = re.compile(r"\btodas\b")
# A limit or a defect: then the smaller number is the answer.
_LIMIT = re.compile(
    r"\b(?:so|somente|apenas|maximo|nem|nao|menos|quebr\w*|entup\w*|estrag\w*|queim(?:ou|ad\w*)|frac[ao]s?|ruim|ruins|outras?|resto)\b"
)

_BUT = re.compile(r"\b(?:mas|porem|so que|depende|as vezes|acho|talvez)\b")
_YES_TO_USE = {"da", "dao", "consigo", "posso", "todas"}
_BESIDE = set(
    "para pra usar as bocas elas funcionam acendem juntas ao mesmo tempo sem problema tranquilo tranquilamente eu".split()
)


def ask_about_all(message: str, asked: str, value: int | None, proved: bool) -> str:
    """The question about the whole stove, or nothing when she already gave a limit, said no smaller number, or was already asked this.

    When her words prove more burners than she uses, "todas funcionam" beside a recipe that takes 2, there is nothing to ask.
    """
    if _ASKED_ALL.search(norm(asked)) or norm(_HOW_MANY) in norm(asked):
        return ""
    sentences = [norm(s) for s in re.split(r"[.!?;\n]+", message)]
    about = " ".join(s for s in sentences if re.search(r"\b(?:bocas?|fogao)\b", s) or _USES.search(s))
    uses = [number_word(n) for n in _USES.findall(about)]
    if not uses or _LIMIT.search(about) or (proved and value is not None and value > min(uses)):
        return ""
    has = [n for n in (number_word(m[1] or m[2]) for m in _HAS.finditer(about)) if n is not None and n > min(uses)]
    if has:
        return _ALL_OF.format(max(has))
    return _HOW_MANY if _ALL.search(about) else ""


def yes_to_all(message: str, quote: str, asked: str) -> int | None:
    """The number in "Dá para usar as 4 bocas ao mesmo tempo?", when a sentence of hers is a yes and nothing else, and no limit is anywhere."""
    question = _ASKED_ALL.search(norm(asked))
    if not question or "?" in message or _LIMIT.search(norm(message)) or _BUT.search(norm(message)):
        return None
    allowed = YES_WORDS | _YES_TO_USE | _BESIDE | {question[1]}
    for sentence in re.split(r"[.!;\n]+", message):
        words = set(norm(plain_speech(sentence)).split())
        quoted = norm(quote).strip(" .!") in norm(sentence) or norm(sentence).strip() in norm(quote)
        if quoted and words & (PLAIN_YES | _YES_TO_USE) and words <= allowed:
            return number_word(question[1])
    return None
