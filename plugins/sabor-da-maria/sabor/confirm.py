"""A question that the code wrote, and her yes to it.

Free speech has more forms than any list, so the rules here know only a plain yes. When she says yes and something more, they stop a number that
the question does not have, and the reader in ``verifier`` says whether the rest changes anything.
"""

from __future__ import annotations

import re

from .ledger import BUDGET
from .text import norm, numbers_in, plain_speech

ASK = "Está certo?"
_YES = set(
    "sim isso certo certa certinho certinha exato exatamente correto correta confirmo confirmado perfeito beleza blz ok okay claro positivo".split()
)
_YES_ALONE = {
    "e",
    "ta",
    "foi",
    "pode",
    "pode sim",
    "ta bom",
    "tudo bem",
    "pode anotar",
    "pode guardar",
    "pode salvar",
    "e sim",
    "foi sim",
    "esta",
    "com certeza",
    "confere",
    "claro que sim",
}
_OPENS_WITH_YES = re.compile(
    rf"(?:{'|'.join(sorted(phrase for phrase in _YES_ALONE if ' ' in phrase or phrase == 'confere'))})\b"
)
_BESIDE_A_YES = set(
    "e eh ta esta tudo bem bom mesmo foi pode anotar anota guardar guarda salvar salva senhora senhor obrigada obrigado brigada querida ai"
    " viu ne ah opa oi maria dona com certeza por favor muito amor continuar moca moco".split()
)
PLAIN_YES = frozenset(_YES)
YES_WORDS = _YES | _BESIDE_A_YES
_OPENING = "Anotei assim:"
_NUMBERED = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)


def question(lines: list[str]) -> str:
    return "\n".join([_OPENING, *(f"- {line}" for line in lines), "", ASK])


def was_asked(asked: str, wanted: str) -> bool:
    """She read this whole question, last in the message and alone. Bold, bullets, numbered lines, line breaks and a kind word before it do not matter."""
    return _sent(asked, wanted) and not number_before(asked, wanted)


def _sent(asked: str, wanted: str) -> bool:
    asked = _NUMBERED.sub("", asked)
    _, found, after = norm(asked).rpartition(norm(wanted))
    return bool(found) and not after.strip() and asked.count("?") == 1


def number_before(asked: str, wanted: str) -> bool:
    """The question was sent whole, but after a number that is not in it, so her yes may be to that number."""
    before = norm(_NUMBERED.sub("", asked)).rpartition(norm(wanted))[0]
    return _sent(asked, wanted) and bool(re.search(r"\d", before))


def is_question(asked: str) -> bool:
    return norm(_OPENING) in norm(asked) and norm(asked).endswith(norm(ASK))


def before_question(asked: str) -> str:
    """What the agent wrote before the question. Without its opening in plain sight, nothing."""
    parts = re.split(r"anotei\s+assim", asked, maxsplit=1, flags=re.IGNORECASE)
    return parts[0] if len(parts) == 2 else ""


# "Não tira nada dos R$ 80,00", "não mexe nos meus 80 reais": the shopping money that both know. "O gás tá nos 80 reais" is a price.
_SHOPPING_MONEY = re.compile(
    r"\b(?:(?:tira|desconta|mexe)\w*\s+(?:(?:em\s+)?nada\s+|mais\s+)?[dn]os|(?:sai|sair|saiu)\s+(?:mais\s+)?dos|(?:entra|entrar)\s+nos)"
    rf"\s+(?:(?:meus|seus|teus)\s+)?(?:r\$\s*{BUDGET:.0f}(?:,00)?|{BUDGET:.0f}(?:,00)?\s+reais)(?![,.]?\d)",
    re.IGNORECASE,
)


def only_yes(message: str) -> bool:
    """A yes and nothing else. "Sim, mas vem 50" changes something, and so may any word that is not in the lists."""
    words = norm(plain_speech(message)).split()
    if "?" in message or not words:
        return False
    if " ".join(words) in _YES_ALONE:
        return True
    return bool(_YES & set(words)) and set(words) <= _YES | _BESIDE_A_YES


def may_be_yes(message: str, asked: str) -> bool:
    """There is a yes in it and no number that she did not read in the question. Only then it is worth asking the reader."""
    said = norm(plain_speech(message))
    yes = _YES & set(said.split()) or _OPENS_WITH_YES.match(said)
    return bool(yes) and set(numbers_in(message)) <= set(numbers_in(asked))


def costs_may_be_yes(message: str, asked: str) -> bool:
    """The same, for the kitchen costs, where a word about the shopping money is no new number. Only for a yes that the reader still has to hear."""
    return may_be_yes(_SHOPPING_MONEY.sub(" ", message), asked)
