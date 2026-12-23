"""What she says around an answer about her purchases, and that changes nothing in it.

"Isso mesmo! Quanto sobra dos 80?" is a yes and a question about her money. Read as one thing, the "?" and the 80 hide the yes, and she is asked
the same question for ever.

Something is set apart only when every word of it is known here. One other word, a number that is not the budget, or the name of an item, and it
stays: "quanto sobra com o requeijão que levei?" tells a purchase.
"""

from __future__ import annotations

import re

from .ledger import BUDGET
from .proof import sentences
from .text import norm

_MONEY = "sobra sobram sobrou resta restam restou saldo"
_KNOWN = set(
    f"{_MONEY} quanto qual tenho tem temos falta gastar posso podemos dinheiro reais r limite orcamento"
    " eu a gente voce vc o os do dos no na de da pra para pro ate ainda ja agora entao hoje e mas ai so total disponivel livre"
    " me diz diga dizer fala fale falar conta contar logo pode quero queria saber disse falou moca moco querida amiga por favor mesmo meu"
    " que mim alguma coisa proximo prato".split()
)
# With these words only, it is a question about her money.
_ABOUT_MONEY = re.compile(
    rf"\b(?:{'|'.join(_MONEY.split())})\b|\bquanto\b.*\b(?:tenho|tem|temos|falta|gastar|gastei|gastamos|dinheiro)\b|\b(?:tenho|tem) dinheiro\b"
    rf"|\b(?:tinha|tenho) (?:r )?{int(BUDGET)} (?:reais )?(?:para|pra) (?:eu )?gastar\b|\bpassei dos (?:r )?{int(BUDGET)}\b|\bja gastei tudo$"
)
# Known only in this place: the budget as the budget, "gastei" after "quanto", and "não me disse". "Gastei 80" alone is a purchase.
_IN_PLACE = re.compile(
    rf"\bnao me (?=disse|falou)|\bquanto (?:eu |ja |a gente |ainda )*(?:gastei|gastamos)\b|\bdos (?:meus )?(?:r )?{int(BUDGET)}\b"
    rf"|\b(?:tinha|tenho) (?:so )?(?:r )?{int(BUDGET)} (?:reais )?(?=(?:para|pra) (?:eu )?gastar)"
    rf"|\bpassei dos (?:r )?{int(BUDGET)}\b|\bja gastei tudo$|(?<=falta )(?:para|pra|pros) (?:chegar (?:em|aos|nos) )?(?:os )?(?:r )?{int(BUDGET)}\b"
)
_OTHER_TALK = re.compile(
    r"(?:voce )?(?:pode|consegue) me (?:falar|dizer|contar)|(?:e )?nao precisa (?:me )?perguntar(?: de novo| mais| outra vez)*"
    r"|(?:(?:e|mas|agora|entao) )*(?:me (?:diz|diga|fala|fale|conta|responde)(?: logo)?|agora|ai)|(?:e )?(?:vamos|pode|podemos) (?:continuar|seguir)|(?:e )?(?:vamos )?(?:para |pro |pra )?o? ?proximo(?: prato)?"
)
# "Dá pra comprar o arroz ainda?" is about something that she has not bought.
_MAY_I_BUY = re.compile(
    r"(?:e |mas |entao )?(?:ainda |agora )?"
    r"(?:(?:da|vai dar|tenho dinheiro|sobra dinheiro) (?:para|pra|pro)(?: (?:comprar|levar|pegar|fazer))?|(?:posso|consigo) (?:comprar|levar|pegar|fazer))"
    r" (?:(?:o|a|os|as|um|uma) )?(?!que\b|ja\b)[a-z]+(?: (?:ainda|tambem|agora|hoje))*"
)
_ALREADY_SAID = re.compile(
    r"\b(?:eu )?j[aá] (?:te |lhe )?(?:falei|disse|respondi|confirmei)\b(?: que\b)?(?P<yes> sim\b)?(?: \w+ vezes)?:?",
    re.IGNORECASE,
)
_PIECES = re.compile(r"(,(?!\d)|;)")


def without(message: str) -> str:
    """Her message with only what may speak of the purchase. When nothing else is left, the message as it came."""
    kept = []
    for sentence in sentences(_ALREADY_SAID.sub(lambda found: found["yes"] or "", message)):
        pieces = [p for p in _PIECES.split(sentence[1]) if not _PIECES.fullmatch(p)]
        left = [_without_the_end(piece) for piece in pieces]
        words = ", ".join(p.strip() for p in left if re.search(r"\w", p))
        asks = "?" in sentence[2] and _cut_at_the_end(pieces, left)
        if words:
            kept.append(words + (". " if asks else sentence[2] or ""))
    return " ".join(k.strip() for k in kept) or message


def _cut_at_the_end(pieces: list[str], left: list[str]) -> bool:
    """The "?" was of what is gone."""
    return bool(pieces) and left[-1] != pieces[-1]


def _without_the_end(piece: str) -> str:
    """Without its longest end that is all about her money: "sim, comprei e quanto sobra" keeps "sim, comprei"."""
    said = norm(piece)
    if _OTHER_TALK.fullmatch(said) or _MAY_I_BUY.fullmatch(said):
        return ""
    words = piece.split()
    for start in range(len(words)):
        end = norm(" ".join(words[start:]))
        if set(_IN_PLACE.sub(" ", end).split()) <= _KNOWN and _ABOUT_MONEY.search(end):
            return " ".join(words[:start])
    return piece
