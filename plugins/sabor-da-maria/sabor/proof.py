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
_BROWSING = re.compile(
    r"\b(quero|queremos|vamos|vou|bora) (\w+ )?(ver|saber|pensar|outr[oa]s?|trocar|mudar|entender|perguntar|olhar|conhecer|desistir)\b"
)
_FIRM = re.compile(r"\b(aceito|aceitamos|topo|fechado|fechou|combinado)\b")
_WANTED = re.compile(r"\b(?:quero|queremos|aceito|prefiro) (?:fazer |vender )?(?:o|a|um|uma) (\w+)")
_NO_DISH = set(
    "prato receita lista compra compras preco pedido mesmo mesma primeiro primeira segundo segunda ultimo ultima desse desses".split()
)
_TOO_MUCH = re.compile(r"(?<!mais )\b(car[oa]|carissim[oa])\b")
_HYPOTHESIS = re.compile(r"\b(e se|se eu|quanto|sera que|talvez|nao sei)\b")

_JOINTS = re.compile(r",(?!\d)|(?<!\d),|[:()—]| - |(?=\b(?:mas|por[ée]m|s[óo] que|embora|apesar)\b)", re.IGNORECASE)
_SENTENCES = re.compile(r"(.+?)([!?;\n…]+|\.(?!\d)|$)", re.DOTALL)
_LEADING_PRICE = re.compile(r"^\W*(?:op[cç][aã]o \w+\W*|\d+[.)]\s*)?(?=R\$)", re.IGNORECASE)
_HOURS = re.compile(r"\b\d*\s*(h|hora|horas)\b|\d+h\d*", re.IGNORECASE)

# A number in "uso 3 bocas" or "leva 90 minutos" describes the dish. In "tenho 4 bocas" it describes her kitchen.
_DISH_VERBS = set(
    "uso usa usam usando leva levo levam levando demora demoro demoram rende vai vao gasta gasto precisa preciso ocupa pede fica ficam"
    " deixo asso faco".split()
)
_HER_VERBS = set(
    "tenho temos tem funciona funcionam funcionando posso consigo sobra sobram livre livres disponivel disponiveis meu minha aqui".split()
)
_RECIPE_TEXT = re.compile(r"\b(ingredientes|preparo|rende\w*|rendimento|porcoes|receita)\b")
_ASKS_LIMIT = re.compile(
    r"\b(tem|pode|podem|consegue|funciona\w*|livres?|disponive\w+|sobra|de cada vez|por vez|por dia|ao mesmo tempo|quantos minutos)\b"
)
_ASKS_DISH = re.compile(r"\b(receita|prato|leva|levam|demora|rende|porcoes|usa)\b")
_WORKING = re.compile(r"\b(funcion\w+|livres?|prest\w+|pegam?|acendem?)\b")
_FAULT = re.compile(r"\bnao (funcion\w+|prest\w+|pegam?|acendem?|ta|esta|estao)\b")
_CORRECTS = re.compile(r"\b(falei errado|errei|me enganei|na verdade|me confundi)\b")
_AFTER_A_BARE_NUMBER = set(
    "a ao as boas bons cada da das de delas e em esta estao funciona funcionam funcionando livre livres mais mesmo na nao no o ou para por"
    " pra prestam pegam acendem queimada queimadas quebrada quebradas queimou quebrou sim so ta".split()
)

_COMMON = set("fazer faco para minha pode voce senho funci tenho recei prato quero essa esse assim".split())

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


@dataclass(frozen=True)
class Figure:
    """A number of hers with the word it counts: 4 "bocas", 1.5 "hora". ``verb`` tells whose number it is."""

    value: Decimal
    unit: str
    verb: str = ""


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
            _limit(heard, subject, value, touched, sentence, after)
            if subject.has_number
            else _affirmed(subject, clauses, first, touched, sentence, after)
        )
        if refusal:
            return refusal
    if status == "yes" and (denial := _denied_later(heard, clauses, subject, value)):
        return Refusal(f"depois disso ela disse “{denial}”", "vale a última palavra dela; pergunte de novo se ficou dúvida")
    return short


