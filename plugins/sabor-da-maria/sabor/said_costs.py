"""What she said about one kitchen cost, apart from everything else in the same message.

"O botijão foi 120 e a luz eu não sei" holds a price and a doubt, and they belong to different things. Each piece of the message goes
to the cost it names. What names no cost belongs to the question she is answering.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace
from decimal import Decimal

from . import proof
from .text import norm, plain_speech

PACKAGING, GAS, ENERGY = "embalagem", "gas", "energia"
OTHER = "outro"
FUELS = ("gas", "eletrico")

_BOXES = (
    r"caix\w+ de (?:papelao|isopor|pizza|entrega)|caix(?:as?|inhas?)(?! de\b)|sac(?:os?|quinhos?) de (?:papel|plastico|entrega)"
)
PACKS = (
    r"embala\w*|marmit\w*|potes?|potinhos?|sacol\w*|bandej\w*|tampas?|quentinha\w*|isopor|copos?|copinhos?|talher\w*|lacres?"
    rf"|{_BOXES}|sac(?:os?|quinhos?)(?! de\b)|saquinhos?(?! de (?!papel|plastico))"
)
_ABOUT = {
    PACKAGING: PACKS,
    GAS: r"gas|botij\w*|bujao",
    ENERGY: r"energia|luz|kwh|kilowatt\w*|quilowatt\w*|tarifa|eletricidade",
}
_NEUTRAL = (
    "pacote pct caixa conta cento unidade valor preco total mes ultimo ultima kit fardo quilo cada compra que nao eu ele ela isso tudo "
    "primeiro primeira segundo segunda vez nota recibo grande pequeno pequena medio media meu minha mercado loja"
).replace(" ", "|")
_COSTS = r"(?:foi|foram|custou|custaram|custa|custam|saiu|sai|e|ta|esta)"
_ANOTHER_THING = rf"(?<=\b[oa] )(?!(?:{_NEUTRAL})\b)[a-z]+(?= (?:d[eo] \w+ )?{_COSTS}\b)|(?<=\b[oa]s )(?!(?:{_NEUTRAL})\b)[a-z]+(?= (?:d[eo] \w+ )?{_COSTS}\b)"
_JOINT = re.compile(r",(?!\d)|[;(]|(?<!\w)(?:e|mas|ja)(?!\w)")
_POINTS = re.compile(r"\b(?:[oa]s?|n[oa]s?|d[oa]s?|pel[oa]s?|meus?|minhas?)\b")
_PAID = re.compile(r"\b(?:foi|foram|paguei|pagamos|pago|comprei|custou|custaram|saiu|veio|deu)\b")
_IF = re.compile(r"\bse\b.*\b(?:custa\w*|fosse|for|subi\w*|chega\w*|paga\w*)\b")
_SOMEBODY = re.compile(
    r"\b(?:vizinh[oa]|irma|irmao|mae|sogra|cunhada|comadre|tia|amiga|prima|colega)\b.*\b(?:pag\w+|compr(?:a|ou))\b"
    r"|\b(?:dizem|ouvi (?:dizer|falar)|vi na internet)\b"
)
_DOUBT = re.compile(r"\b(?:nao sei|sei la|sera|nao tenho certeza|nao lembro|acho|chuto|talvez|deve ser|depende)\b")
_WITHOUT_PART = re.compile(r"\bsem (?:tampas?|divis\w+|al[cç]as?|marca|logo\w*|estampa|impress\w+)\b", re.IGNORECASE)
_CENTS = re.compile(r"((?:\w+ e )?\w+)\s+centavos?\b", re.IGNORECASE)
_EACH = re.compile(r"\b(?:cada|(?:a|por) unidade|por (?:marmita|porcao|pote|sacola)|a unitaria)\b")
_STOPS = re.compile(
    r"\bnao (?:\w+ ){0,2}?(?:us\w+|quero|compr\w+|precis\w+|vai|vou|leva)\b|\b(?:parei|desisti|tira|tirei|tirar|esquece|cancel\w+)\b"
)

_COOKERS = r"forno|fogao|cooktop|fogareiro|boca|bocas|conta|botij\w*|chuveiro|geladeira|air ?fryer|panela"
_FUEL = {
    "gas": r"(?:a|de|no|com|ao|usa|gasta|pega) gas\b|^(?:e |eh |so |sim |mesmo )*gas(?: mesmo)?$",
    "eletrico": r"\beletric[oa]s?\b|\b(?:na|de) tomada\b|\b(?:na|usa|gasta) (?:luz|energia|eletricidade)\b|^(?:e |eh |so |sim )*(?:luz|energia)$",
}
_NOT_HER_OVEN = re.compile(
    r"\b(?:quero|queria|comprar|penso|pensando|tinha|antes|era|antigo|se|dele|dela|vizinh[oa]|irma|irmao|mae|sogra|cunhada|tia|amiga)\b"
)
_NO_OVEN = re.compile(r"\bnao (?:\w+ )?(?:tenho|temos|uso|tem)\b(?: \w+)? forno\b(?! (?:a gas|eletric))|\bsem forno\b")


@dataclass(frozen=True)
class _Piece:
    kind: str  # empty when it names no cost
    raw: str
    question: bool


# ----------------------------------------------------------------------- the costs


def about(heard: proof.Heard, kind: str) -> tuple[proof.Heard, str]:
    """Only what she said of this cost, ready for the price rules. The second value says why there is nothing to read."""
    pieces, asked = _pieces(heard.message), _pieces(heard.asked)
    asked_kinds = {p.kind for p in asked if p.kind in _ABOUT}
    named = {p.kind for p in pieces if p.kind}
    alone = named == {kind} or (not named and kind in asked_kinds)
    mine = [p for p in pieces if p.kind == kind or (not p.kind and (alone or kind in asked_kinds))]
    if not mine or not (kind in named or kind in asked_kinds):
        return heard, "other"
    kept = [p.raw for p in mine if not _not_a_fact(p)]
    if not kept:
        return heard, "not a fact"
    question = heard.asked if asked_kinds <= {kind} else ". ".join(p.raw for p in asked if p.kind == kind)
    return replace(heard, message=_cents(_WITHOUT_PART.sub(" ", ". ".join(kept))), asked=question), ""


def swapped(text: str, price: Decimal, units: int) -> bool:
    """The number of units taken for the price, or the other way round: "100 marmitas" is no price, "35 reais" is no count."""
    plain = _fold(text)

    def every(number: str, around: str) -> bool:
        spots = list(re.finditer(rf"(?<![\d,.]){number}(?![\d]|[.,]\d)", plain))
        return bool(spots) and all(re.match(around, plain[m.end() :]) or plain[: m.start()].endswith("r$ ") for m in spots)

    counts = rf"\s+(?:{PACKS}|unidades?|un)\b"
    price_is_a_count = price == price.to_integral() and all(
        re.match(counts, plain[m.end() :]) for m in re.finditer(rf"(?<![\d,.]){price.to_integral():f}(?!\d|[.,]\d)", plain)
    )
    has_price = bool(re.search(rf"(?<![\d,.]){price.to_integral():f}(?!\d|[.,]\d)", plain))
    return (has_price and price_is_a_count) or every(str(units), r"\s*(?:reais|real|contos?)\b")


def each(text: str) -> bool:
    return bool(_EACH.search(norm(text)))


def cylinder(text: str) -> set[Decimal]:
    """The sizes she named, in kilos: "de 8 kg", "P45"."""
    sizes = {f.value for f in proof.figures(text) if f.unit.startswith(("kg", "quilo", "kilo"))}
    return sizes | {Decimal(m) for m in re.findall(r"\bp ?(\d{1,2})\b", norm(text))}


def stopped(heard: proof.Heard, name: str) -> bool:
    """She said that she no longer uses this packaging, or gave up buying it."""
    word = main_word(name)
    pieces = [p for p in _pieces(heard.message) if not p.question]
    names = any(word in _fold(p.raw) for p in pieces) or (
        word in _fold(heard.asked) and not any(p.kind in _ABOUT for p in pieces)
    )
    return names and any(_STOPS.search(norm(p.raw)) for p in pieces if word in _fold(p.raw) or not p.kind)


def main_word(name: str) -> str:
    """What the packaging is: "marmita com tampa" and "marmitex" are the same thing, "tampa da marmita" is another one."""
    found = re.search(rf"\b(?:{PACKS})\b", _fold(name))
    word = found[0].split()[0] if found else _fold(name).strip()
    return word.rstrip("s")[:6]


def packaging_name(text: str) -> str:
    found = re.search(rf"\b(?:{PACKS})\b", _fold(text))
    return text[found.start() : found.end()].lower() if found else ""


# ------------------------------------------------------------------------ the oven


def oven_fuels(heard: proof.Heard) -> tuple[set[str], str]:
    """The kinds of oven she said she has. The second value says why the answer proves nothing."""
    asked = _fold(heard.asked)
    about_oven = bool(re.search(r"\bforno\b", asked))
    subject = "forno" if about_oven else ""
    found: set[str] = set()
    for clause in proof.clauses(heard.message):
        words = clause.words
        places = [(m.start(), m[0]) for m in re.finditer(rf"\b(?:{_COOKERS})\b", words)]
        if clause.question or _DOUBT.search(words) or _NOT_HER_OVEN.search(words):
            subject = places[-1][1] if places else subject
            continue
        if _NO_OVEN.search(words):
            return set(), "no oven"
        for fuel, pattern in _FUEL.items():
            for match in re.finditer(pattern, words):
                before = [name for start, name in places if start < match.start()]
                after = [name for start, name in places if start >= match.end()]
                owner = before[-1] if before else subject or (after[0] if after else "")
                if not before and after and re.match(r"^ ?(?:[oe] )?(?:o )?(?:meu )?forno\b", words[match.end() :]):
                    owner = "forno"
                if owner == "forno" and not _denied(words, match):
                    found.add(fuel)
        subject = places[-1][1] if places else subject
    if not found and about_oven and _agrees(heard):
        named = {fuel for fuel, pattern in _FUEL.items() if re.search(pattern, norm(_last_question(heard.asked)))}
        found = named if len(named) == 1 else set()
    return found, ""


def _agrees(heard: proof.Heard) -> bool:
    words = norm(plain_speech(heard.message))
    return bool(re.match(r"^(?:sim|e|eh|isso|e sim|isso mesmo|exato|uhum|aham)\b", words)) and not (
        _DOUBT.search(words) or re.search(r"\bnao\b", words) or "?" in heard.message or len(words.split()) > 4
    )


def _last_question(asked: str) -> str:
    return next((m[1] for m in reversed(list(proof.sentences(asked))) if "?" in m[2]), "")


def _denied(words: str, match: re.Match) -> bool:
    before, after = words[: match.start()], words[match.end() :]
    return bool(re.search(r"\bnao (?:\w+ ){0,3}$", before) or re.match(r"^ nao\b", after))


# ----------------------------------------------------------------- reading a message


def _pieces(text: str) -> list[_Piece]:
    """The message cut where it starts to talk about another thing."""
    found = []
    for match in proof.sentences(plain_speech(text)):
        raw = unicodedata.normalize("NFC", match[1])
        plain, question = _fold(raw), "?" in match[2]
        marks = _marks(plain)
        cuts = []
        for i, (start, _, _) in enumerate(marks):
            floor = marks[i - 1][1] if i else 0
            cuts.append(_where_it_starts(plain, floor, start) if i else _where_it_starts(plain, 0, start, first=True))
        edges = [0, *cuts, len(raw)]
        kinds = ["", *(kind for _, _, kind in marks)]
        found += [
            _Piece(kind, raw[a:b], question)
            for kind, a, b in zip(kinds, edges, edges[1:], strict=False)
            if raw[a:b].strip(" ,;(")
        ]
    return found


def _marks(plain: str) -> list[tuple[int, int, str]]:
    spots = [(m.start(), m.end(), kind) for kind, words in _ABOUT.items() for m in re.finditer(rf"\b(?:{words})\b", plain)]
    taken = {i for start, end, _ in spots for i in range(start, end)}
    spots += [(m.start(), m.end(), OTHER) for m in re.finditer(_ANOTHER_THING, plain) if m.start() not in taken]
    marks: list[tuple[int, int, str]] = []
    for spot in sorted(spots):
        if marks and marks[-1][2] == spot[2]:
            marks[-1] = (marks[-1][0], spot[1], spot[2])
        else:
            marks.append(spot)
    return marks


def _where_it_starts(plain: str, floor: int, mark: int, first: bool = False) -> int:
    """In "foi 120 e 35 no pacote de marmita" the second price comes before its name: the cut goes to the joint."""
    for joint in reversed(list(_JOINT.finditer(plain, floor, mark))):
        between = plain[joint.end() : mark]
        if _inside_a_number(plain, joint):
            continue
        if not between.strip() or _POINTS.search(between):
            return joint.end()
    return 0 if first else mark


def _inside_a_number(plain: str, joint: re.Match) -> bool:
    if joint[0] != "e":
        return False
    sides = plain[: joint.start()].split()[-1:] + plain[joint.end() :].split()[:1]
    return len(sides) == 2 and all(proof.number_word(side) is not None for side in sides)


def _not_a_fact(piece: _Piece) -> bool:
    words = norm(piece.raw)
    return bool((piece.question and not _PAID.search(words)) or _IF.search(words) or _SOMEBODY.search(words))


def _cents(text: str) -> str:
    def written(match: re.Match) -> str:
        values = [v for v in proof.numbers(match[1]) if 0 < v < 100]
        if not values or re.search(r"\brea(?:is|l)\b", match[1]):
            return match[0]
        return f"R$ {max(values) / 100:.2f}".replace(".", ",")

    return _CENTS.sub(written, text)


def _fold(text: str) -> str:
    """Lower case and without accents, one character for each character, so that a position is valid in both texts."""
    return "".join(unicodedata.normalize("NFD", c)[0].lower()[:1] for c in unicodedata.normalize("NFC", text))
