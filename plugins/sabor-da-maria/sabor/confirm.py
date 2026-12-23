"""A question that the code wrote, and her yes to it.

Free speech has more forms than any list. A yes to a question that shows every number is a proof that needs only a short list. After the
yes she may tell the same facts again, or ask to see the result. Anything else is a new fact, and it is asked again.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .proof import number_word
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
_THANKS = re.compile(r"(?:(?:muito|obrigad[ao]|brigad[ao]|por favor|dona|maria|moc[ao]|querida|viu) )+")
_HELLO = re.compile(r"(?:(?:oi|ola|opa|bom dia|boa tarde|boa noite|dona|maria|moc[ao]) )+")
_OPENING = "Anotei assim:"
_NUMBERED = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)
_SENTENCE = re.compile(r"(?<=[.!?;])\s+|\n")
_CUT = re.compile(r",?\s+")
_CLAUSE = re.compile(r",\s+(?:e\s+)?|\s+e\s+")
_LINES = re.compile(r"\n|\s-\s")
_NOT_SAID_FOR_HER = re.compile(r"\b(?:moc[ao]|mesmo|viu)\b ?")

# What she may ask to see, as whole sentences. A list of loose words would also build "a marmita fica pra depois, quero ver a conta".
_NOW = r"(?:(?:e|ai|agora|entao|ja|moc[ao]|pode|me|eu|quero|por favor|depois disso|depois de tudo(?: isso)?) )*"
_SHOW = r"(?:(?:diz|diga|dizer|fala|fale|falar|mostra|mostre|mostrar|saber|ver|calcula|calcule|calcular) )"
_MAKE = r"(?:faz|faca|fazer|calcula|calcule|calcular|mostra|mostre|mostrar|ver|saber|seguir com|continuar com) "
_LEFT = r"quanto (?:(?:que|e que|eu) )*(?:sobra|fica|ganho|vai sobrar|vai ficar|vou ganhar) "
_THE_SUM = r"(?:a conta|as contas|o calculo|o resultado|o lucro) "
_GO = r"(?:calcula|calcule|calcular|mostra|mostrar|seguir|continuar) "
_DISH = re.compile(r" n(?:o|a|esse|essa) ([a-z]+)(?: (?:de|com) ([a-z]+))? $")
_NOT_A_DISH = set("pacote pacotes caixa gas botijao luz conta final".split())
_COMMON_KG = "13"

# What she may tell again, one thing in each clause. Money is written "m35" and any other number "n50".
_NUMBER = re.compile(r"r\$\s*(\d[\d.,]*\d|\d)(?:\s*(?:reais|real)\b)?|(\d[\d.,]*\d|\d)(\s*(?:reais|real)\b)?")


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
    """A yes, and with it only the facts of the question again or a request to see the result. Anything else is a new fact, so it is not a yes."""
    if only_yes(message):
        return True
    sentences = [s for s in _SENTENCE.split(plain_speech(message)) if norm(s)]
    while len(sentences) > 1 and _HELLO.fullmatch(norm(sentences[0]) + " "):
        sentences.pop(0)
    if not sentences:
        return False
    things = [thing for line in _LINES.split(asked) if (thing := _Thing.of(line))]
    first, *others = sentences
    return _first(first, things) and all(_nothing_new(s, things) for s in others)


def _first(sentence: str, things: list[_Thing]) -> bool:
    """The yes comes first. "Pode" and "foi" alone are a yes, but not as the start of "pode continuar"."""
    clear = _YES | {"certeza"}
    return only_yes(sentence) or any(
        only_yes(yes) and clear & set(norm(yes).split()) and _nothing_new(rest, things) for yes, rest in _cuts(sentence)
    )


def _nothing_new(sentence: str, things: list[_Thing]) -> bool:
    if "?" in sentence:  # the only question that is no doubt about the facts
        parts = [("", sentence), *_cuts(sentence)]
        return any("quanto" in norm(ask) and _wants(ask, things) and (not told or _told(told, things)) for told, ask in parts)
    return (
        _told(sentence, things)
        or _wants(sentence, things)
        or any(_told(told, things) and _wants(ask, things) for told, ask in _cuts(sentence))
    )


def _cuts(sentence: str) -> list[tuple[str, str]]:
    return [
        (sentence[: c.start()], sentence[c.end() :]) for c in _CUT.finditer(sentence) if c.start() and c.end() < len(sentence)
    ]


def _told(sentence: str, things: list[_Thing]) -> bool:
    return only_yes(sentence) or bool(_THANKS.fullmatch(norm(sentence) + " ")) or _repeats(sentence, things)


def _wants(sentence: str, things: list[_Thing]) -> bool:
    said = " " + norm(sentence) + " "
    dish = _DISH.search(said)
    if dish and not any(w in _NOT_A_DISH or number_word(w) is not None for w in dish.groups() if w):
        said = said[: dish.start() + 1]
    cost = "|".join(
        ["embalagens", "embalagem", "gas", "botijao", "luz", "tudo isso", "tudo", *(t.name for t in things if t.pack)]
    )
    after = rf"depois (?:d[aeo]s? )(?:{cost}) (?:e (?:d[aeo]s? )?(?:{cost}) )*"
    end = rf"(?:(?:de verdade|pra mim|para mim|por porcao|em cada porcao|no final|moc[ao]|por favor|entao|agora|ai) |{after})*"
    left = rf"{_NOW}{_SHOW}?(?:agora )?{_LEFT}{end}"
    total = rf"{_NOW}{_MAKE}{_THE_SUM}(?:do que sobra )?{end}"
    return bool(re.fullmatch(rf"(?:{left}|{total}(?:e {left})?|{_NOW}{_GO}{end})", said[1:]))


def _repeats(sentence: str, things: list[_Thing]) -> bool:
    """Each clause tells one thing, with the numbers that the question has for it. A price alone belongs to the thing told just before."""
    last = None
    for clause in _CLAUSE.split(sentence.strip().rstrip(".!; ")):
        said = _NOT_SAID_FOR_HER.sub("", _spoken(clause)).removeprefix("e ")
        told = [thing for thing in things if thing.told_in(said)]
        if len(told) == 1:
            last = told[0]
        elif told or last is None or not last.price_in(said):
            return False
    return last is not None


def _spoken(clause: str) -> str:
    """Small letters with no accents, one space after each word, and each number marked as money or not."""
    letters = "".join(c for c in unicodedata.normalize("NFKD", clause.casefold()) if not unicodedata.combining(c))
    marked = _NUMBER.sub(lambda n: f" {'m' if n[1] or n[3] else 'n'}{_amount(n[1] or n[2])} ", letters)
    return "".join(f"{word} " for word in re.sub(r"[^a-z0-9.]+", " ", marked).split())


def _amount(number: str) -> str:
    return format(parse_decimal(number).normalize(), "f")


@dataclass(frozen=True)
class _Thing:
    """One line of the question that she may tell again: the gas, the bill, or a packaging that she already has.

    A packaging that is a purchase cannot be told again: "a marmita já tenho" would then be a change.
    """

    name: str
    clauses: tuple[str, ...]
    price: str = ""
    pack: bool = False

    @classmethod
    def of(cls, line: str) -> _Thing | None:
        label, _, rest = _NUMBERED.sub("", line).partition(":")
        name, told = norm(label), _spoken(rest)
        if name == "gas" and (gas := re.match(r"botijao de n([\d.]+) kg por m([\d.]+) ", told)):
            return cls._gas(*gas.groups())
        if name == "luz" and (bill := re.match(r"conta de m([\d.]+) com n([\d.]+) kwh ", told)):
            return cls._bill(*bill.groups())
        if re.match(r"(?:n\d+ pacotes com|pacote com|m[\d.]+ cada) ", told):
            return cls._pack(name, told)
        return None

    @classmethod
    def _gas(cls, kg: str, price: str) -> _Thing:
        size = rf"(?:de )?n{re.escape(kg)} (?:kg|quilos) |(?<!foi )(?<!custou )(?<!paguei )de n{re.escape(kg)} (?!kg|quilos)"
        size += "|(?:comum|normal) " if kg == _COMMON_KG else ""
        fact, what = rf"(?:{size}|{_paid(price)})", "(?:ultimo )?(?:gas|botijao de gas|botijao) "
        filler = "(?:(?:o|e|eh|que|foi|custou|eu|paguei|por|de|botijao|gas) )*"
        return cls("gas", (rf"(?:o )?{what}(?:{filler}{fact})+", rf"(?:eu )?paguei m{re.escape(price)} n?o {what}"), price)

    @classmethod
    def _bill(cls, price: str, kwh: str) -> _Thing:
        fact = rf"(?:m{re.escape(price)}|n{re.escape(kwh)} kwh) "
        filler = "(?:(?:e|eh|que|foi|custou|veio|deu|eu|paguei|de|com) )*"
        return cls("luz", (rf"(?:a )?(?:conta d[ea] luz|luz) (?:{filler}{fact})+",), price)

    @classmethod
    def _pack(cls, name: str, told: str) -> _Thing:
        plural = " ".join(re.escape(word.removesuffix("s")) + "s?" for word in name.split())
        if "voce ja tem " not in told:
            return cls(plural, (), pack=True)
        one = re.match(r"pacote com n(\d+) por m([\d.]+) ", told)  # of several packs, a number could be of one or of all
        units, price = one.groups() if one else ("", "")
        many = rf"(?:pacote (?:de|com) (?:n{units} )?|n{units} )?" if one else ""
        what = rf"{many}{plural} "
        home = "(?:(?:la|aqui) )?(?:em casa )?"
        have = rf"(?:(?:e|eh) coisa que )?(?:eu )?(?:ja )?(?:tenho {home}|(?:ta|tao|esta|estao) {home}(?<=casa ))"
        clauses = [rf"(?:[ao]s? )?{what}{have}", rf"(?:eu )?(?:ja )?tenho (?:[ao]s? )?{what}{home}"]
        if one:
            clauses += [
                rf"(?:[ao]s? )?{what}(?:e |eh )?(?:eu )?{_paid(price)}",
                rf"(?:eu )?paguei m{re.escape(price)} n[ao]s? {what}",
            ]
        return cls(plural, tuple(clauses), price, pack=True)

    def told_in(self, said: str) -> bool:
        return any(re.fullmatch(clause, said) for clause in self.clauses)

    def price_in(self, said: str) -> bool:
        return bool(self.price and re.fullmatch(rf"(?:eu |por )?{_paid(self.price)}", said))


def _paid(price: str) -> str:
    """ "R$ 120,00", "foi 120 reais" or "paguei 120". A number with nothing before it is no price."""
    price = re.escape(price)
    paid = "(?:foi|custou|paguei|custa) (?:de )?"
    return rf"(?:(?:{paid})?m{price} |{paid}n{price} (?!kg|quilos|kwh))"