def works_for_her(heard: Heard, subject: Subject, note: str) -> Refusal | None:
    """A workaround needs her saying that this one works. Her question, or the sentence that reports the problem, does not count."""
    way = _stems(note)
    clauses = _clauses(heard.message)
    fix = "proponha a adaptação e guarde a resposta dela, se ela disser que funciona"
    for first, last in _places(clauses, heard.quote):
        touched, sentence, _ = _around(clauses, first, last)
        text = " ".join(c.words for c in touched)
        if _negative(_WITHOUT.sub(" ", text)) or _broken(text):
            return Refusal("essas palavras contam o problema, não uma solução", fix)
        if _UNSURE.search(text):
            return Refusal("ela não deu certeza de que funciona", fix)
        if touched[0].question and not _CLAIM.search(text):
            return Refusal("isso é uma pergunta dela, não uma resposta", fix)
        whole = " ".join(c.words for c in sentence)
        if not _YES.search(whole):
            return Refusal("isso não é uma confirmação de que a adaptação funciona", fix)
        answered = way & _stems(heard.asked) and not any(catalog.mentioned(c.words) for c in touched)
        if not (subject.in_speech(whole) or way & _stems(whole) or answered):
            return Refusal(f"essas palavras não falam de como fazer sem {subject.label}", fix)
    return None


def accepts(heard: Heard, dish: str, others: list[str] | None = None) -> Refusal | None:
    """She wants to cook this dish: in so many words, or with a short yes to an offer of it."""
    clauses = _clauses(heard.message)
    fix = "ofereça o prato com as compras e o custo, e espere ela dizer que quer"
    asked = norm(heard.asked)
    other_dishes = set().union(*(_stems(name) for name in others or [])) - _stems(dish)
    offered = "?" in heard.asked and bool(_OFFER.search(asked) or set(_key_words(dish)) & set(asked.split()))
    for first, last in _places(clauses, heard.quote):
        touched, sentence, _ = _around(clauses, first, last)
        text = " ".join(c.words for c in touched)
        if _negative(text):
            return Refusal("nessa frase ela disse que não", fix)
        if _UNSURE.search(text) or _HYPOTHESIS.search(text):
            return Refusal("ela ainda está em dúvida, e isso não é um aceite", fix)
        whole = " ".join(c.words for c in sentence)
        if _BROWSING.search(text) and not _FIRM.search(whole):
            return Refusal("ela quer ver outra coisa antes, e isso não é um aceite", fix)
        named = {w for w in _WANTED.findall(whole) if w not in _NO_DISH and not _stems(w) <= _stems(dish)}
        if named or (other_dishes & _stems(whole) and not _stems(dish) & _stems(whole)):
            return Refusal("ela falou de outro prato", "registre o prato que ela quer, ou pergunte de qual ela está falando")
        if not _ACCEPT.search(whole) and not (offered and _GO_AHEAD.search(whole)):
            return Refusal("isso não é um aceite deste prato", fix)
    return None


def chose_price(heard: Heard, price: Decimal) -> Refusal | None:
    clauses = _clauses(heard.message)
    for first, last in _places(clauses, heard.quote):
        touched, _, _ = _around(clauses, first, last)
        if any(_HYPOTHESIS.search(c.words) for c in touched):
            return Refusal("ela está simulando, ainda não escolheu", "mostre a conta com price_scenarios e o campo prices")
    holding = [c for c in clauses if price in prices(c.raw)]
    if holding and all(_negative(c.words) or _TOO_MUCH.search(c.words) for c in holding):
        return Refusal(f"ela não quis {brl(price)}", "mostre outras opções com price_scenarios")
    if price in prices(heard.message):
        return None
    if (
        _PICK.search(norm(heard.message))
        and not _negative(norm(heard.quote))
        and price in _picked(heard.asked, norm(heard.message))
    ):
        return None
    return Refusal(f"ela não disse {brl(price)}", "confirme o valor com ela antes de guardar")


