"""Did she give a price per kilo, and how is it sold?

"100 reais o kg" costs what she needs, while a closed package of 1 kg costs R$ 100.00. Reading the second as the first hides most of what
she spends. There are too many ways of saying "closed" for a list, so the rule asks for the opposite: a purchase by weight needs the sizes
of the packages, or her word that she can buy less. Without either, the refusal carries one question that a yes or a no answers.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from decimal import Decimal

from .proof import _JOINTS, _SENTENCES, _UNSURE, _WORDS, _YES, Heard, Refusal
from .text import brl, norm, parse_decimal, plain_speech, qty

SMALLEST_SIZE = 10  # a package under 10 g is a size sent in kilos
_NUMBERS = _WORDS | {
    **{"quatrocentos": 400, "quinhentos": 500, "seiscentos": 600, "setecentos": 700, "oitocentos": 800, "novecentos": 900}
}
_KILO, _LITRE = {"quilo", "kilo", "kg"}, {"litro", "l", "lt"}
_UNITS = {
    **dict.fromkeys(("kg", "kgs", "quilo", "quilos", "kilo", "kilos"), ("g", 1000)),
    **dict.fromkeys(("g", "gr", "grs", "grama", "gramas"), ("g", 1)),
    **dict.fromkeys(("l", "lt", "lts", "litro", "litros"), ("ml", 1000)),
    **dict.fromkeys(("ml", "mls"), ("ml", 1)),
}
_CURRENCY = {"reais", "real", "conto", "contos", "pila", "pilas", "centavos"}
_PACK = re.compile(
    r"\b(pacot\w*|pct\w*|sac[oa]s?|saquinhos?|sacolas?|pecas?|caix\w+|bandej\w+|pot(e|inho)s?|lat(a|inha)s?|garrafas?|embalage\w+"
    r"|barras?|baldes?|fardos?|galao|galoes|vidros?|sache\w*|blocos?|tubos?|bisnagas?)\b"
)
_EACH = {"o", "a", "os", "as", "por", "cada", "no", "pelo", "ao", "/", "("}
# Between the amount and "o quilo", in "100 reais é o preço do quilo". A noun there is another thing that has this price.
_BEFORE = {"eh", "sao", "o", "a", "preco", "valor", "de", "por", "p", "cada", "(", "-"}
_AFTER = set(
    "eh e ta tao esta fica sai saindo saiu custa custando custou anda pago paguei pagamos eu por a em torno cerca na faixa de uns umas hoje aqui"
    " la ai media so : ( - r $ no mercado".split()
)
_VERBS = set("eh ta esta fica sai saindo saiu custa custando custou anda pago paguei".split())
_YES_FILLER = set(
    "isso sim eh e o esse essa preco valor mesmo ta no por de do claro certo ser pode exato exatamente correto".split()
)

_NO = r"(nao|naum|n|num|nunca|nem|sem|ninguem)"
_CLOSED = re.compile(  # only the plain ways: what is missing here is still refused, because nothing says that she can buy less
    rf"\b(inteir[oa]s?|(fechad|fexad|lacrad)(inh)?[oa]s?|selad[oa]s?|embalad[oa]s?|minim[oa]|{_NO} (\w+ ){{0,3}}menos|menos (\w+ ){{0,3}}{_NO}"
    r"|tem (que|de) (levar|comprar|pegar|ser)|so (se )?(vend\w+|tem|vem) (\w+ ){0,3}(pacot\w*|pecas?|caixas?|quilo|kilo|kg|litro))\b"
)
_NOT_CLOSED = re.compile(  # "não precisa levar o quilo inteiro", "não é fechado", "sem mínimo"
    rf"\b{_NO} (precis\w+|tem que|tenho que|sou obrigad[oa] a) (levar|comprar|pegar|ser)( \w+){{0,3}} (inteir[oa]|fechad[oa]|tod[oa]|quilo|kilo|kg)s?\b"
    rf"( inteir[oa]| fechad[oa]| tod[oa])?"
    rf"|\b{_NO} (e|eh|vem|ta|esta)( \w+){{0,2}} (inteir|fechad|fexad|lacrad)(inh)?[oa]s?\b(?! (o|a|esse) )|\b{_NO} (tem )?(minimo|pacote)( fechado)?$"
    rf"|\b{_NO} vend\w+ so ((o|a|em|por|de) )?(quilo|kilo|kg|pacote|fechado|inteiro)( inteiro| fechado)?\b"
)
_LESS = re.compile(  # a short list on purpose: any other way of saying it ends in the question, which costs one message
    r"\b((da|pode|podem|posso|consigo|consegue|deixa\w*|tem como)( \w+){0,2} (comprar|levar|pegar|vender|pedir)( \w+){0,2} (menos|pouco|pouquinho|pedac\w+)"
    r"|vend\w+ menos|vend\w+( em)? pedac(o|os|inho|inhos)|pes(a|am) na hora|cort\w+ na hora|por peso|a granel|fracionad\w+|na balanca"
    r"|qualquer (quantidade|peso)"
    r"|(da|pode|compr\w+|lev\w+|vend\w+|cort\w+|peg\w+)( \w+){0,3} (quanto|o tanto que|a quantidade que|o que|do tamanho que) (eu |a gente |voce )?(quis\w+|quer\w*|precisa\w*))\b"
)
_CATCH = re.compile(  # beside "por peso" or "sim", it is a whole piece, another shop or another price
    r"\b(tod[oa]s?|grand\w+|pedacao|outr[oa]s?|feira|atacad\w+|se fosse|mais car[oa]s?|so (quilo|kilo|kg)"
    r"|so (o|a|os|as|na|no|em|de|tem|vende|vendem) (?!que\b|tanto\b))"
)
_TAKES_BACK = re.compile(r"\b(errei|engan\w+|na verdade|mudou|ah nao|falei errado)\b")
_WISHES = re.compile(r"\b(vou|quero|queria|preciso)\b")  # what she wants to buy says nothing of what the shop sells
_PLAIN_YES = set(
    "sim s isso e eh da pra para de comprar levar pegar menos pode podem posso claro com certeza consigo vende vendem exato tem la no mercado eles"
    " ele elas ela moca senhora viu ne tranquilo uma quantidade qualquer ate bem que o ok beleza uai logico obvio positivo".split()
)
_SURE = set("sim s isso da pode podem posso claro certeza consigo exato vende vendem logico obvio positivo".split())
_CUTS = re.compile(  # to "dá para comprar menos?", and only there
    r"\b((cort|pes|fati)(a|am)|(por|no) peso|(quanto|o tanto que) (eu |a gente |voce )?quis\w+)\b"
)
_PLAIN_NO = set("nao e eh vem ta fechado fechada inteiro la moca senhora viu ne precisa que o a pacote".split())
_CHEAPER = re.compile(
    r"\b((por|pelo|mais ou) menos|menos (car[oa]|dinheiro|reais|de \d+ reais))\b"
)  # nothing to do with the quantity
_SOLD_AS = re.compile(r"\b(so|somente|apenas|tem|vem|vend\w+|menos|minim[oa]|partir|acima|fechad[oa]s?)\b")
_HERS = re.compile(
    r"\b(preciso|precisa|precisamos|receita|uso|usei|leva|casa|tenho|temos|sobrou|sobra|falta|faltam|faltou|despensa|geladeira|armario|freezer|abri"
    r"|aberto)\b"
)  # an amount that is not on the shelf
_TO_GET = re.compile(r"\bprecis\w+ (levar|comprar|pegar)\b")
_HOW_IT_IS_SOLD = re.compile(
    r"\b(pacot\w*|embalage\w+|tamanhos?|quilo|kilo|kg|litro|menos|fechad\w+|inteir\w+|peso|gramas?|vend\w+)\b"
)
_ASKS_LESS = re.compile(
    r"\b(compr\w+|lev\w+|vend\w+|peg\w+)( \w+){0,6} menos (de|que|do que)\b|\b(vend\w+|compr\w+)( \w+){0,5} (por|no) peso\b|\bpesam? na hora\b"
)
_TWISTED = re.compile(r"\b(nao|nem|precis\w+|us(a|ar|ou)|gast\w+|falta\w*|receita|ou)\b")  # a yes to it means something else
_TOPIC = re.compile(rf"{_HOW_IT_IS_SOLD.pattern}|\\b(quanto|preco|valor|cust\\w+)\\b")
_ASKS_CLOSED = re.compile(r"\b((fechad|inteir|lacrad)[oa]s?|minim[oa])\b")
_ASKS_SIZE = re.compile(r"\b(tamanhos?|gramatura|quant[oa]s (gramas?|g|ml))\b")
_ONLY_SIZES = set("de a ate e ou uns umas entre tem vem o os em pacote pacotes - ,".split())
_LIST = re.compile(r"(?<!\d)(\d{1,5})\s*,\s+(\d{1,5})\s*(?:,|e|ou)\s*(\d{1,5})\s*(kg|g|gramas?|ml|l)\b", re.IGNORECASE)
_ASKS_PRICE = re.compile(r"\b(quanto|qual|preco|valor|cust\w+)\b")
_AND_THE = re.compile(r"\s+e\s+(?=(?:o|a|os|as|do|da)\s)", re.IGNORECASE)
_TOKEN = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?|[a-z]+|[,:/()$-]")


_RIGHT = re.compile(r"\b(exato|exatamente|correto|positivo)\b")
_LOOSE_ON_PAGE = re.compile(r"\b(fracionad\w+|a granel)\b")  # "por peso" is also said of a whole piece
_OF_THE_SHOP = re.compile(r"\b(mercado|loja|feira|acougue|padaria)( \w+){0,3} fechad[oa]\b")
_COMMON_IN_NAMES = {"dos", "das", "com", "sem", "para", "por", "que", "uma", "uns"}
_KINDS = {"queij", "carne", "molho", "creme", "farin", "leite", "massa", "peixe"}
_ARTICLES = set("o a os as do da dos das de".split())
# What may be said of any item. Another word after an article is taken as another food: "a pimenta vem no pote de 50 g".
_ANY_ITEM = set(
    "mercado mercadinho supermercado loja feira acougue padaria atacado balcao balanca moca moco rapaz cara homem mulher dono dona menino menina vendedor"
    " vendedora atendente acougueiro gente senhor senhora maria pessoal voce voces eles elas ele ela verdade pena dia vez jeito hora hoje agora"
    " preco valor real reais tamanho tamanhos peso quantidade pedaco granel vacuo fracionado minimo minima compra que quem qual quais quanto quantos quantas"
    " quando como onde comprar compra compram compro levar leva pegar pega vender vende vendem vendido vendida consegue consigo pode podem posso tem ter ser sao"
    " esta vem fica custa sai costuma para pra por com sem mais menos muito tanto mesmo mesma outro outra outros outras esse essa esses essas nesse nessa"
    " desse dessa este esta isso ali aqui entao tambem sobre certo seu sua nao sim fechado fechada fechados inteiro inteira lacrado embalado grande"
    " pequeno pequena maior menor todo toda tudo pesa pesam corta cortam quiser gramas uns umas dele dela".split()
)
COUNTER = Decimal(100)  # "9,90 cada 100 g" is how a counter sells
Exchange = tuple[str, str]  # what the agent wrote, and what she answered


@dataclass(frozen=True)
class _Token:
    kind: str  # "word", "number", "price" (with a currency), "size" of a package, or "per": the measure that the price is for
    text: str = ""
    value: Decimal = Decimal(0)
    base: str = ""
    spoken: bool = False


def said_per(heard: Heard, price: Decimal, size: Decimal, unit: str, later: Collection[Exchange] = ()) -> Refusal | None:
    """She said that ``price`` is for each ``size``, or agreed when the agent asked. ``later`` is what came after her message."""
    measure = (size, unit)
    if agreed(heard, price, size, unit) or any(_agrees(asked, text, price, measure) for asked, text in later):
        return None
    if _amounts(heard.message) & {price} and _is_per(heard, price, measure, later):
        return None
    return Refusal(
        f"ela não disse que {brl(price)} é o preço de {qty(size, unit)} no peso",
        f"se é um pacote fechado, guarde sem by_weight; se não sabe, pergunte “{brl(price)} {_each(size, unit)}?” e envie a resposta em quote",
    )


def agreed(heard: Heard, price: Decimal, size: Decimal, unit: str) -> bool:
    """ "R$ 100,00 o quilo?" and she answers "exato" or "é o quilo"."""
    return _agrees(heard.asked, heard.message, price, (size, unit))


def said_how_sold(
    talk: list[Exchange],
    at: int,
    size: Decimal,
    unit: str,
    sizes: Collection[Decimal] = (),
    name: str = "",
    others: Collection[str] = (),
    price: Decimal | None = None,
) -> Refusal | None:
    """She told the sizes, or that she can buy less than ``size``. ``talk[at]`` is where the price is, and her newest word counts."""
    item = _Item(name, others, (size, unit), price)
    named: set[Decimal] = set()
    signal = ""
    for i, (asked, text) in enumerate(talk):
        place = item.place(i - at, asked, text)
        if not place:
            continue
        sizes_told, said = item.shelf_sizes(asked, text, place), item.signal(asked, text, place, i - at)
        if i > at and not (sizes_told or said) and item.takes_back(text):  # "na verdade não": what holds now is not known
            named, said = set(), "unclear"
        named, signal = sizes_told or named, said or signal
    if refusal := _unproven(sizes, named, unit):
        return refusal
    if sizes:
        return None
    if named:
        return Refusal(f"ela falou de pacote de {_listed(named, unit)}", f"envie pack_sizes {_ends(named)}")
    if signal == "less" or (not signal and size == COUNTER):
        return None
    if signal == "closed":
        return Refusal(
            "ela disse que não dá para comprar menos que o pacote",
            f"se o pacote é de {qty(size, unit)}, guarde sem by_weight; se é de outro tamanho, envie pack_sizes; se não sabe, pergunte o tamanho",
        )
    question = f"Dá para comprar menos de {qty(size, unit)}{f' de {name}' if name else ''}?"
    return Refusal(
        f"ela ainda não disse se dá para comprar menos de {qty(size, unit)}",
        f"se ela contou o tamanho do pacote, envie pack_sizes; se falou de pacote sem o tamanho, pergunte o tamanho; se não, pergunte só, com estas "
        f"palavras, “{question}”. Com o sim, repita esta chamada; com o não, guarde sem by_weight",
    )


def shown_by_weight(
    page: str,
    price: Decimal,
    size: Decimal,
    unit: str,
    sizes: Collection[Decimal] = (),
    name: str = "",
    others: Collection[str] = (),
) -> Refusal | None:
    """The page sells it by weight at this price. Beside a package, "R$ 89,90/kg" only tells how that package compares."""
    item = _Item(name, others, (size, unit), price)
    lines = [m[1] for m in _SENTENCES.finditer(page) if m[1].strip()]
    refusal = Refusal(
        f"a página não mostra {brl(price)} como preço de {qty(size, unit)} no peso", "guarde o pacote que a página vende"
    )
    for at, line in enumerate(lines):
        if price not in _per(_read(line), (size, unit)):
            continue
        around = [text for text in lines[max(0, at - 3) : at + 4] if not item.of_another(text)]
        words = " / ".join(norm(text) for text in around)
        near = {t.value for text in around for t in _read(text) if t.kind == "size" and t.base == unit}
        loose = any(_LOOSE_ON_PAGE.search(norm(text)) and (text == line or item.is_about(text)) for text in around)
        if not sizes and near:
            refusal = Refusal(
                f"a página vende pacote de {_listed(near, unit)}",
                f"guarde o pacote que a página vende, ou envie pack_sizes {_ends(near)}",
            )
        elif not sizes and (not loose or _CLOSED.search(words) or _PACK.search(words) or re.search(rf"\b{_NO}\b", words)):
            refusal = Refusal(
                f"a página não diz se vende menos de {qty(size, unit)}",
                "guarde o pacote que a página vende, ou pergunte o preço para ela",
            )
        elif not (refusal := _unproven(sizes, near, unit, "a página não mostra")):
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


# --------------------------------------------------------------------- the rules


def _unproven(sizes: Collection[Decimal], named: set[Decimal], unit: str, denies: str = "ela não falou de") -> Refusal | None:
    fix = f"envie pack_sizes {_ends(named)}" if named else "envie só os tamanhos informados, ou nenhum"
    for one in sizes:
        if one < SMALLEST_SIZE:
            return Refusal(f"um pacote de {qty(one, unit)} não existe: pack_sizes é em gramas ou ml", "1 kg é 1000 e 150 g é 150")
        if one not in named:
            return Refusal(f"{denies} pacote de {qty(one, unit)}", fix)
    return None


def _is_per(heard: Heard, price: Decimal, size: tuple[Decimal, str], later: Collection[Exchange]) -> bool:
    hers = [_read(m[1]) for m in _SENTENCES.finditer(_spelled(heard.message))]
    if any(price in _per(s, size) for s in hers):
        return True
    tokens = [t for s in hers for t in s]
    if _PACK.search(norm(heard.message)) or any(t.kind in ("size", "per") for t in tokens):
        return False
    if len([t for t in tokens if t.kind in ("price", "number")]) != 1:
        return False
    return _asked_per(heard.asked, size) or any(_confirms(text, size) for _, text in later)


def _agrees(asked: str, text: str, price: Decimal, size: tuple[Decimal, str]) -> bool:
    sentences = [_read(m[1]) for m in _SENTENCES.finditer(asked)]
    if not any(price in _per(s, size) and not any(t.text == "ou" for t in s) for s in sentences):
        return False
    return not norm(text).startswith("nao") and (_yes(text) or _confirms(text, size))


def _yes(text: str) -> bool:
    first = next(_pieces(text), ("", False))[0]
    words = norm(first)
    return bool(_YES.search(words) or _RIGHT.search(words)) and not re.search(rf"\b{_NO}\b", words) and not _UNSURE.search(words)


class _Item:
    """The item that has the price, and what each message says of how it is sold. What is not clearly about it proves nothing."""

    def __init__(self, name: str, others: Collection[str], size: tuple[Decimal, str], price: Decimal | None):
        self.size, self.unit = size
        self.price = price
        self.mine, self.theirs = _name_stems(name), _others(name, others)
        self.own = self.mine - _KINDS  # "queijo" alone may be another cheese

    # ---- which messages count

    def place(self, distance: int, asked: str, text: str) -> str:
        """ "price": the message with the price. "told": it answers about this item, or names it. "after": she adds something later."""
        if distance == 0:
            return "price"
        if _name_stems(text) & self.mine:
            return "told"
        sentences = _asked_sentences(asked)
        topics = [k for k, (words, question) in enumerate(sentences) if question and _TOPIC.search(words)]
        if any(_HOW_IT_IS_SOLD.search(sentences[k][0]) and self._asks_of_it(sentences, k) for k in topics):
            return "told"
        if distance < 0 or any(not self._asks_of_it(sentences, k) for k in topics) or self._other_amount(text):
            return ""
        return "after"

    def _asks_of_it(self, sentences: list[tuple[str, bool]], at: int, strict: bool = False) -> bool:
        """The question is about this item, by its own words or by the sentences before it. ``strict``: it has no word that is not known."""
        words = sentences[at][0]
        if self.of_another(words):
            return False
        if _name_stems(words) & self.own:
            return True
        if self._unknown(words) if strict else self._names_another(words):
            return False
        for before, question in reversed(sentences[:at]):
            if _name_stems(before) & self.own:
                return True
            if self.of_another(before) or (question and self._names_another(before)):
                return False
        return True

    def of_another(self, text: str) -> bool:
        return bool(_name_stems(text) & self.theirs)

    def is_about(self, text: str) -> bool:
        return bool(_name_stems(text) & self.own) or not self._unknown(norm(text))

    def _unknown(self, words: str) -> bool:
        return any(self._is_unknown(word) for word in words.split())

    def _names_another(self, words: str) -> bool:
        listed = words.split()
        after = [b for a, b in zip(listed, listed[1:], strict=False) if a in _ARTICLES]
        return any(self._is_unknown(word) for word in after + (listed[1:2] if listed[:1] == ["e"] else []))

    def _is_unknown(self, word: str) -> bool:
        known = (
            word in _ANY_ITEM
            or word in _UNITS
            or word in _NUMBERS
            or not word.isalpha()
            or len(word) < 3
            or _PACK.fullmatch(word)
        )
        return not known and not _name_stems(word) & (self.mine | _KINDS)

    def _other_amount(self, text: str) -> bool:
        return self.price is not None and bool(_amounts(text) - {self.price})

    # ---- the sizes on the shelf

    def shelf_sizes(self, asked: str, text: str, place: str) -> set[Decimal]:
        sentences = _asked_sentences(asked)
        size_asked = any(q and _ASKS_SIZE.search(w) and self._asks_of_it(sentences, k) for k, (w, q) in enumerate(sentences))
        how_asked = any(q and _HOW_IT_IS_SOLD.search(w) for w, q in sentences)
        found: set[Decimal] = set()
        for piece, _ in self._pieces(text, place == "after"):
            words = norm(piece)
            if _HERS.search(_TO_GET.sub(" ", words)) or _NOT_CLOSED.search(words) or (place == "after" and "comprei" in words):
                continue
            tokens = _read(piece)
            if _PACK.search(words) or (place != "after" and (how_asked or _SOLD_AS.search(words))):
                found |= {t.value for t in tokens if t.kind == "size" and t.base == self.unit}
            bare = {t.value for t in tokens if t.kind == "number" and t.value >= SMALLEST_SIZE}
            if (
                size_asked
                and not _ASKS_PRICE.search(norm(asked))
                and all(t.kind == "number" or t.text in _ONLY_SIZES for t in tokens)
            ):
                found |= bare
        if not found and _yes(text):
            for piece, question in self._pieces(asked, False):  # the sizes may be in what she confirmed
                words = norm(piece)
                if (
                    (question or place == "price")
                    and _PACK.search(words)
                    and not re.search(r"\bmenos\b", words)
                    and not _HERS.search(words)
                ):
                    found |= {t.value for t in _read(piece) if t.kind == "size" and t.base == self.unit}
        return found

    # ---- "less" or "closed"

    def signal(self, asked: str, text: str, place: str, distance: int) -> str:
        """ "less" when she can buy less, "closed" when she cannot, "unclear" when she says both, and nothing when she says neither."""
        if answer := self._answer(asked, text):
            return answer
        told = [norm(p) for p, question in self._pieces(text, place == "after") if not question]
        told = [words for words in told if not _UNSURE.search(words)]
        rest = [_NOT_CLOSED.sub(" ", _OF_THE_SHOP.sub(" ", words)) for words in told]
        closed = [words for words in rest if _CLOSED.search(words)]
        if place == "after":
            closed = [words for words in closed if _PACK.search(words) or _HOW_IT_IS_SOLD.search(words) or "embalad" in words]
        loose = distance <= 1 or place == "told"
        loose = loose and (any(_NOT_CLOSED.search(words) for words in told) or self._says_less(text))
        if closed:
            return "unclear" if loose else "closed"
        return "less" if loose and not self._catch(text) else ""

    def takes_back(self, text: str) -> bool:
        return any(_TAKES_BACK.search(norm(piece)) for piece, _ in self._pieces(text, True))

    def _says_less(self, text: str) -> bool:
        for piece, question in self._pieces(text, True):
            words = norm(piece)
            if not question and not re.search(rf"\b{_NO}\b", words) and not _WISHES.search(words) and not _UNSURE.search(words):
                if _LESS.search(_CHEAPER.sub(" ", words)):
                    return True
        return False

    def _catch(self, text: str) -> bool:
        """Something beside "por peso" or "sim" takes it back: "sim, na feira", "por peso, mas a peça toda"."""
        for piece, _ in self._pieces(text, False):
            words = _NOT_CLOSED.sub(" ", norm(piece))
            if _CATCH.search(words + " ") or _PACK.search(words) or self._other_amount(piece):
                return True
            if words == norm(piece) and any(
                t.kind == "size" and t.base == self.unit and t.value >= self.size for t in _read(piece)
            ):
                return True
        return False

    def _answer(self, asked: str, text: str) -> str:
        """A yes or a no counts only for one clear question about this item, and the last one that the agent asked."""
        sentences = _asked_sentences(asked)
        questions = [k for k, (_, question) in enumerate(sentences) if question]
        less = [k for k in questions if self._asks_less(sentences[k][0])]
        closed = [k for k in questions if _asks_closed(sentences[k][0])]
        if len(less) + len(closed) != 1 or (less or closed) != questions[-1:] or _UNSURE.search(norm(text)):
            return ""
        if not self._asks_of_it(sentences, questions[-1], strict=True):
            return ""
        hers = [norm(piece) for piece, _ in self._pieces(text, False)]
        first = norm(next(_pieces(text), ("", False))[0])
        words = set(first.split())
        no = bool(re.search(rf"\b{_NO}\b", first))
        yes = not no and words <= _PLAIN_YES and bool(words & _SURE)
        if closed:
            return "closed" if yes else "less" if no and set(norm(text).split()) <= _PLAIN_NO else ""
        if any(_NOT_CLOSED.search(piece) for piece in hers):
            return "" if self._catch(text) else "less"
        if no or any(_CLOSED.search(piece) for piece in hers):
            return "closed"
        return "less" if (yes or _CUTS.search(first)) and not self._catch(text) else ""

    def _asks_less(self, words: str) -> bool:
        if not _ASKS_LESS.search(words) or _TWISTED.search(words):
            return False
        if "menos" not in words.split():
            return True
        limit = [t for t in _read(words.split(" menos ", 1)[-1]) if t.kind in ("size", "per")]
        return bool(limit) and limit[0].base == self.unit and limit[0].value <= self.size

    # ---- the clauses that speak of this item

    def _pieces(self, text: str, strict: bool) -> Iterator[tuple[str, bool]]:
        """What she says of the bacon says nothing of the cheese. ``strict``: nor does what she says of a food that is on no list."""
        ours = True
        for piece, question in _pieces(text):
            stems = _name_stems(piece)
            if stems & self.mine:
                ours = True
            elif stems & self.theirs or (strict and self._names_another(norm(piece))):
                ours = False
            if ours:
                yield piece, question


def _asked_sentences(asked: str) -> list[tuple[str, bool]]:
    return [(norm(m[1]), "?" in m[2]) for m in _SENTENCES.finditer(asked) if norm(m[1])]


def _asks_closed(words: str) -> bool:
    known = _PACK.search(words) or re.search(r"\b(quilo|kilo|kg|litro|minim[oa])\b", words)
    return bool(known and _ASKS_CLOSED.search(words)) and not _TWISTED.search(words)


def _asked_per(asked: str, size: tuple[Decimal, str]) -> bool:
    """ "Quanto custa o quilo do parmesão?" and she answers only "100 reais"."""
    questions = [m[1] for m in _SENTENCES.finditer(asked) if "?" in m[2] and _ASKS_PRICE.search(norm(m[1]))]
    return len(questions) == 1 and not _PACK.search(norm(questions[0])) and any(_is(t, size) for t in _read(questions[0]))


def _confirms(text: str, size: tuple[Decimal, str]) -> bool:
    """ "Isso, é o quilo", after a price that did not say what it was for."""
    for piece, _ in _pieces(text):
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
        elif before is not None and _only_the_item(tokens, at + 1) and not _has_package(tokens[max(0, at - 12) : at]):
            found.add(before)
    return found


def _amount_before(tokens: list[_Token], at: int) -> tuple[Decimal | None, bool]:
    """ "100 reais o quilo", and whether a comma stands between them: "o pacote tá 35, o quilo não vi"."""
    comma = False
    for i in range(at - 1, -1, -1):
        token = tokens[i]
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
    for i in range(at + 1, len(tokens)):
        token = tokens[i]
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


def _only_the_item(tokens: list[_Token], start: int) -> bool:
    """Nothing after "o quilo", or only "do parmesão": anything else says something about the kilo, and not about the amount before."""
    clause = []
    for i in range(start, min(len(tokens), start + 5)):
        token = tokens[i]
        if token.text == ",":
            break
        clause.append(token.text)
    return not clause or (clause[0] in ("do", "da", "de") and len(clause) <= 3 and not set(clause) & (_VERBS | {"nao"}))


def _has_package(tokens: list[_Token]) -> bool:
    return any(_PACK.search(t.text) for t in tokens)


def _spelled(text: str) -> str:
    """Her words with the chat spellings written out, and "150, 200 e 300 g" with the unit in each number."""
    return _LIST.sub(r"\1\4 e \2\4 e \3\4", plain_speech(text))


def _pieces(text: str) -> Iterator[tuple[str, bool]]:
    """Clauses, and whether each one is in a question."""
    for sentence in _SENTENCES.finditer(_spelled(text)):
        for clause in _JOINTS.split(sentence[1]):
            yield from ((piece, "?" in sentence[2]) for piece in _AND_THE.split(clause) if norm(piece))


def _name_stems(text: str) -> set[str]:
    return {w[:5].rstrip("s") for w in norm(text).split() if len(w) > 2 and w not in _COMMON_IN_NAMES}


def _others(name: str, others: Collection[str]) -> set[str]:
    """Words of the other items. One that every cheese has, such as "queijo", tells them apart from nothing."""
    counted = [_name_stems(other) for other in others]
    shared = {stem for stems in counted for stem in stems if stem in _KINDS}
    return set().union(*counted) - _name_stems(name) - shared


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
    return {t.value for m in _SENTENCES.finditer(_spelled(text)) for t in _read(m[1]) if t.kind in ("price", "number")}


def _read(sentence: str) -> list[_Token]:
    """The sentence as amounts, measures and words. "Cinco e noventa", "5 e 90" and "5,90" are the same amount."""
    plain = re.sub(r"\bmais ou menos\b", " ", re.sub(r"\b[éÉ]\b", "eh", unicodedata.normalize("NFC", sentence)))
    plain = "".join(c for c in unicodedata.normalize("NFKD", plain.casefold()) if not unicodedata.combining(c)).replace("–", "-")
    plain = re.sub(r"\b1\s*/\s*2(?=\s*(?:de |k|q|l))", "meio ", plain.replace("⁄", "/"))
    plain = re.sub(
        r"\b1\s*/\s*4 *(?:de )?(?:kg|quilo|kilo|litro|l)\b",
        lambda m: "250 " + ("ml" if m[0][-1] in "l" or "litro" in m[0] else "g"),
        plain,
    )
    plain = re.sub(r"\bmei[oa]\s+de\s+(?=kg|quilo|litro)", "meio ", plain)
    tokens = _measures(_cents(_numbers(_TOKEN.findall(plain))))
    return _same_unit(tokens)


def _numbers(words: list[str]) -> list[_Token]:
    found: list[_Token] = []
    for at, word in enumerate(words):
        if word[0].isdigit():
            found.append(_Token("number", word, parse_decimal(word)))
            continue
        value = _NUMBERS.get(word)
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
