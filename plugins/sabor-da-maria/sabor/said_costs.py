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
    "primeiro primeira segundo segunda vez nota recibo grande pequeno pequena medio media meu minha mercado loja de com duzia milheiro "
    "menor maior outro outra redonda quadrada retangular descartavel simples"
).replace(" ", "|")
_COSTS = r"(?:foi|foram|custou|custaram|custa|custam|saiu|sai|e|ta|esta)"
_SPENDING = (
    "frete|entrega|motoboy|agua|internet|aluguel|telefone|gasolina|carne|frango|peixe|arroz|feijao|queijo|creme|leite|ovos?|oleo|batata"
    "|cebola|tomate|macarrao|farinha"
)
_ANOTHER_THING = re.compile(  # "o frango foi 60", "a entrega 10", "frete 12", "60 na carne"
    rf"\b[oa]s? (?P<a>(?!(?:{_NEUTRAL})\b)[a-z]+)(?= (?:d[eo] \w+ )?{_COSTS}\b)"
    rf"|\b[oa]s? (?P<b>(?!(?:{_NEUTRAL})\b)[a-z]+)(?= (?:r\$ ?)?\d)"
    rf"|(?:^|[,;] ?|\be )(?P<c>{_SPENDING})\b(?= (?:r\$ ?)?\d)"
    rf"|\d(?: reais)? (?:n[oa]s?|d[eoa]s?|em) (?:[oa] )?(?P<d>{_SPENDING})\b"
    rf"|\bo (?P<e>mes) passado(?= {_COSTS}\b)"
)
_JOINT = re.compile(r",(?!\d)|[;(]|(?<!\w)(?:e|mas|ja)(?!\w)")
_POINTS = re.compile(r"\b(?:[oa]s?|n[oa]s?|d[oa]s?|pel[oa]s?|meus?|minhas?)\b")
_SPENT = re.compile(r"\d|\breais\b|\b(?:paguei|pago|gastei|gasto|comprei|custou|custa)\b")
_PAID = re.compile(r"\b(?:foi|foram|paguei|pagamos|pago|comprei|custou|custaram|saiu|veio|deu)\b")
_IF = re.compile(r"\bse\b.*\b(?:custa\w*|fosse|for|subi\w*|chega\w*|paga\w*)\b")
_SOMEBODY = re.compile(
    r"\b(?:vizinh[oa]|irma|irmao|mae|sogra|cunhada|comadre|tia|amiga|prima|colega)\b.*\b(?:pag\w+|compr(?:a|ou)|diss\w+|fal(?:a|ou)|acha)\b"
    r"|\b(?:dizem|ouvi (?:dizer|falar)|vi na internet)\b|^(?:na internet|no site)\b"
)
_NOT_KNOWN = re.compile(
    r"\b(?:dev(?:e|ia) (?:ser|estar|custar|dar)|ano passado|entre \d+ e \d+|quer(?:o|ia) pagar|gostaria|vend[oi]|cobr(?:o|ei))\b"
)
_FIXED = re.compile(r"\b(?:errei|me enganei|enganei|na verdade|corrigindo|desculpa|quer dizer|alias)\b")
_DOUBT = re.compile(r"\b(?:nao sei|sei la|sera|nao tenho certeza|nao lembro|acho|chuto|talvez|deve ser|depende)\b")
_WITHOUT_PART = re.compile(r"\bsem (?:tampas?|divis\w+|al[cç]as?|marca|logo\w*|estampa|impress\w+)\b", re.IGNORECASE)
_CENTS = re.compile(r"((?:\w+ e )?\w+)\s+centavos?\b", re.IGNORECASE)
_EACH = re.compile(r"\b(?:cada(?! mes)|(?:a|por) unidade|por (?:marmita|porcao|pote|sacola)|a unitaria)\b")
_PACK = re.compile(rf"\b(?:{PACKS})\b")
_SAME = {"quenti": "marmit", "potinh": "pote", "saquin": "saco", "copinh": "copo"}
_HOLDS_FOOD = ("embala", "marmit", "pote", "bandej", "caixa", "caixin", "isopor")
_MATERIAL = "isopor|plastico|papel|papelao|aluminio|vidro|entrega|pizza"
_CONTENTS = re.compile(rf"\b(?:d[eoa]|para|pr[ao]) (?!(?:{_MATERIAL})\b)([a-z]+)")
_HOW_MANY = {
    PACKAGING: r"\bquant[oa]s\b.*\b(?:vem|vinham?|vieram|pacote|unidades?|tem)\b|\bquantidade\b",
    GAS: r"\b(?:tamanho|quantos (?:quilos|kg)|qual botijao)\b",
    ENERGY: r"\b(?:quantos|consumo)\b",
}
_CAME = re.compile(r"\b(?:vem|vinham?|vieram|sao|tem)\b")
_CUT = re.compile(r"(?<!\d),|,(?!\d)|[;.!?\n]|(?<!\w)(?:e|mas|porem|so que)(?!\w)")
_WILL_BUY = re.compile(r"(?<!nao )\b(?:vou|preciso|tenho que|quero|falta|pretendo|vamos) (?:\w+ )?comprar\b")
_HAS = re.compile(r"\b(?:ja|ainda) (?:tenho|tinha)\b|\btenho em casa\b")
_BOUGHT = re.compile(r"(?<!nao )\b(?:comprei|compramos)\b")
_NOT_BOUGHT = re.compile(
    r"\b(?:nao|nem) (?:\w+ )?(?:comprei|compramos|precisei comprar)\b|\bja tinha\b(?! comprado)"
    r"|\b(?:tinha|achei|encontrei|sobrou|sobraram)\b.*\b(?:aqui|em casa|no armario|na despensa)\b"
)
_LEAVES = re.compile(
    r"\bnao (?:\w+ ){0,2}?(?:uso|usar|usamos|usarei|quero|preciso|precisa|trabalho|compro|comprar|comprando)\b"
    r"|\b(?:parei|parou|deixei de usar|desisti|tira|tirar|tirei|tire|esquece|esqueca|cancela|cancelei|troquei|trocar|troca|mudei|larguei)\b"
)
_LATER = re.compile(r"\b(?:hoje|amanha|depois|ainda|agora nao|semana que vem)\b")
_GONE = re.compile(rf"\b({PACKS})\b(?: \w+){{0,2}}? (?:saiu|nao)$")
_TAKE_OUT = re.compile(r"\b(?:tir\w+|sai\w*|deixou|parou)\b")