def _picked(asked: str, said: str) -> set[Decimal]:
    """The prices that "a do meio", "a mais barata" or a plain "pode ser" point to. Empty when it could be more than one."""
    options = _options(asked)
    for pattern, choose in _POSITIONS:
        if re.search(pattern, said):
            return {choose(options)} if len(options) > 1 and (pattern != "meio" or len(options) % 2) else set()
    questions = [m[1] for m in _SENTENCES.finditer(asked) if "?" in m[2] and money_in(m[1])]
    if questions and " ou " not in f" {norm(questions[-1])} ":
        return set(_amounts(questions[-1])[:1])
    return set(options) if len(options) == 1 else set()


def _options(asked: str) -> list[Decimal]:
    """The prices offered, in order: the first one of each line that starts with a price, or the sentence that lists them."""
    lines = [_amounts(line)[0] for line in asked.splitlines() if _LEADING_PRICE.match(line)]
    if len(lines) > 1:
        return lines
    listed = [_amounts(m[1]) for m in _SENTENCES.finditer(asked)]
    longest = max(listed, key=len, default=[])
    return longest if len(longest) > 1 else sorted(money_in(asked))


def _amounts(text: str) -> list[Decimal]:
    return [amount for piece in re.split(r"(?=R\$)", text) for amount in sorted(money_in(piece))]


