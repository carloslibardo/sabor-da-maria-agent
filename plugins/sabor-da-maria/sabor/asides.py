"""What she says around an answer about her purchases, and that changes nothing in it.

"Isso mesmo! Quanto sobra dos 80?" is a yes and a question about her money. Read as one thing, the "?" and the 80 hide the yes, and she is asked
the same question for ever.
"""

from __future__ import annotations

import re

_LEFT = r"(?:sobr(?:a|am|ou)|rest(?:a|am|ou)|tenho|temos|(?:d[aá] (?:para|pra)|posso|(?:para|pra)) (?:eu )?gastar)"
_LEAD = (
    r"(?:\b(?:mas|agora|e|ent[aã]o|a[ií])\b[,\s]*)*"
    r"(?:(?:voc[eê] |vc )?(?:ainda )?n[aã]o me (?:disse|falou)\s+|(?:pode )?me (?:diz|diga|dizer|fala|fale|falar|conta)(?: logo)?[,:\s]+"
    r"|(?:eu )?(?:quero|queria) saber\s+)?"
)
# What could change the account: with one of these in it, the question is not only about her money.
_CHANGES = re.compile(
    r"\b(?:se|compr\w+|devolv\w+|peg\w+|trou\w+|troc\w+|pag\w+|mais|menos|outr[oa]s?|pacot\w+|caix\w+|embalag\w+)\b", re.I
)
_ASIDES = [
    re.compile(rf"[,;\s]*{_LEAD}\bquanto\b(?P<rest>[^.!?\n]*?\b{_LEFT}\b(?:[^.!?\n]|\.(?=\d))*)(?P<end>[.!?]*)", re.I),
    re.compile(
        r"[,;\s]*(?:\be )?(?:\beu )?\b(?:tinha|tenho) (?:s[oó] )?(?:r\$ ?)?\d+(?:,\d+)?(?: reais)? (?:para|pra) (?:eu )?gastar\b(?P<end>[.!?]*)",
        re.I,
    ),
    re.compile(r"\b(?:voc[eê] )?(?:pode|consegue) me (?:falar|dizer)(?P<end>\?+)", re.I),
    re.compile(r"[,;\s]*(?:\be )?\bn[aã]o precisa (?:me )?perguntar(?: (?:de novo|mais|outra vez))*(?P<end>[.!?]*)", re.I),
]
_ALREADY_SAID = re.compile(
    r"\b(?:eu )?j[aá] (?:te |lhe )?(?:falei|disse|respondi|confirmei)\b(?: que\b)?(?P<yes> sim\b)?(?: (?:\w+) vezes)?:?", re.I
)


def without(message: str) -> str:
    """Her message with only what speaks of the purchase. When nothing else is left, the message as it came."""
    kept = message
    for aside in _ASIDES:
        kept = aside.sub(_cut, kept)
    kept = _ALREADY_SAID.sub(lambda found: found["yes"] or "", kept)
    return kept.strip() if re.search(r"\w", kept) else message


def _cut(found: re.Match) -> str:
    if _CHANGES.search(found.groupdict().get("rest") or ""):
        return found[0]
    return ". " if found["end"] else " "
