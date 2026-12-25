"""How many burners she uses is not how many she can use, and having 4 is not lighting the 4 together.

Asked how many she can use at the same time, she may answer for the dish they were talking about: "tem 4 bocas, e eu uso 2 delas". A limit of 2
hides the dishes that need 3, so the agent asks for the number once more, about the whole stove. The proof of the number is the same as always.
"""

from __future__ import annotations

import re

from .proof import number_word
from .text import norm

QUESTION = "Contando todas, quantas bocas do seu fogão acendem juntas?"
_COUNT = r"(\d+|uma|duas|tres|quatro|cinco|seis)"
_HAS = re.compile(rf"\b{_COUNT} bocas\b|\bfogao (?:tem|de|e de) {_COUNT}\b")
_USES = re.compile(
    rf"\b(?:uso|costumo usar|vou usar) (?:sempre |umas |as )*{_COUNT}\b"
    r"(?= bocas?\b| delas\b| nes[st][ea]\b| ao mesmo tempo\b| juntas\b| sem problema\b|$)"
)
_ALL = re.compile(r"\btodas\b")
# A limit, a defect, a reason, or another stove: then the smaller number is the answer.
_LIMIT = re.compile(
    r"\b(?:so|somente|apenas|maximo|nem|nao|mas|por|porque|pois|ja que|senao|menos|tirando|exceto|economi\w*|quebr\w*|entup\w*|enferruj\w*"
    r"|estrag\w*|queim(?:ou|a|ad\w*)|parou|pararam|pif\w*|defeito|falh\w*|vaza\w*|frac[ao]s?|ruim|ruins|outras?|resto|pede|precisa|irma|vizinha"
    r"|mae|filha|sogra)\b"
)

_TOGETHER = r"(?:ao mesmo tempo|juntas|de uma (?:so )?vez(?: so)?)"
_AS_WRITTEN = re.compile(r"\s*\b(?:ao mesmo tempo|juntas|de uma (?:s[oó] )?vez(?: s[oó])?)\b", re.IGNORECASE)
_CLAUSE = re.compile(r"[.!?;,\n]+|\b(?:mas|porem|e)\b")
_SURE = re.compile(
    r"\bnao (?:da|tem|ha|vejo|e) (?:nenhum )?(?:problema|erro)(?: nenhum)?\b|\bsem (?:nenhum )?problema(?: nenhum)?\b"
)
_DENIES = re.compile(
    r"\b(?:nao|nunca|nem|jamais|quase|rar[ao]|raramente|evit\w+|sem|dificil\w*|complicad\w*|pouc\w+|as vezes|de vez em quando)\b"
)
# "Não uso mais de 2 juntas" and "as outras não acendem juntas" explain the smaller number.
_THE_REST = re.compile(r"\b(?:mais|outras?|resto)\b")
_BURNERS = re.compile(rf"\b{_COUNT}(?= bocas?\b| delas\b| acend| funciona| peg| {_TOGETHER}|$)")
# The words of a plain answer. Any other word leaves the whole message to the proof, as it was written.
_PLAIN = re.compile(
    rf"(?:\b(?:{_COUNT}|as|e|todas|elas|bocas?|do|meu|fogao|sao|tem|tenho|eu|da|para|pra|consigo|posso|uso|usar|acender|acendo|acendem|funcionam|pegam|sim"
    r"|moca|tudo|bem)\b|\s)*"
)


def only_uses(message: str) -> int | None:
    """How many she says she uses, when she has more burners than that and gives no reason for the smaller number."""
    sentences = [norm(s).strip() for s in re.split(r"[.!?;\n]+", message)]
    uses = [number_word(m[1]) for s in sentences for m in _USES.finditer(s)]
    if not uses:
        return None
    about = " ".join(s for s in sentences if re.search(r"\b(?:bocas?|fogao)\b", s) or _USES.search(s))
    fewest = min(uses)
    more = any((number_word(m[1] or m[2]) or 0) > fewest for m in _HAS.finditer(about))
    return fewest if (more or _ALL.search(about)) and not _LIMIT.search(about) else None


def not_together(message: str, value: int) -> bool:
    """She has that many and does not light them at once: "as 4, só não juntas", or "tem 4 bocas, uso 2 juntas"."""
    clauses = _clauses(message)
    at_once = {number_word(m[1]) or 0 for c in clauses if re.search(rf"\b{_TOGETHER}\b", c) for m in _BURNERS.finditer(c)}
    if at_once and max(at_once) < value:
        return True
    if any((number_word(m[1]) or 0) > value for c in clauses for m in _BURNERS.finditer(c)):
        return False  # the number is the smaller one that she gave after it
    for here, after in zip(clauses, [*clauses[1:], ""], strict=True):
        if not re.search(rf"\b{_TOGETHER}\b", here):
            continue
        said = f"{here} {after}" if len(after.split()) <= 2 else here  # "As 4 juntas, nunca."
        if _DENIES.search(said) and not _THE_REST.search(said):
            return True
    return False


def without_together(message: str) -> str:
    """Her words without "ao mesmo tempo", which elsewhere is about the time to cook. Only when all of it is a plain answer with one number."""
    rest = re.sub(rf"\b{_TOGETHER}\b", " ", _SURE.sub(" ", norm(re.sub(r"\?", " perguntou ", message))))
    counts = {number_word(m[1]) for m in re.finditer(rf"\b{_COUNT}\b", rest)}
    return _AS_WRITTEN.sub("", message) if len(counts) == 1 and _PLAIN.fullmatch(rest) else message


def _clauses(text: str) -> list[str]:
    parts = (norm(p) for p in re.split(r"[.!?;,\n]+", text))
    return [c for p in parts for part in _CLAUSE.split(_SURE.sub(" ", p)) if (c := " ".join(part.split()))]
