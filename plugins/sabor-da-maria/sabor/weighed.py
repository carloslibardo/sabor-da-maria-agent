"""Did she give a price per kilo, and in which sizes is it sold?

"100 reais o kg" costs what she needs, while a closed package of 1 kg costs R$ 100.00. Reading the second as the first hides most of what
she spends, so the text is read in order (amounts, measures, packages), and every doubt is a refusal that says what to send or to ask.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from decimal import Decimal

from .proof import _JOINTS, _SENTENCES, _WORDS, Heard, Refusal, _stems
from .text import brl, norm, parse_decimal, plain_speech, qty

SMALLEST_SIZE = 10  # a package under 10 g is a size sent in kilos
_KILO, _LITRE = {"quilo", "kilo", "kg"}, {"litro", "l", "lt"}
_UNITS = {
    **dict.fromkeys(("kg", "kgs", "quilo", "quilos", "kilo", "kilos"), ("g", 1000)),
    **dict.fromkeys(("g", "gr", "grs", "grama", "gramas"), ("g", 1)),
    **dict.fromkeys(("l", "lt", "lts", "litro", "litros"), ("ml", 1000)),
    **dict.fromkeys(("ml", "mls"), ("ml", 1)),
}
_CURRENCY = {"reais", "real", "conto", "contos", "pila", "pilas", "centavos"}
_PACK = re.compile(
    r"\b(pacot\w*|sac[oa]s?|saquinhos?|sacolas?|pecas?|caixas?|caixinhas?|bandejas?|potes?|potinhos?|latas?|latinhas?|garrafas?|embalage\w+"
    r"|barras?|baldes?|fardos?|galao|galoes|vidros?|sache\w*)\b"
)
_EACH = {"o", "a", "os", "as", "por", "cada", "no", "pelo", "ao", "/"}
# Between the amount and "o quilo", in "100 reais é o preço do quilo". A noun there is another thing that has this price.
_BEFORE = {"eh", "sao", "o", "a", "preco", "valor", "de", "por", "cada", "(", "-"}
_AFTER = set(
    "eh e ta tao esta fica sai saindo custa custando por a de uns umas hoje aqui la ai em media so : ( - r $ no mercado".split()
)
_VERBS = set("eh ta esta fica sai saindo custa custando".split())
_YES_FILLER = set("isso sim eh e o esse essa preco valor mesmo ta no por de do claro certo ser pode aham".split())
_CLOSED = re.compile(
    r"\b(inteir[oa]s?|(fechad|fexad|lacrad)(inh)?[oa]s?|minimo|obrigad[oa] a"
    r"|(nao|nem) (\w+ ){0,3}menos|(nao|nem) (\w+ )?(fracion\w+|abr\w+|cort\w+|part\w+|separ\w+|picad\w+)|(nao|nem) vend\w+ (por peso|a granel|solt\w+)"
    r"|tem (que|de) (levar|comprar|pegar)"
    r"|pacot\w* (e |eh |vem )?de (quilo|kilo|kg|litro)|vend\w+ (so|somente|apenas) (o|a|de|por|em)"
    r"|(so|somente|apenas) ((o|a|em) )?(pacot\w*|sac[oa]s?|pecas?|caixas?|bandejas?)"
    r"|(so|somente|apenas) (se )?(vend\w+|tem|vem|da|sai|compra) (\w+ ){0,3}(pacot\w*|sac[oa]s?|pecas?|caixas?|bandejas?|potes?|latas?|barras?|quilo|kilo|kg|litro))\b"
)
_NOT_CLOSED = re.compile(  # "não precisa comprar inteiro", "não é fechado", "o mercado tava quase fechado"
    r"\bnao (precisa|preciso|tem que|e|eh|vem|ta|esta)( \w+){0,2} (inteir|fechad|fexad|lacrad)(inh)?[oa]s?\b|\bnao tem (que|de) (levar|comprar|pegar)\b"
    r"|\b(mercado|loja|feira|acougue|padaria)( \w+){0,3} fechad[oa]\b|\bnao tem minimo\b"
)
_SOLD_AS = re.compile(r"\b(so|somente|apenas|tem|vem|vend\w+|menos|minimo|partir|acima|fechad[oa]s?)\b")
_HERS = re.compile(r"\b(preciso|precisa|receita|uso|leva|casa|tenho|sobrou)\b")  # an amount that is not on the shelf
_ASKS_PRICE = re.compile(r"\b(quanto|qual|preco|valor|cust\w+)\b")
_AND_THE = re.compile(r"\s+e\s+(?=(?:o|a|os|as|do|da)\s)", re.IGNORECASE)
_TOKEN = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?|[a-z]+|[,:/()$-]")


@dataclass(frozen=True)
class _Token:
    kind: str  # "word", "number", "price" (with a currency), "size" of a package, or "per": the measure that the price is for
    text: str = ""
    value: Decimal = Decimal(0)
    base: str = ""
    spoken: bool = False


def said_by_weight(
    heard: Heard,
    price: Decimal,
    size: Decimal,
    unit: str,
    sizes: Collection[Decimal] = (),
    told: str = "",
    name: str = "",
    others: Collection[str] = (),
) -> Refusal | None:
    """She said that ``price`` is for each ``size``, and ``sizes`` are the packages she told. ``told`` is all that she wrote."""
    asked = "" if _amounts(heard.message) & {price} else heard.asked
    if not _is_per(heard, asked, price, (size, unit)):
        return Refusal(
            f"ela não disse que {brl(price)} é o preço de {qty(size, unit)} no peso",
            f"se é um pacote fechado, guarde sem by_weight; se não sabe, pergunte “{brl(price)} {_each(size, unit)}?” e envie a resposta em quote",
        )
    # a later message with a price of its own is about another purchase
    texts = [asked, heard.message, *(t for t in heard.later if not _amounts(t))]
    pieces = [piece for text in texts for piece in _about(text, name, others)]
    named = {t.value for piece in pieces if _on_the_shelf(piece) for t in _read(piece) if t.kind == "size" and t.base == unit}
    if refusal := _unproven(sizes, named or amounts(f"{told}\n{asked}\n{heard.message}", unit, price), named, unit):
        return refusal
    if not sizes and named:
        return Refusal(f"ela falou de pacote de {_listed(named, unit)}", f"envie pack_sizes {_ends(named)}")
    if not sizes and any(_CLOSED.search(_NOT_CLOSED.sub(" ", norm(piece))) for piece in pieces):
        return Refusal(
            "ela disse que não dá para comprar menos que o pacote",
            f"se o pacote é de {qty(size, unit)}, guarde sem by_weight; se é de outro tamanho, envie pack_sizes; se não sabe, pergunte o tamanho",
        )
    return None


def shown_by_weight(page: str, price: Decimal, size: Decimal, unit: str, sizes: Collection[Decimal] = ()) -> Refusal | None:
    """The page sells it by weight at this price. Beside a package, "R$ 89,90/kg" only tells how that package compares."""
    lines = [m[1] for m in _SENTENCES.finditer(page)]
    refusal = Refusal(
        f"a página não mostra {brl(price)} como preço de {qty(size, unit)} no peso", "guarde o pacote que a página vende"
    )
    for at, line in enumerate(lines):
        if price not in _per(_read(line), (size, unit)):
            continue
        near = {t.value for text in lines[max(0, at - 3) : at + 1] for t in _read(text) if t.kind == "size" and t.base == unit}
        if not sizes and near:
            refusal = Refusal(
                f"a página vende pacote de {_listed(near, unit)}",
                f"guarde o pacote que a página vende, ou envie pack_sizes {_ends(near)}",
            )
        elif not (refusal := _unproven(sizes, near or amounts(page, unit, price), near, unit, "a página não mostra")):
            return None
    return refusal


def separate(text: str, sizes: Collection[Decimal], unit: str) -> bool:
    """Two packages of fixed sizes, and not "de 150 a 300 g". In doubt they are separate, which never costs less."""
    if len(set(sizes)) < 2:
        return False
    ends = (min(sizes), max(sizes))
    for match in _SENTENCES.finditer(text):
        tokens = _read(match[1])
        for at in range(len(tokens) - 2):
            first, joint, last = tokens[at : at + 3]
            between = joint.text == "e" and at and tokens[at - 1].text == "entre"
            if (first.value, last.value) == ends and last.base in ("", unit) and (joint.text in ("a", "ate", "-") or between):
                return False
    return True


def amounts(text: str, unit: str, price: Decimal) -> set[Decimal]:
    """Sizes written in the text. A bare "150" counts as grams, and never the price itself."""
    tokens = [t for m in _SENTENCES.finditer(plain_speech(text)) for t in _read(m[1])]
    return {
        t.value
        for t in tokens
        if (t.kind in ("size", "per") and t.base == unit)
        or (t.kind == "number" and t.value >= SMALLEST_SIZE and t.value != price)
    }


# --------------------------------------------------------------------- the rules


def _unproven(
    sizes: Collection[Decimal], known: set[Decimal], named: set[Decimal], unit: str, denies: str = "ela não falou de"
) -> Refusal | None:
    fix = f"envie pack_sizes {_ends(named)}" if named else "envie só os tamanhos informados, ou nenhum"
    for one in sizes:
        if one < SMALLEST_SIZE:
            return Refusal(f"um pacote de {qty(one, unit)} não existe: pack_sizes é em gramas ou ml", "1 kg é 1000 e 150 g é 150")
        if one not in known:
            return Refusal(f"{denies} pacote de {qty(one, unit)}", fix)
    return None


def _is_per(heard: Heard, asked: str, price: Decimal, size: tuple[Decimal, str]) -> bool:
    if asked:  # she said yes to the price in the question
        if norm(heard.message).startswith("nao"):
            return False
        sentences = [_read(m[1]) for m in _SENTENCES.finditer(asked)]
        return any(price in _per(s, size) and not any(t.text == "ou" for t in s) for s in sentences)
    hers = [_read(m[1]) for m in _SENTENCES.finditer(plain_speech(heard.message))]
    if any(price in _per(s, size) for s in hers):
        return True
    tokens = [t for s in hers for t in s]
    if _PACK.search(norm(heard.message)) or any(t.kind in ("size", "per") for t in tokens):
        return False
    if len([t for t in tokens if t.kind in ("price", "number")]) != 1:
        return False
    return _asked_per(heard.asked, size) or any(_confirms(text, size) for text in heard.later)


def _asked_per(asked: str, size: tuple[Decimal, str]) -> bool:
    """ "Quanto custa o quilo do parmesão?" and she answers only "100 reais"."""
    questions = [m[1] for m in _SENTENCES.finditer(asked) if "?" in m[2] and _ASKS_PRICE.search(norm(m[1]))]
    return len(questions) == 1 and not _PACK.search(norm(questions[0])) and any(_is(t, size) for t in _read(questions[0]))


def _confirms(text: str, size: tuple[Decimal, str]) -> bool:
    """ "Isso, é o quilo", after a price that did not say what it was for."""
    for piece in _pieces(text):
        tokens = _read(piece)
        if any(_is(t, size) for t in tokens) and all(t.kind == "per" or t.text in _YES_FILLER for t in tokens):
            return True
    return False


def _per(tokens: list[_Token], size: tuple[Decimal, str]) -> set[Decimal]:
    """The amounts of the sentence that are the price of each ``size``."""
    found = set()
    for at, token in enumerate(tokens):
        if not _is(token, size):
            continue
        before, comma = _amount_before(tokens, at)
        after, linked = _amount_after(tokens, at)
        if before is not None and not comma:
            if after is None or not linked:  # "40 o quilo do parmesão é 100": it could be either
                found.add(before)
        elif after is not None:
            found.add(after)
        elif before is not None and _only_the_item(tokens[at + 1 :]) and not _has_package(tokens[:at]):
            found.add(before)
    return found


def _amount_before(tokens: list[_Token], at: int) -> tuple[Decimal | None, bool]:
    """ "100 reais o quilo", and whether a comma stands between them: "o pacote tá 35, o quilo não vi"."""
    comma = False
    for token in reversed(tokens[:at]):
        if token.kind in ("price", "number"):
            return token.value, comma and tokens[at].text not in ("por", "no", "cada")
        if token.text == ",":
            comma = True
        elif token.text not in _BEFORE:
            break
    return None, comma


def _amount_after(tokens: list[_Token], at: int) -> tuple[Decimal | None, bool]:
    """ "O quilo do parmesão tá 100", and whether a verb links them."""
    naming, comma, linked = False, False, False
    for i, token in enumerate(tokens[at + 1 :], at + 1):
        if token.kind in ("price", "number"):
            if _has_package([t for t in tokens[i + 1 : i + 3] if t.text != ","]) and tokens[i + 1].text != ",":
                return None, False  # "o quilo não sei, 35 o pacote"
            return token.value, linked and not comma
        if token.text == ",":
            naming, comma = False, True
        elif token.text in _VERBS:
            naming, linked = False, True
        elif i == at + 1 and token.text in ("do", "da", "de", "dos", "das"):
            naming = True
        elif token.kind != "word" or not (
            naming and token.text != "nao" and not _PACK.search(token.text) or token.text in _AFTER
        ):
            break
    return None, False


def _only_the_item(rest: list[_Token]) -> bool:
    """Nothing after "o quilo", or only "do parmesão": anything else says something about the kilo, and not about the amount before."""
    clause = []
    for token in rest:
        if token.text == ",":
            break
        clause.append(token.text)
    return not clause or (clause[0] in ("do", "da", "de") and len(clause) <= 3 and not set(clause) & (_VERBS | {"nao"}))


def _has_package(tokens: list[_Token]) -> bool:
    return any(_PACK.search(t.text) for t in tokens)


def _on_the_shelf(piece: str) -> bool:
    words = norm(piece)
    return bool(_PACK.search(words) or _SOLD_AS.search(words)) and not _HERS.search(words)


def _pieces(text: str) -> Iterator[str]:
    for sentence in _SENTENCES.finditer(plain_speech(text)):
        for clause in _JOINTS.split(sentence[1]):
            yield from (piece for piece in _AND_THE.split(clause) if norm(piece))


def _about(text: str, name: str, others: Collection[str]) -> Iterator[str]:
    """The parts that speak of this item: what she says of the bacon says nothing of the cheese."""
    mine = _stems(name)
    theirs = set().union(*map(_stems, others)) - mine
    ours = True
    for piece in _pieces(text):
        stems = _stems(piece)
        if stems & (mine | theirs):
            ours = bool(stems & mine) or not stems & theirs
        if ours:
            yield piece


def _is(token: _Token, size: tuple[Decimal, str]) -> bool:
    return token.kind == "per" and (token.value, token.base) == size


def _each(size: Decimal, unit: str) -> str:
    return {"1 kg": "o quilo", "1 L": "o litro"}.get(qty(size, unit), f"cada {qty(size, unit)}")


def _listed(sizes: set[Decimal], unit: str) -> str:
    return " e ".join(qty(s, unit) for s in sorted(sizes))


def _ends(sizes: set[Decimal]) -> str:
    return "[" + ", ".join(f"{s.normalize():f}" for s in sorted({min(sizes), max(sizes)})) + "]"


# ----------------------------------------------------------------- reading the text


def _amounts(text: str) -> set[Decimal]:
    return {t.value for m in _SENTENCES.finditer(plain_speech(text)) for t in _read(m[1]) if t.kind in ("price", "number")}


def _read(sentence: str) -> list[_Token]:
    """The sentence as amounts, measures and words. "Cinco e noventa", "5 e 90" and "5,90" are the same amount."""
    plain = re.sub(r"\bmais ou menos\b", " ", re.sub(r"\b[éÉ]\b", "eh", unicodedata.normalize("NFC", sentence)))
    plain = "".join(c for c in unicodedata.normalize("NFKD", plain.casefold()) if not unicodedata.combining(c)).replace("–", "-")
    plain = re.sub(r"\b1/2(?= )", "meio", plain)
    tokens = _measures(_cents(_numbers(_TOKEN.findall(plain))))
    return _same_unit(tokens)


def _numbers(words: list[str]) -> list[_Token]:
    found: list[_Token] = []
    for at, word in enumerate(words):
        if word[0].isdigit():
            found.append(_Token("number", word, parse_decimal(word)))
            continue
        value = _WORDS.get(word)
        if value == 1 and (at + 1 == len(words) or words[at + 1] not in _UNITS):  # "uma caixinha"
            value = None
        if value is None:
            found.append(_Token("word", word))
            continue
        tens = found[-2].value if len(found) > 1 and found[-1].text == "e" and found[-2].spoken else 0
        if (value < 10 and tens >= 20 and tens % 10 == 0) or (value < 100 and tens >= 100 and tens % 100 == 0):
            found[-2:] = [_Token("number", word, tens + value, spoken=True)]
        else:
            found.append(_Token("number", word, Decimal(value), spoken=True))
    return found


def _cents(tokens: list[_Token]) -> list[_Token]:
    """Joins the currency to its number, and "5 reais e 90 centavos" into one amount."""
    found: list[_Token] = []
    at = 0
    while at < len(tokens):
        token = tokens[at]
        at += 1
        if token.kind != "number":
            found.append(token)
            continue
        money = bool(found) and found[-1].text == "$"
        if at < len(tokens) and tokens[at].text in _CURRENCY:
            money, at = True, at + 1
        if at + 1 < len(tokens) and tokens[at].text == "e" and tokens[at + 1].kind == "number":
            cents = tokens[at + 1].value
            following = tokens[at + 2].text if at + 2 < len(tokens) else ""
            whole = token.value % 1 == 0 and cents % 1 == 0 and 0 < cents < 100
            if whole and following not in _UNITS and (cents >= 10 or following == "centavos"):
                token = _Token("number", token.text, token.value + cents / 100)
                at, money = at + 2 + (following in _CURRENCY), money or following in _CURRENCY
        found.append(_Token("price" if money else "number", token.text, token.value))
    return found


def _measures(tokens: list[_Token]) -> list[_Token]:
    """ "O quilo" and "cada 100 g" say what a price is for. "1 kg" is the size of a package."""
    found: list[_Token] = []
    at = 0
    while at < len(tokens):
        token, following = tokens[at], tokens[at + 1].text if at + 1 < len(tokens) else ""
        before = found[-1] if found else None
        if (token.kind == "number" or token.text in ("meio", "meia")) and following in _UNITS:
            base, factor = _UNITS[following]
            value = (token.value if token.kind == "number" else Decimal("0.5")) * factor
            at += 2
            if [t.text for t in tokens[at : at + 2]] == ["e", "meio"]:  # "um quilo e meio"
                value, at = value + Decimal(factor) / 2, at + 2
            if value == 100 and before and before.text in _EACH:
                found[-1] = _Token("per", before.text, value, base)
            else:
                found.append(_Token("size", following, value, base))
            continue
        at += 1
        if token.text in _KILO | _LITRE:
            asks = before and before.text == "do" and len(found) > 1 and found[-2].text in ("preco", "valor")
            if asks or (before and before.text in _EACH):
                found.pop()
            elif before and before.kind != "price":
                found.append(token)
                continue
            each = before.text if before else ""
            found.append(_Token("per", each, Decimal(1000), "g" if token.text in _KILO else "ml"))
            continue
        found.append(token)
    return found


def _same_unit(tokens: list[_Token]) -> list[_Token]:
    """In "de 150 a 300 g" and "pacote de 150 e 300 g", the first number has the unit of the second. A bare "pacote de 500" is in grams."""
    found = list(tokens)
    for at in range(2, len(found)):
        if found[at].kind == "number" and found[at].value >= 50 and found[at - 1].text == "de" and _has_package([found[at - 2]]):
            found[at] = _Token("size", "g", found[at].value, "g")
    for at in range(len(found) - 3, -1, -1):
        first, joint, last = found[at : at + 3]
        if first.kind != "number" or last.kind != "size":
            continue
        listed = (
            joint.text in ("e", "ou")
            and at
            and (found[at - 1].text in ("de", "entre", "tem", "com") or _has_package([found[at - 1]]))
        )
        if joint.text in ("a", "ate", "-") or listed:
            factor = _UNITS[last.text][1] if last.text in _UNITS else 1
            found[at] = _Token("size", last.text, first.value * factor, last.base)
    return found
