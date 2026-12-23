"""A question that the code wrote, and her yes to it.

Free speech has more forms than any list. A yes to a question that shows every number is a proof that needs only a short list. After the
yes she may tell the same facts again, or ask to see the result. Anything else is a new fact, and it is asked again.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from decimal import Decimal

from .text import norm, parse_decimal, plain_speech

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
_BESIDE_A_YES = set(
    "e eh ta esta tudo bem bom mesmo foi pode anotar anota guardar guarda salvar salva senhora senhor obrigada obrigado brigada querida ai"
    " viu ne ah opa oi maria dona com certeza por favor muito amor continuar moca moco".split()
)
# "Agora me diz quanto sobra por porção depois do gás": what she wants to see, which changes nothing
_WANTS = set(
    "a o e as os da do de das dos por pra para eu me mim agora ja entao depois pode quero saber ver diz diga dizer fala fale falar mostra mostre"
    " mostrar faz faca fazer calcula calcule calcular conta contas quanto que sobra sobrar fica vai lucro porcao prato embalagem marmita gas luz"
    " favor moca moco".split()
)
_RESULT = {"quanto", "conta", "contas", "lucro"}
# "A marmita já tenho, e o botijão de 13 kg foi R$ 120,00": the words around the facts of the question
_TELLS = set(
    "a o e as os um uma eu ja la em casa que de do da com por no na foi esta ta paguei pago custou custa vem valor moca moco".split()
)
_HAS = {"tenho", "casa"}
_CALLED = {"gas": {"gas", "botijao"}, "luz": {"luz", "conta"}}
_COUNTED = {"kg", "quilos", "kwh", "unidades"}
_USUAL, _USUAL_KG = {"comum", "normal"}, Decimal(13)
_ALREADY_HERS = "voce ja tem"
_PACK = re.compile(r"(?:\d+ )?pacotes? com |r \d+(?: \d+)* cada")
_VALUE = re.compile(r"(r\$\s*)?(\d+(?:\.\d{3})*(?:,\d+)?)|([a-z]+)")
_OPENING = "Anotei assim:"
_END = re.compile(r"[.!;](?=\s|$)|\n")
_COMMA = re.compile(r",(?!\d)|\s(?=agora\b)", re.IGNORECASE)
_NUMBERED = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)


def question(lines: list[str]) -> str:
    return "\n".join([_OPENING, *(f"- {line}" for line in lines), "", ASK])


def was_asked(asked: str, wanted: str) -> bool:
    """She read this whole question, last in the message and alone. Bold, bullets, numbered lines, line breaks and a kind word before it do not matter."""
    asked = _NUMBERED.sub("", asked)
    before, found, after = norm(asked).rpartition(norm(wanted))
    return bool(found) and not after.strip() and asked.count("?") == 1 and not re.search(r"\d", before)


def is_question(asked: str) -> bool:
    return norm(_OPENING) in norm(asked) and norm(asked).endswith(norm(ASK))


def only_yes(message: str) -> bool:
    """A yes and nothing else. "Sim, mas vem 50" changes something, and so may any word that is not in the lists."""
    words = norm(plain_speech(message)).split()
    if "?" in message or not words:
        return False
    if " ".join(words) in _YES_ALONE:
        return True
    return bool(_YES & set(words)) and set(words) <= _YES | _BESIDE_A_YES


def agrees(message: str, asked: str) -> bool:
    """A yes, and after it only the facts of the question again or a request to see the result. A new fact is not a yes."""
    if only_yes(message):
        return True
    if "?" in message:
        return False
    first, *others = [s for s in _END.split(plain_speech(message)) if norm(s)] or [""]
    lines = _facts(asked)
    names = {word for line in lines for word in line["words"]}

    def wants(part: str) -> bool:
        words = set(norm(part).split())
        return bool(words & _RESULT) and all(word in _WANTS or _one(word) in names for word in words)

    def known(part: str) -> bool:
        return only_yes(part) or wants(part) or _repeats(part, lines)

    return _then(first, only_yes, wants) and all(_then(s, known, wants) for s in others)


def _then(sentence: str, known: Callable[[str], bool], wants: Callable[[str], bool]) -> bool:
    """The sentence is known, or it is up to a comma and the rest asks to see the result."""
    cuts = [(sentence[: c.start()], sentence[c.end() :]) for c in _COMMA.finditer(sentence)]
    return known(sentence) or any(known(before) and wants(after) for before, after in cuts)


def _facts(asked: str) -> list[dict]:
    """What each line of the question is about, and its numbers: money apart from quantities. Lines of the budget are about nothing she tells."""
    facts = []
    for line in asked.splitlines():
        name, _, told = _NUMBERED.sub("", line).partition(":")
        subject = norm(name)
        if subject not in _CALLED and not _PACK.match(norm(told)):
            continue
        values = [(bool(money), parse_decimal(number)) for money, number, _ in _VALUE.findall(_plain(told)) if number]
        facts.append(
            {
                "words": _CALLED.get(subject) or {_one(w) for w in subject.split()} - _TELLS,
                "cost": subject in _CALLED,
                "hers": _ALREADY_HERS in norm(told),
                "money": {value for money, value in values if money},
                "count": {value for money, value in values if not money},
            }
        )
    return facts


def _one(word: str) -> str:
    """The singular: her "marmitas" is the "marmita" of the question."""
    return word if word in _CALLED else word.removesuffix("s")


def _repeats(sentence: str, lines: list[dict]) -> bool:
    """Each number is the one that the question has for the same thing. Of a packaging, only the one she already has can be told again."""
    tokens = [(bool(m), n, w) for m, n, w in _VALUE.findall(_plain(sentence))]
    about, seen = None, []
    for at, (money, number, word) in enumerate(tokens):
        if word:
            named = _named(word, lines)
            if named:
                about = _which(named, {_one(w) for _, _, w in tokens if w})
                if about is None:
                    return False
                seen.append(about)
            elif word in _USUAL:
                if about is None or not about["cost"] or _USUAL_KG not in about["count"]:
                    return False
            elif word not in _TELLS | _HAS | _COUNTED | {"reais", "real", "pacote"}:
                return False
            continue
        after = tokens[at + 1][2] if at + 1 < len(tokens) else ""
        before = tokens[at - 1][2] if at else ""
        counted = (
            not money
            and after not in ("reais", "real")
            and (after in _COUNTED or before in ("de", "com") or _named(after, lines))
        )
        following = _named(after, lines) if counted else []
        line = following[0] if len(following) == 1 else about
        if line is None or parse_decimal(number) not in line["count" if counted else "money"]:
            return False
    return bool(seen) and all(line["cost"] or line["hers"] for line in seen)


def _plain(sentence: str) -> str:
    """No accents and small letters, with the numbers as she wrote them."""
    letters = "".join(c for c in unicodedata.normalize("NFKD", sentence.casefold()) if not unicodedata.combining(c))
    return re.sub(r"(?<=\d)(?=[a-z])", " ", letters)


def _named(word: str, lines: list[dict]) -> list[dict]:
    return [line for line in lines if _one(word) in line["words"]]


def _which(named: list[dict], said: set[str]) -> dict | None:
    """The only thing with this name, or the only one whose whole name she wrote."""
    whole = named if len(named) == 1 else [line for line in named if line["words"] <= said]
    return whole[0] if len(whole) == 1 else None
