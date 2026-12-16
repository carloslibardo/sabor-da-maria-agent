"""Does what she wrote prove what the model wants to save?

Finding her words in the conversation is not enough: "não tenho forno" contains "tenho forno". These rules look at the
subject, the direction (yes, no, broken, unsure), the number, and what she wrote later. When they are in doubt they refuse,
because asking once more is cheap and buying for a dish she cannot cook is not.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from itertools import pairwise

from . import catalog
from .catalog import Subject
from .text import brl, money_in, norm, numbers_in

SHORT_ANSWERS = 2  # facts that one answer without a subject ("sim", "dá") may confirm

_NEGATION = re.compile(
    r"\b(nao|naum|n|nunca|sem|nem|nada|jamais|nenhum\w*|falt\w+|acabou|num (tenho|tem|sei|da|cabe|funciona))\b"
)
_WITHOUT = re.compile(r"\bsem (?:(?:o|a|um|uma) )?\w+")  # "sem forno eu faço na panela" names the way around
_HARMLESS = re.compile(
    r"\b((sem|nao tem|nao tenho|nao da|nunca deu|nunca tive) (nenhum )?(problemas?|medo|duvidas?|erro|dificuldades?)( nenhum\w?| algum\w?)?"
    r"|(sem|nao|nunca) (cai|cair|caiu|falha|falhar|falhou|falta|faltar|faltou)|nao vejo a hora)\b"
)
_BROKEN = re.compile(
    r"\b(queimou|queimad[oa]s?|queimando|quebrou|quebrad[oa]s?|quebrando|estragou|estragad[oa]s?|pifou|pifad[oa]s?|parou|parad[oa]s?"
    r"|defeito|falhando|vazando|acabando|no fim|cai|caindo|oscila\w*)\b"
)
_UNSURE = re.compile(
    r"\b(acho|talvez|nao sei|sei la|sera que|quem sabe|depende|mais ou menos|deve|queria|gostaria|se eu|e se|se der"
    r"|vou (ver|comprar|pedir)|preciso (ver|comprar|pedir))\b"
)
_YES = re.compile(
    r"\b(sim|tenho|temos|tem|uso|usamos|funciona\w*|da (conta|certo|sim|pra|para)|aguenta\w*|sobra\w*|cabe\w*|claro|certeza|ja fi[zs]\w*"
    r"|faco|fazemos|fazia|sei|consigo|conseguimos|costumo|sempre|domino|aprendi|isso|pode|posso|ok|okay|beleza|blz|tranquil\w+|bom|boa"
    r"|bons|boas|otim[oa]s?|chei[oa]s?|nov[oa]s?|novinh[oa]s?|certinh[oa]|normal|firme|forte|perfeit\w+|encanado)\b|^(mas )?(da|e)$"
)
_CLAIM = re.compile(r"\b(tenho|temos|uso|usamos|ja fi[zs]\w*|faco|fazemos|consigo|sim)\b")
_ACCEPT = re.compile(
    r"\b(aceito|aceitamos|quero|queremos|topo|bora|vamos|vou (fazer|querer|de|com|levar)|fechado|fechou|combinado|partiu)\b"
)
_GO_AHEAD = re.compile(r"\b(sim|pode|isso|claro|certeza|perfeito|beleza|blz|ok|okay|bom|otimo|certo|show|manda|mande)\b")
_OFFER = re.compile(r"\b(prato|receita|fazer|fazemos|cardapio|lista|compras?)\b")
_PICK = re.compile(
    r"\b(quero|prefiro|vou|fico|escolho|meio|primeir[oa]|segund[oa]|terceir[oa]|ultim[oa]|mais (barat|car|baix|alt)[oa]|ess[ea]|sim|isso|pode)\b"
)
_HYPOTHESIS = re.compile(r"\b(e se|se eu|quanto|sera que|talvez|nao sei)\b")

_JOINTS = re.compile(r",(?!\d)|(?<!\d),|[:()—]| - |(?=\b(?:mas|por[ée]m|s[óo] que|embora|apesar)\b)", re.IGNORECASE)
_SENTENCES = re.compile(r"(.+?)([!?;\n…]+|\.(?!\d)|$)", re.DOTALL)
_HOURS = re.compile(r"\b\d*\s*(h|hora|horas)\b|\d+h\d*", re.IGNORECASE)
_CLOCK = re.compile(r"(\d+)\s*h(?:oras?)?\s*(?:e\s*)?(\d{1,2})\b", re.IGNORECASE)

_WORDS = {
    **{"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9},
    **{"dez": 10, "onze": 11, "doze": 12, "treze": 13, "quatorze": 14, "catorze": 14, "quinze": 15, "dezesseis": 16},
    **{"dezessete": 17, "dezoito": 18, "dezenove": 19, "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50},
    **{"sessenta": 60, "setenta": 70, "oitenta": 80, "noventa": 90, "cem": 100, "cento": 100, "duzentos": 200, "trezentos": 300},
}


@dataclass(frozen=True)
class Heard:
    """The message of hers that holds a quote, what the agent had just written, and what she wrote afterwards."""

    session: str
    index: int
    quote: str
    message: str
    asked: str = ""
    later: tuple[str, ...] = ()


@dataclass(frozen=True)
class Refusal:
    problem: str
    fix: str


@dataclass(frozen=True)
class _Clause:
    raw: str
    words: str
    sentence: int
    question: bool


def confirms(heard: Heard, subject: Subject, status: str, value: int | None = None) -> Refusal | bool:
    """Why the quote does not prove the fact. When it does: True for a short answer that names no subject, else False."""
    clauses = _clauses(heard.message)
    short = False
    for first, last in _places(clauses, heard.quote):
        touched, sentence, after = _around(clauses, first, last)
        if not _names(subject, clauses, first, last, sentence):
            if any(catalog.mentioned(c.words) - {subject.key} for c in touched) or not subject.in_question(norm(heard.asked)):
                return Refusal(
                    f"essas palavras não falam de {subject.label}, e a sua última mensagem não perguntou isso",
                    f"pergunte a ela sobre {subject.label} e guarde a resposta",
                )
            short = True
        if status == "no":
            continue
        refusal = (
            _limit(heard, subject, value, touched, sentence)
            if subject.has_number
            else _affirmed(subject, clauses, first, touched, sentence, after)
        )
        if refusal:
            return refusal
    if status == "yes" and (denial := _denied_later(heard, clauses, subject)):
        return Refusal(f"depois disso ela disse “{denial}”", "vale a última palavra dela; pergunte de novo se ficou dúvida")
    return short


def works_for_her(heard: Heard) -> Refusal | None:
    """A workaround needs her saying that it works. The sentence that reports the problem does not count."""
    clauses = _clauses(heard.message)
    fix = "proponha a adaptação e guarde a resposta dela, se ela disser que funciona"
    for first, last in _places(clauses, heard.quote):
        touched, sentence, _ = _around(clauses, first, last)
        text = " ".join(c.words for c in touched)
        if _negative(_WITHOUT.sub(" ", text)) or _broken(text):
            return Refusal("essas palavras contam o problema, não uma solução", fix)
        if _UNSURE.search(text):
            return Refusal("ela não deu certeza de que funciona", fix)
        if not _YES.search(" ".join(c.words for c in sentence)):
            return Refusal("isso não é uma confirmação de que a adaptação funciona", fix)
    return None


def accepts(heard: Heard, dish: str) -> Refusal | None:
    """She wants to cook this dish: in so many words, or with a short yes to an offer of it."""
    clauses = _clauses(heard.message)
    fix = "ofereça o prato com as compras e o custo, e espere ela dizer que quer"
    asked = norm(heard.asked)
    offered = "?" in heard.asked and bool(_OFFER.search(asked) or set(_key_words(dish)) & set(asked.split()))
    for first, last in _places(clauses, heard.quote):
        touched, sentence, _ = _around(clauses, first, last)
        text = " ".join(c.words for c in touched)
        if _negative(text):
            return Refusal("nessa frase ela disse que não", fix)
        if _UNSURE.search(text) or _HYPOTHESIS.search(text):
            return Refusal("ela ainda está em dúvida, e isso não é um aceite", fix)
        whole = " ".join(c.words for c in sentence)
        if not _ACCEPT.search(whole) and not (offered and _GO_AHEAD.search(whole)):
            return Refusal("isso não é um aceite deste prato", fix)
    return None


def chose_price(heard: Heard, price: Decimal) -> Refusal | None:
    clauses = _clauses(heard.message)
    for first, last in _places(clauses, heard.quote):
        touched, _, _ = _around(clauses, first, last)
        if any(_HYPOTHESIS.search(c.words) for c in touched):
            return Refusal("ela está simulando, ainda não escolheu", "mostre a conta com price_scenarios e o campo prices")
    if price in prices(heard.message) or (price in money_in(heard.asked) and _PICK.search(norm(heard.message))):
        return None
    return Refusal(f"ela não disse {brl(price)}", "confirme o valor com ela antes de guardar")


def said_price(heard: Heard, price: Decimal) -> Refusal | None:
    """The price is in her message, or in the question she has just answered with a yes."""
    if price in prices(heard.message):
        return None
    if price in money_in(heard.asked) and _YES.search(norm(heard.quote)) and not _negative(norm(heard.quote)):
        return None
    return Refusal(f"ela não disse {brl(price)}", "use o preço que ela falou, ou pergunte de novo")


def said_number(heard: Heard, value: int) -> Refusal | None:
    if value in numbers(heard.message) or (value in numbers(heard.asked) and _YES.search(norm(heard.quote))):
        return None
    return Refusal(f"ela não disse o número {value}", "pergunte a quantidade e guarde o número que ela falar")


def said_quantity(heard: Heard, value: Decimal, unit: str) -> Refusal | None:
    """A stock or a package size, also when the model converted kilos to grams or she said half of something."""
    words, said = norm(heard.message), numbers(heard.message)
    scaled = {value, value * 1000, value / 1000}
    half = bool(re.search(r"\bmei[oa]\b", words)) and any(s % 1 == Decimal("0.5") or s == 500 for s in scaled)
    if said & scaled or half or (value == 0 and _negative(words)):
        return None
    return Refusal(f"ela não disse {_written(value)} {unit}".strip(), "use a quantidade que ela falou, ou pergunte de novo")


def changes(heard: Heard, ingredient: str) -> Refusal | None:
    """She asked for this change in the recipe, or agreed when the agent proposed it."""
    words = {_singular(w) for w in _key_words(ingredient)}
    said, asked = ({_singular(w) for w in norm(text).split()} for text in (heard.message, heard.asked))
    if words & said or (words & asked and _GO_AHEAD.search(norm(heard.quote))):
        return None
    return Refusal(f"essas palavras não falam de {ingredient}", "use o que está na página, ou pergunte se ela quer mudar")


def numbers(text: str) -> set[Decimal]:
    """Numbers written with digits or words, such as ``cento e vinte``."""
    found = set(numbers_in(text))
    total, previous = 0, 0
    for word in [*norm(text).split(), "."]:
        value = _WORDS.get(word)
        if value and previous >= 20 and value < (100 if previous >= 100 else 10):
            total += value
        elif word != "e" or not total:
            if total:
                found.add(Decimal(total))
            total = value or 0
        previous = value or (previous if word == "e" else 0)
    return found


def prices(text: str) -> set[Decimal]:
    """Numbers of the text, read also as reais and cents: ``quatro e cinquenta`` is 4.50."""
    found = numbers(text)
    words = [w for w in norm(text).split() if w not in ("reais", "real")]
    for (whole, joint), cents in zip(pairwise(words), words[2:], strict=False):
        reais, part = _value(whole), _value(cents)
        if joint == "e" and reais is not None and part is not None and 10 <= part < 100:
            found.add(Decimal(reais) + Decimal(part) / 100)
    return found


# ------------------------------------------------------------------- the rules


def _affirmed(
    subject: Subject, clauses: list[_Clause], first: int, touched: list[_Clause], sentence: list[_Clause], after: list[_Clause]
) -> Refusal | None:
    again = f"pergunte direto sobre {subject.label} e guarde a resposta"
    if touched[0].question and not _CLAIM.search(" ".join(c.words for c in touched)):
        return Refusal("isso é uma pergunta dela, não uma resposta", again)
    if _negative(" ".join([*_governing(clauses, first), *(c.words for c in touched)])):
        return Refusal("nessa frase ela disse que não", f"se ela não tem {subject.label}, guarde status no")
    about = [c for c in [*sentence, *after] if subject.key in (names := catalog.mentioned(c.words)) or not names]
    if any(_broken(c.words) for c in about):
        return Refusal(f"ela contou um problema com {subject.label}", "confirme se está funcionando hoje")
    if any(_UNSURE.search(c.words) for c in about if c in sentence):
        return Refusal("ela não deu certeza", "pergunte de um jeito concreto: já usou? já fez? como ficou?")
    if not _YES.search(" ".join(c.words for c in sentence)) and not any(_YES.search(c.words) for c in touched):
        return Refusal(f"isso não é uma confirmação de {subject.label}", again)
    return None


def _limit(heard: Heard, subject: Subject, value: int | None, touched: list[_Clause], sentence: list[_Clause]) -> Refusal | None:
    """A limit may be rounded down, never above what she said."""
    in_hours = bool(_HOURS.search(heard.asked)) and not re.search(r"minuto", norm(heard.asked))
    spoken: set[Decimal] = set()
    for group in (touched, sentence):
        for clause in group:
            if not _negative(clause.words):
                spoken |= _minutes(clause.raw, in_hours) if subject.key == "tempo_por_sessao" else numbers(clause.raw)
        if spoken:
            break
    if spoken and value is not None and value <= max(spoken):
        return None
    return Refusal(
        f"não encontrei esse número para {subject.label} no que ela disse", "pergunte o número e guarde o que ela responder"
    )


def _minutes(raw: str, in_hours: bool) -> set[Decimal]:
    words, found = norm(raw), numbers(raw)
    half = 30 if re.search(r"\bmeia\b", words) else 0
    if clock := _CLOCK.findall(raw):
        return {Decimal(int(h) * 60 + int(m)) for h, m in clock}
    if re.search(r"\bmeia hora\b", words):
        return {Decimal(30)}
    if _HOURS.search(raw) or (in_hours and "min" not in words):
        return {n * 60 + half for n in found}
    return found


def _denied_later(heard: Heard, clauses: list[_Clause], subject: Subject) -> str:
    """What she wrote after the quote that says the opposite about the same subject."""
    if subject.has_number:
        return ""
    end = max((last for _, last in _places(clauses, heard.quote)), default=-1)
    for clause in [*clauses[end + 1 :], *(c for text in heard.later for c in _clauses(text))]:
        if subject.in_speech(clause.words) and (_negative(clause.words) or _broken(clause.words)):
            return clause.raw.strip()
    return ""


def _negative(words: str) -> bool:
    return bool(_NEGATION.search(_HARMLESS.sub(" ", words)))


def _broken(words: str) -> bool:
    return bool(_BROKEN.search(_HARMLESS.sub(" ", words)))


# ------------------------------------------------------------- reading a message


def _clauses(message: str) -> list[_Clause]:
    found = []
    for number, match in enumerate(_SENTENCES.finditer(message)):
        for part in _JOINTS.split(match[1]):
            if words := norm(part):
                found.append(_Clause(part, words, number, "?" in match[2]))
    return found


def _places(clauses: list[_Clause], quote: str) -> Iterator[tuple[int, int]]:
    """First and last clause of each place where the quote appears."""
    words = [(word, i) for i, clause in enumerate(clauses) for word in clause.words.split()]
    wanted = norm(quote).split()
    for start in range(len(words) - len(wanted) + 1):
        if [w for w, _ in words[start : start + len(wanted)]] == wanted:
            yield words[start][1], words[start + len(wanted) - 1][1]


def _around(clauses: list[_Clause], first: int, last: int) -> tuple[list[_Clause], list[_Clause], list[_Clause]]:
    """The clauses that the quote touches, their whole sentences, and the sentence that follows."""
    start, end = clauses[first].sentence, clauses[last].sentence
    sentence = [c for c in clauses if start <= c.sentence <= end]
    following = next((c.sentence for c in clauses if c.sentence > end), None)
    return clauses[first : last + 1], sentence, [c for c in clauses if c.sentence == following]


def _names(subject: Subject, clauses: list[_Clause], first: int, last: int, sentence: list[_Clause]) -> bool:
    """She names the subject in the quoted clauses, or around them when they name nothing else."""
    touched = clauses[first : last + 1]
    if any(subject.in_speech(c.words) for c in touched):
        return True
    if any(catalog.mentioned(c.words) for c in touched):
        return False
    before = [c for c in clauses if c.sentence == sentence[0].sentence - 1]
    return any(subject.in_speech(c.words) for c in [*sentence, *before])


def _governing(clauses: list[_Clause], first: int) -> list[str]:
    """In "não tenho forno, batedeira", the verb that rules "batedeira" is in an earlier clause."""
    if _YES.search(clauses[first].words) or _negative(clauses[first].words):
        return []
    for clause in reversed(clauses[:first]):
        if clause.sentence != clauses[first].sentence:
            break
        if _YES.search(clause.words) or _negative(clause.words):
            return [clause.words]
    return []


def _key_words(name: str) -> list[str]:
    return [w for w in norm(name).split() if len(w) > 2]


def _singular(word: str) -> str:
    return word.rstrip("s")


def _written(value: Decimal) -> str:
    return format(value.normalize(), "f").replace(".", ",")


def _value(word: str) -> int | None:
    return int(word) if word.isdigit() else _WORDS.get(word)