_COOKERS = r"forno|fogao|cooktop|fogareiro|boca|bocas|conta|botij\w*|chuveiro|geladeira|air ?fryer|panela|batedeira|liquidificador|processador|mixer|micro ?ondas|cafeteira"
_FUEL = {
    "gas": r"(?:a|de|no|com|ao|usa|gasta|pega) gas\b|^(?:e |eh |so |sim |mesmo )*gas(?: mesmo| ne)?$",
    "eletrico": r"\beletric[oa]s?\b|\b(?:na|de) tomada\b|\b(?:na|usa|gasta) (?:luz|energia|eletricidade)\b|^(?:e |eh |so |sim )*(?:luz|energia)$",
}
_NOT_HER_OVEN = re.compile(
    r"\b(?:queimou|quebrou|estragou|vendi|quero|queria|comprar|penso|pensando|tinha|antes|era|antigo|se|dele|dela|vizinh[oa]|irma|irmao|mae|sogra|cunhada|tia|amiga)\b"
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


def count_of(heard: proof.Heard, kind: str) -> proof.Heard | None:
    """The answer that holds only the quantity: "100", after "E quantas vêm no pacote?"."""
    own, nothing = about(heard, kind)
    if not nothing:
        return own
    asked = _fold(heard.asked)
    named = {p.kind for p in _pieces(heard.message)} - {""}
    if nothing != "other" or named or "?" in heard.message:
        return None
    return heard if re.search(_HOW_MANY[kind], asked) or (kind == PACKAGING and _CAME.search(_fold(heard.message))) else None


def corrected(heard: proof.Heard, kind: str, price: Decimal) -> bool:
    """A later message says that this price was a mistake, and gives another one."""
    for text in heard.later:
        own, nothing = about(replace(heard, message=text, asked="", later=()), kind)
        if not nothing and _FIXED.search(norm(text)) and (found := proof.prices(own.message)):
            return price not in found
    return False


def piped(text: str) -> bool:
    words = norm(text)
    return bool(re.search(r"\b(?:encanado|gas de rua|conta d[eo] gas|nao (?:uso|tenho|compro) botijao)\b", words)) or bool(
        re.search(r"\bpor mes\b", words) and not re.search(r"\b(?:botij\w*|bujao|p ?\d+)\b", words)
    )


def cylinders(text: str) -> int:
    """How many cylinders she paid for: "dois botijões por 240"."""
    found = re.search(r"\b(\w+) (?:botijoes|bujoes)\b", norm(text))
    return (proof.number_word(found[1]) or 1) if found else 1


def several_packs(text: str) -> tuple[int, int] | None:
    """ "2 pacotes de 50" is 2 and 50."""
    found = re.search(r"\b(\w+) (?:pacotes|pcts?|caixas|fardos|kits) (?:de|com) (\w+)\b", norm(text))
    many, inside = (proof.number_word(w) for w in found.groups()) if found else (None, None)
    return (many, inside) if many and inside and 1 < many <= 50 else None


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
    """The price is of one unit, one pack or one cylinder. In "2 pacotes com 50 cada" it is the count that is of each."""
    words = norm(text)
    if re.search(r"\b(?:pacotes|caixas|fardos|kits)\b", words):
        return bool(re.search(r"\breais (?:cada|o pacote|por pacote)\b|\bcada (?:pacote|caixa|um|uma)\b", words))
    return bool(_EACH.search(words))


def cylinder(text: str) -> set[Decimal]:
    """The sizes she named, in kilos: "de 8 kg", "P45"."""
    sizes = {f.value for f in proof.figures(text) if f.unit.startswith(("kg", "quilo", "kilo"))}
    return sizes | {Decimal(m) for m in re.findall(r"\bp ?(\d{1,2})\b", norm(text))}


def stopped(heard: proof.Heard, name: str) -> bool:
    """She said that she no longer uses this packaging, or gave up buying it."""
    talked = ""  # the packaging she was talking about, for "a marmita é ruim, não uso mais"
    asked = [m[0] for m in _PACK.finditer(_fold(heard.asked))]
    for sentence in proof.sentences(plain_speech(heard.message)):
        if "?" in sentence[2]:
            continue
        for clause in _clauses(sentence[1]):
            names = [(m.start(), m[0]) for m in _PACK.finditer(clause)]
            leaves = _LEAVES.search(clause)
            if gone := _GONE.search(clause):
                if same_thing(gone[1], name):
                    return True
            elif leaves and not ("compr" in leaves[0] and _LATER.search(_fold(sentence[1]))):
                after = [word for at, word in names if at >= leaves.end()]
                before = [word for at, word in names if at < leaves.start()]
                about_it = after[0] if after else before[-1] if before else talked
                if same_thing(about_it, name) if about_it else any(same_thing(word, name) for word in asked):
                    return True
            talked = names[-1][1] if names else talked
    question = _fold(_last_question(heard.asked))
    named = [m[0] for m in _PACK.finditer(question)]
    return bool(named and same_thing(named[0], name) and _TAKE_OUT.search(question) and _agrees(heard))


def did_not_buy(heard: proof.Heard, name: str) -> bool:
    """She had this packaging already, or did not buy it. "Ainda não comprei o frango" says nothing about it."""
    for i, text in enumerate((heard.message, *heard.later)):
        for clause in _clauses(text):
            named = [m[0] for m in _PACK.finditer(clause)]
            if not _NOT_BOUGHT.search(clause) or re.search(r"\bainda\b", clause):
                continue
            if named:
                if any(same_thing(word, name) for word in named):
                    return True
            elif i == 0 and not re.search(
                rf"\b(?:comprei|compramos|tinha|achei) (?:[oa]s?|mais) (?!(?:{_NEUTRAL})\b)[a-z]+", clause
            ):
                return True
    return False


def will_buy(text: str) -> bool:
    words = _fold(text)
    return bool(_WILL_BUY.search(words)) and not (_HAS.search(words) or _NOT_BOUGHT.search(words))


def says_bought(text: str) -> bool:
    words = _fold(text)
    return bool(_BOUGHT.search(words)) and not (_HAS.search(words) or _NOT_BOUGHT.search(words))


def another(text: str) -> bool:
    return bool(re.search(r"\b(?:mais (?:um|uma|dois|duas|\d+)|outr[oa]s?|de novo|novamente)\b", norm(text)))


def main_word(name: str) -> str:
    """What the packaging is: "marmita com tampa" and "marmitex" are the same thing, "tampa da marmita" is another one."""
    found = _PACK.search(_fold(name))
    word = (found[0].split()[0] if found else _fold(name).strip()).rstrip("s")[:6]
    return _SAME.get(word, word)


def same_thing(one: str, other: str) -> bool:
    """Two names of the same packaging. "Embalagem" is any of those that hold food. "Pote de feijão" is not "pote de molho"."""
    a, b = main_word(one), main_word(other)
    if a != b:
        return "embala" in (a, b) and a in _HOLDS_FOOD and b in _HOLDS_FOOD
    inside = [m[1] if (m := _CONTENTS.search(_fold(name))) else "" for name in (one, other)]
    return not all(inside) or inside[0] == inside[1]


def holds_food(name: str) -> bool:
    return main_word(name) in _HOLDS_FOOD


def packaging_name(text: str) -> str:
    found = re.search(rf"\b(?:{PACKS})\b", _fold(text))
    return text[found.start() : found.end()].lower() if found else ""


# ------------------------------------------------------------------------ the oven


def oven_fuels(heard: proof.Heard) -> tuple[set[str], str]:
    """The kinds of oven she said she has. The second value says why the answer proves nothing."""
    about_oven = bool(re.search(r"\bforno\b", _fold(heard.asked)))
    subject = "forno" if about_oven else ""
    found: set[str] = set()
    for clause in proof.clauses(_one_oven(heard.message)):
        words = clause.words
        places = [(m.start(), m[0]) for m in re.finditer(rf"(?<!\bdo )\b(?:{_COOKERS})\b", words)]
        oven_at = next((start for start, name in places if name == "forno"), None)
        if clause.question or _DOUBT.search(words) or _NOT_HER_OVEN.search(words):
            subject = places[-1][1] if places else subject
            continue
        if _NO_OVEN.search(words):
            return set(), "no oven"
        for fuel, pattern in _FUEL.items():
            for match in re.finditer(pattern, words):
                if (
                    fuel == "gas"
                    and _SPENT.search(words)
                    and match[0] != "a gas"
                    and (oven_at is None or match.start() < oven_at)
                ):
                    continue  # "120 no gás" is what she paid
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


def _one_oven(text: str) -> str:
    """Said in one breath with the stove, or with the old oven: what is left is about the oven she has."""
    text = re.sub(r"\bfog[aã]o (a g[aá]s|el[eé]trico) com forno\b", r"forno \1", text, flags=re.IGNORECASE)
    both = r"\b(?:forno e (?:o )?fog[aã]o|fog[aã]o e (?:o )?forno) (?=s[aã]o\b|funcionam\b)"
    text = re.sub(both, "forno ", text, flags=re.IGNORECASE)
    return re.sub(r"\btro(?:quei|camos)\b[^.?!]*?\bforno\b[^.?!]*? (?:por|pelo)\b(?: uma?)?", "forno", text, flags=re.IGNORECASE)


def _agrees(heard: proof.Heard) -> bool:
    yes = r"(?:sim|e|eh|isso|mesmo|exato|uhum|aham|claro|certo|pode|tirar|com|certeza|ta|viu)"
    return bool(re.fullmatch(rf"{yes}(?: {yes}){{0,3}}", norm(plain_speech(heard.message)))) and "?" not in heard.message


def _clauses(text: str) -> list[str]:
    return [part.strip() for part in _CUT.split(_fold(plain_speech(text))) if part.strip()]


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
    others = [m.span(m.lastgroup) for m in _ANOTHER_THING.finditer(plain)]
    spots += [(start, end, OTHER) for start, end in others if start not in taken]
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
        if not between.strip() or _POINTS.search(between) or (not first and _has_number(between)):
            return joint.end()
    return 0 if first else mark


def _has_number(words: str) -> bool:
    return any((proof.number_word(word) or 0) > 1 or word[0].isdigit() for word in words.split())


def _inside_a_number(plain: str, joint: re.Match) -> bool:
    if joint[0] != "e":
        return False
    sides = plain[: joint.start()].split()[-1:] + plain[joint.end() :].split()[:1]
    return len(sides) == 2 and all(proof.number_word(side) is not None for side in sides)


def _not_a_fact(piece: _Piece) -> bool:
    words = norm(piece.raw)
    asks = piece.question and not _PAID.search(words)
    return bool(asks or _IF.search(words) or _SOMEBODY.search(words) or _NOT_KNOWN.search(words))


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