_POSITIONS = [
    ("meio", lambda p: sorted(p)[len(p) // 2]),
    (r"\b(mais (barat|baix)[oa]|menor)\b", min),
    (r"\b(mais (car|alt)[oa]|maior)\b", max),
    (r"\bprimeir[oa]\b", lambda p: p[0]),
    (r"\bsegund[oa]\b", lambda p: p[1]),
    (r"\bterceir[oa]\b", lambda p: p[min(2, len(p) - 1)]),
    (r"\bultim[oa]\b", lambda p: p[-1]),
]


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
    """Numbers of the text, read also as reais and cents: ``cinco e noventa e nove`` is 5.99, and not 5.90."""
    found = numbers(text)
    words = _joined([w for w in norm(text).split() if w not in ("reais", "real")])
    for (reais, joint), cents in zip(pairwise(words), words[2:], strict=False):
        if joint == "e" and isinstance(reais, int) and isinstance(cents, int) and 10 <= cents < 100:
            found.add(Decimal(reais) + Decimal(cents) / 100)
    return found


def _joined(words: list[str]) -> list[str | int]:
    """The words with each number as one item: ``vinte e dois e cinquenta`` is 22, "e", 50."""
    items: list[str | int] = []
    for word in words:
        value = _value(word)
        if value is None:
            items.append(word)
            continue
        tens = items[-2] if not word.isdigit() and len(items) > 1 and items[-1] == "e" else None
        if isinstance(tens, int) and (
            value < 10 and tens >= 20 and tens % 10 == 0 or value < 100 and tens >= 100 and tens % 100 == 0
        ):
            items[-2:] = [tens + value]
        else:
            items.append(value)
    return items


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


def _limit(
    heard: Heard, subject: Subject, value: int | None, touched: list[_Clause], sentence: list[_Clause], after: list[_Clause]
) -> Refusal | None:
    """A limit may be rounded down, never above the smallest number she gave for this subject."""
    again = "pergunte o número e guarde o que ela responder"
    asked = _asked_for_limit(heard.asked, subject)
    said = [c for c in sentence if not _negative(c.words)]
    numbered = [c for c in said if _counts(c, subject, heard.asked, explicit=True)]
    if any(_UNSURE.search(c.words.replace("mais ou menos", "")) for c in numbered or touched):
        return Refusal("ela não deu certeza", again)
    found = [f for c in numbered for f in _counts(c, subject, heard.asked, explicit=True) if _is_hers(f, c, heard, asked)]
    if numbered and not found:
        return Refusal(f"esse número é do que a receita usa, não de {subject.label} que ela tem", again)
    values = [f.value for f in found]
    if found and subject.key == "bocas":
        values += [f.value for c in said if _WORKING.search(c.words) for f in _counts(c, subject, heard.asked, explicit=False)]
    for group in (touched, sentence):
        values = values or [
            f.value
            for c in group
            if c in said and not c.question
            for f in _counts(c, subject, heard.asked, explicit=False)
            if _is_hers(f, c, heard, asked)
        ]
    highest = min(values, default=Decimal(0)) - (_out_of_order(sentence, after, subject) if subject.key == "bocas" else 0)
    if value is not None and value <= highest:
        return None
    return Refusal(f"não encontrei esse número para {subject.label} no que ela disse", again)


def _asked_for_limit(asked: str, subject: Subject) -> bool:
    """The agent asked what her kitchen has, and not what the recipe takes."""
    questions = [norm(m[1]) for m in _SENTENCES.finditer(asked) if "?" in m[2]]
    return any(subject.in_question(q) and _ASKS_LIMIT.search(q) and not _ASKS_DISH.search(q) for q in questions)


def _is_hers(figure: Figure, clause: _Clause, heard: Heard, asked: bool) -> bool:
    """False for "uso 3 bocas", for a pasted recipe, and for a number inside a question of hers."""
    if figure.verb in _HER_VERBS:
        return True
    if clause.question:
        return False
    if asked:
        return True
    if figure.verb:
        return False
    return bool(_HER_VERBS & set(clause.words.split())) or not _RECIPE_TEXT.search(norm(heard.message))


def _counts(clause: _Clause, subject: Subject, asked: str, explicit: bool) -> list[Figure]:
    """The numbers of the clause for this subject: with their own word ("4 bocas"), or bare ("4")."""
    found = figures(clause.raw)
    if subject.key == "bocas":
        if explicit:
            return [f for f in found if f.unit.startswith(("boca", "queimador"))]
        return [f for f in found if _is_bare(f) and f.value <= 10]
    if explicit:
        return [Figure(_in_minutes(f), f.unit, f.verb) for f in found if _is_time(f.unit)]
    in_hours = bool(_HOURS.search(asked)) and "minuto" not in norm(asked)
    bare = [f for f in found if _is_bare(f)]
    return [Figure(f.value * 60, "", f.verb) for f in bare] if in_hours else [f for f in bare if f.value >= 10]


def _out_of_order(sentence: list[_Clause], after: list[_Clause], subject: Subject) -> Decimal:
    """Burners that she says do not work: "4 bocas, mas uma não funciona"."""
    broken = [
        f.value
        for c in [*sentence, *after]
        if (_FAULT.search(c.words) or _broken(c.words)) and not catalog.mentioned(c.words) - {subject.key}
        for f in figures(c.raw)
        if _is_bare(f) or f.unit.startswith("boca")
    ]
    return sum(broken[:1], Decimal(0))


def _is_bare(figure: Figure) -> bool:
    return not figure.unit or figure.unit in _AFTER_A_BARE_NUMBER


def _is_time(unit: str) -> bool:
    return unit in ("h", "hora", "horas", "min", "minuto", "minutos")


def _in_minutes(figure: Figure) -> Decimal:
    return Decimal(round(figure.value * 60)) if figure.unit.startswith("h") else figure.value


def figures(text: str) -> list[Figure]:
    """Numbers with the word that follows them: ``1h30`` is 1.5 "h", ``3 ou 4 horas`` is 3 and 4 "horas"."""
    plain = re.sub(r"(?<!\d)1/2(?!\d)|½", " meia ", text)
    plain = re.sub(r"(\d)[.,](?=\d)", r"\1virgula", plain)
    words = re.findall(r"\d+virgula\d+|\d+|[a-z]+", norm(plain))
    found: list[tuple[Decimal, str, str, bool]] = []
    verb, i = "", 0
    while i < len(words):
        value, after = _number_at(words, i)
        if value is None:
            if words[i] in _DISH_VERBS or words[i] in _HER_VERBS:
                wants = words[i] in ("tenho", "temos", "tem") and words[i + 1 : i + 2] == ["que"]
                verb = "precisa" if wants else words[i]
            i += 1
            continue
        unit = words[after] if after < len(words) else ""
        if unit in ("h", "hora", "horas"):
            extra, after = _minutes_after(words, after + 1)
            value += extra / 60
        elif unit and words[after + 1 : after + 3] in (["e", "meia"], ["e", "meio"]):
            value, after = value + Decimal("0.5"), after + 3
        joined = unit in ("ou", "a", "ate") and _number_at(words, after + 1)[0] is not None
        found.append((value, unit, verb, joined))
        i = max(after, i + 1)
    result: list[Figure] = []
    for value, unit, owner, joined in reversed(found):
        result.append(Figure(value, result[-1].unit if joined and result else unit, owner))
    return result[::-1]


def _number_at(words: list[str], i: int) -> tuple[Decimal | None, int]:
    """The number that starts at ``i`` and the place after it: ``cento e vinte``, ``1 e meia``, ``meio``."""
    if i >= len(words):
        return None, i
    word = words[i]
    if word in ("meio", "meia"):
        return Decimal("0.5"), i + 1
    if word[0].isdigit():
        value, i = Decimal(word.replace("virgula", ".")), i + 1
    elif word in _WORDS:
        value, previous, i = Decimal(_WORDS[word]), _WORDS[word], i + 1
        while words[i : i + 1] == ["e"] and i + 1 < len(words) and previous >= 20:
            part = _WORDS.get(words[i + 1])
            if not part or part >= (100 if previous >= 100 else 10):
                break
            value, previous, i = value + part, part, i + 2
    else:
        return None, i
    if words[i : i + 2] in (["e", "meia"], ["e", "meio"]):
        return value + Decimal("0.5"), i + 2
    return value, i


def _minutes_after(words: list[str], i: int) -> tuple[Decimal, int]:
    """What follows the hours: ``1h30``, ``2 horas e 40 minutos``, ``uma hora e meia``."""
    start = i + 1 if words[i : i + 1] == ["e"] else i
    minutes, after = _number_at(words, start)
    if minutes is None:
        return Decimal(0), i
    if minutes == Decimal("0.5"):
        return Decimal(30), after
    unit = words[after] if after < len(words) else ""
    if unit.startswith("min"):
        return minutes, after + 1
    if minutes < 60 and (not unit or unit in _AFTER_A_BARE_NUMBER):
        return minutes, after
    return Decimal(0), i


def _denied_later(heard: Heard, clauses: list[_Clause], subject: Subject, value: int | None) -> str:
    """What she wrote after the quote that says the opposite about the same subject."""
    if subject.has_number:
        return _lowered_later(heard, subject, value or 0)
    end = max((last for _, last in _places(clauses, heard.quote)), default=-1)
    for clause in [*clauses[end + 1 :], *(c for text in heard.later for c in _clauses(text))]:
        if subject.in_speech(clause.words) and (_negative(clause.words) or _broken(clause.words)):
            return clause.raw.strip()
    return ""


def _lowered_later(heard: Heard, subject: Subject, value: int) -> str:
    """A later message with a smaller number for the same limit: "falei errado, são só 2"."""
    for text in heard.later:
        corrects = bool(_CORRECTS.search(norm(text))) and not catalog.mentioned(norm(text)) - {subject.key}
        for clause in _clauses(text):
            told = [f for f in _counts(clause, subject, "", explicit=True) if f.verb in _HER_VERBS or corrects]
            if corrects:
                told += _counts(clause, subject, "", explicit=False)
            if not clause.question and any(f.value < value for f in told):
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


def _stems(text: str) -> set[str]:
    """Words long enough to mean something, cut so that "gratinar" meets "gratino"."""
    return {w[:5].rstrip("s") for w in norm(text).split() if len(w) > 3} - _COMMON


def _singular(word: str) -> str:
    return word.rstrip("s")


def _written(value: Decimal) -> str:
    return format(value.normalize(), "f").replace(".", ",")


def _value(word: str) -> int | None:
    return int(word) if word.isdigit() else _WORDS.get(word)
