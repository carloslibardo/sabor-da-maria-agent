"""How many burners she uses is not how many she can use, and having 4 is not lighting the 4 together.

Asked how many she can use at the same time, she may answer for the dish they were talking about: "tem 4 bocas, e eu uso 2 delas". A limit of 2
hides the dishes that need 3, so the agent asks for the number once more, about the whole stove. The number is proved as any other, with two
additions about lighting them together: a denial of it is refused, and in a plain answer "ao mesmo tempo" is not taken for the time to cook.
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
# A denial of lighting them together, and nothing else: "sem problemas", "nunca falhou" and "batedeira não" are about another matter.
_NEVER = r"(?:nao|nunca|nem|jamais|quase|rar[ao]|raramente|evit\w+|sem|dificil\w*|complicad\w*|impossivel|pouc\w+|as vezes|de vez em quando)"
_AROUND = (
    rf"(?:{_COUNT}|as|todas|elas|bocas?|so|tudo|sempre|eu|ser|usar|uso|usei|usava|acender|acendo|acendi|acendem|funcionam|ligo|ligar|da|para"
    r"|pra|consigo|posso|mesmo|moca|muito|bem)"
)
_DENIED = re.compile(rf"(?:\b{_AROUND}\b|\s)*\b{_NEVER}\b(?:\b(?:{_AROUND}|{_NEVER})\b|\s)*")
_ALONE = re.compile(rf"{_NEVER}(?: {_NEVER}| sempre| mesmo| usei| uso| acendi| demais)*")
_ONLY = re.compile(rf"\b(?:so|somente|apenas|maximo|ate) (?:as |umas )?{_COUNT}\b")
_BURNERS = re.compile(rf"\b{_COUNT}(?= bocas?\b| delas\b| acend| funciona| peg| {_TOGETHER}|$)")
# The words of a plain answer. Any other word leaves the whole message to the proof, as it was written.
_PLAIN = re.compile(
    rf"(?:\b(?:{_COUNT}|as|e|todas|elas|bocas?|do|meu|fogao|sao|tem|tenho|eu|da|para|pra|consigo|posso|uso|usar|acender|acendo|acendem|funcionam|pegam|sim"
    r"|moca|tudo|bem|sem problemas?|sem duvida)\b|\s)*"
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
    if any(number_word(m[1]) == value for c in clauses for m in _ONLY.finditer(c)):
        return False  # "só 2, todas juntas não dá"
    for here, after in zip(clauses, [*clauses[1:], ""], strict=False):
        rest, found = re.subn(rf"\b{_TOGETHER}\b", " ", here)
        if found and (_DENIED.fullmatch(rest) or _ALONE.fullmatch(after)):  # "nunca juntas", or "juntas, nunca"
            return True
    return False


def without_together(message: str) -> str:
    """Her words without "ao mesmo tempo", which elsewhere is about the time to cook. Only when all of it is a plain answer with one number."""
    rest = re.sub(rf"\b{_TOGETHER}\b", " ", norm(re.sub(r"\?", " perguntou ", message)))
    counts = {number_word(m[1]) for m in re.finditer(rf"\b{_COUNT}\b", rest)}
    return _AS_WRITTEN.sub("", message) if len(counts) == 1 and _PLAIN.fullmatch(rest) else message


def _clauses(text: str) -> list[str]:
    parts = (norm(p) for p in re.split(r"[.!?;,\n]+", text))
    return [c for p in parts for part in _CLAUSE.split(p) if (c := " ".join(part.split()))]
