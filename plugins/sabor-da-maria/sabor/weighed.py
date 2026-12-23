"""Did she give a price per kilo, and how is it sold?

"100 reais o kg" costs what she needs, while a closed package of 1 kg costs R$ 100.00. Reading the second as the first hides most of what
she spends. There are too many ways of saying "closed" for a list, so the rule asks for the opposite: a purchase by weight needs the sizes
of the packages, or her word that she can buy less. Without either, the refusal carries one question that a yes or a no answers.

No list of sentences closes, on either side, so two rules hold whatever she said before (tests/unit/test_weighed_way_out.py):
- these rules accept a plain yes to that question;
- after a plain no, no small purchase goes through until she says otherwise.
What is not clearly about this item can only take a proof back, and never makes one.

What the rules accept is final only when the talk is plain (``is_plain``): a yes settles the quantity, and not a fee, another price or a
package that she told. Anything else also needs the reader of ``verifier``, which can stop the purchase and never makes one. The way out of
that stop is what she pays for the amount that the dish uses: it is a price of its own and needs none of this (``way_out``).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from decimal import Decimal

from .proof import _JOINTS, _SENTENCES, _UNSURE, _YES, Heard, Refusal
from .proof import _WORDS as _NUMBERS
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
_NO_NEED = re.compile(  # as an answer to the question, it says that she can buy less
    r"(\bn[ãa]o, *)?\b(n[ãa]o|n|num) (precisa|(é|e|eh|sou) obrigad[oa]( a)?) ((de|do|da|ser|comprar|levar|pegar) )?(\w+ ){0,2}"
    r"(inteir[oa]|tod[oa]|quilo|kilo|kg)\b( inteiro| todo)?( n[ãa]o\b)?",
    re.IGNORECASE,
)
_NO_PROBLEM = re.compile(
    r"\b(sem (nenhum )?(problemas?|medo|d[úu]vida)|n[ãa]o tem problema)\b", re.IGNORECASE
)  # a yes with a no in it
_TAG = re.compile(r",?\s*\b(n[ée]|viu|t[áa]|ok)\s*\?+", re.IGNORECASE)  # "dá sim, viu?" asks nothing
_YES_FIRST = re.compile(r"^(claro que )?sim\b")
_ITS_OWN_PRICE = re.compile(r"\b(esse|este|o mesmo) (preco|valor)\b|\b(custa|vale|sai) isso\b")
_OFFERS = re.compile(
    r"\b(procur\w+|pesquis\w+|busc\w+|consider\w+|troc\w+|resolve|serve|seria|se tiver)\b"
)  # it asks nothing about the shop
_LOWEST = re.compile(r"\b(minim[oa]|menor|a partir|(pra|para) cima|so (se )?(vend\w+|tem|vem))\b")
_UNDER = re.compile(r"(?<!pelo )(?<!ao )\bmenos (de|que|do que) (um |uma |meio |\d+ ?)?(quilo|kilo|kg|litro|l|g|gramas?|ml)\b")
_LESS = re.compile(  # a short list on purpose: any other way of saying it ends in the question, which costs one message
    r"\b((da|pode|podem|posso|consigo|consegue|deixa\w*|tem como)( \w+){0,2} (comprar|levar|pegar|vender|pedir)( \w+){0,2} (menos|pouco|pouquinho|pedac\w+)"
    r"|vend\w+ menos|vend\w+( em)? pedac(o|os|inho|inhos)|pes(a|am) na hora|cort\w+ na hora|por peso|a granel|fracionad\w+|na balanca"
    r"|qualquer (quantidade|peso)"
    r"|(da|pode|compr\w+|lev\w+|vend\w+|cort\w+|peg\w+)( \w+){0,3} (quanto|o tanto que|a quantidade que|do tamanho que) (eu |a gente |voce )?(quis\w+|quer\w*|precisa\w*)"
    r"|(compr\w+|lev\w+|vend\w+|cort\w+|peg\w+)( \w+){0,3} o que (eu |a gente |voce )?(quis\w+|quer\w*|precisa\w*))\b"
)
_CATCH = re.compile(  # beside "por peso" or "sim", it is a whole piece, another shop or another price
    r"\b(dobro|metade|sobe\w*|aument\w+|a mais|cobra\w* mais|custa\w* (\w+ ){0,2}mais|pagando|acrescimo|diferenca|(por|nesse) (esse )?(preco|valor) nao|nao (\w+ )?(por|nesse|esse) (esse )?(preco|valor)|preco (muda|e outro|eh outro)|muda\w* (o |de )?preco|tod[oa]s?|grand\w+|pedacao|outr[oa]s?|feira|atacad\w+|se fosse|mais car[oa]s?|so (quilo|kilo|kg)"
    r"|so (o|a|os|as|na|no|em|de|tem|vende|vendem) (?!que\b|tanto\b))"
)
_ONLY = re.compile(r"\bso (?=(o|a|os|as|na|no|em|de|tem) )")  # "preciso só de 150 g", "só o fogão"
_SAME_PRICE = re.compile(
    r"\b(nao (custa|sai|fica|cobra\w*) (a )?mais( caro)?|sem (nenhuma )?diferenca|nao (tem|muda) (diferenca|(o |de )?preco))\b"
)
_TAKES_BACK = re.compile(r"\b(errei|engan\w+|na verdade|mudou|ah nao|falei errado)\b")
_WISHES = re.compile(r"\b(vou|quero|queria|preciso)\b")  # what she wants to buy says nothing of what the shop sells
_PLAIN_YES = set(
    "sim s isso e eh da pra para de comprar levar pegar menos pode podem posso claro com certeza consigo vende vendem exato tem la no mercado eles"
    " ele elas ela moca senhora viu ne tranquilo uma quantidade qualquer ate bem que o ok beleza uai logico obvio positivo tambem tb tbm".split()
)
_SURE = set("sim s isso da pode podem posso claro certeza consigo exato vende vendem logico obvio positivo tambem tb tbm".split())
_CUTS = re.compile(  # to "dá para comprar menos?", and only there
    r"\b((cort|pes|fati)(a|am)|(por|no) peso|(quanto|o tanto que) (eu |a gente |voce )?quis\w+)\b"
)
_FINE = _PLAIN_YES | set(  # beside a yes, these take nothing back
    "mas so pedir pede demora demoram um pouco na hora balcao balanca corta cortam pesa pesam fatiam peso por granel eu gente precisar preciso precisa"
    " quiser quero quanto tanto compro levo pego sempre assim ja muito facil obrigada obrigado tudo reais real kg quilo litro gramas cada moco rapaz"
    " pedaco pedacinho dona maria aqui ai".split()
)
# With the words above, all that a talk may have for a yes to settle it. What is not here is only read by one more reader.
_KNOWN_BESIDE = set("do da dos das e eh ou preciso precisa quero uso tenho casa receita prato so um uma uns umas kg".split())
_KNOWN_OF_SIZES = set(
    "tem vem pacote pacotes tamanho tamanhos diverso diversos varios variados entre ate compro levo cada".split()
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
_PANTRY = re.compile(r"\b(voce|vc|senhora) (ja |ainda )?(tem|precisa|usa|quer)\b|\b(em casa|despensa|geladeira|armario|sobrou)\b")
_AT_THE_SHOP = re.compile(r"\b(mercad\w+|vend\w+|menos|tamanhos?|pacot\w*|fechad\w+)\b")
_SHOP = re.compile(r"\b(mercad\w+|vend\w+|compr\w+)\b")
_TO_GET = re.compile(r"\bprecis\w+ (levar|comprar|pegar)\b")
_HOW_IT_IS_SOLD = re.compile(
    r"\b(pacot\w*|embalage\w+|tamanhos?|quilo|kilo|kg|litro|menos|fechad\w+|inteir\w+|peso|gramas?|vend\w+)\b"
)
_ASKS_LESS = re.compile(
    r"\b(compr\w+|lev\w+|vend\w+|peg\w+)( \w+){0,6} menos (de|que|do que)\b|\b(vend\w+|compr\w+)( \w+){0,5} (por|no) peso\b|\bpesam? na hora\b"
)
_TWISTED = re.compile(r"\b(nao|nem|precis\w+|us(a|ar|ou)|gast\w+|falta\w*|receita|ou)\b")  # a yes to it means something else
_ASKS_CLOSED = re.compile(r"\b((fechad|inteir|lacrad)[oa]s?|minim[oa])\b")
_IS_IT_RIGHT = re.compile(r"^((e|ta|esta|entendi|anotei|pode|ficou) )*(isso|certo|certinho|correto|confere|ser)( mesmo)?$")
_ASKS_SIZE = re.compile(r"\b(tamanhos?|gramatura|quant[oa]s (gramas?|g|ml))\b")
_ONLY_SIZES = set("de a ate e ou uns umas entre tem vem o os em pacote pacotes - ,".split())
_LIST = re.compile(r"(?<!\d)(\d{1,5})\s*,\s+(\d{1,5})\s*(?:,|e|ou)\s*(\d{1,5})\s*(kg|g|gramas?|ml|l)\b", re.IGNORECASE)
_TELL_ME = re.compile(r"\b(diz|diga|fala|fale|conta|conte|passa|passe|informe|falta)\b")
_ASKS_PRICE = re.compile(r"\b(quanto|qual|preco|valor|cust\w+)\b")
_AND_THE = re.compile(r"\s+e\s+(?=(?:o|a|os|as|do|da)\s)", re.IGNORECASE)
_TOKEN = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?|[a-z]+|[,:/()$-]")


_RIGHT = re.compile(r"\b(certo|exato|exatamente|correto|positivo)\b")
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
    " quando como onde novo nova comprar compra compram compro levar leva pegar pega vender vende vendem vendido vendida consegue consigo pode podem posso tem ter ser sao"
    " esta vem fica custa sai costuma para pra por com sem mais menos muito tanto mesmo mesma outro outra outros outras esse essa esses essas nesse nessa"
    " desse dessa este esta isso ali aqui entao tambem sobre certo seu sua nao sim fechado fechada fechados inteiro inteira lacrado embalado grande partir cima"
    " pequeno pequena maior menor todo toda tudo pesa pesam corta cortam quiser gramas uns umas dele dela".split()
)
_LOOSE_WORDS = re.compile(f"{_LESS.pattern}|{_NOT_CLOSED.pattern}")
_ANYTHING = re.compile("")
LITTLE = Decimal(150)  # in the example of a question
COUNTER = Decimal(100)  # "9,90 cada 100 g" is how a counter sells
Exchange = tuple[str, str]  # what the agent wrote, and what she answered


@dataclass(frozen=True)
class _Token:
    kind: str  # "word", "number", "price" (with a currency), "size" of a package, or "per": the measure that the price is for
    text: str = ""
    value: Decimal = Decimal(0)
    base: str = ""
    spoken: bool = False


def said_per(
    heard: Heard,
    price: Decimal,
    size: Decimal,
    unit: str,
    later: Collection[Exchange] = (),
    name: str = "",
    others: Collection[str] = (),
) -> Refusal | None:
    """She said that ``price`` is for each ``size``, or agreed when the agent asked. ``later`` is what came after her message."""
    measure = (size, unit)
    item = _Item(name, others, measure, price)
    said = item.agrees(heard.asked, heard.message)
    said = said or bool(_amounts(heard.message) & {price} and _is_per(heard, item, later))
    for asked, text in later:  # "ah não, 100 reais é o pacote de 500 g" and "é 120 o quilo" take it back
        kept = said and not item.is_of_a_package(text) and not item.has_another_price(asked, text)
        said = item.agrees(asked, text) or kept or item.says_per(text)
    if said:
        return None
    return Refusal(
        f"ela não disse que {brl(price)} é o preço de {qty(size, unit)}{item.of_it} no peso",
        f"se é um pacote fechado, guarde sem by_weight; se não sabe, pergunte “{brl(price)} {_each(size, unit)}?” e, com a resposta, repita esta "
        "chamada com o mesmo quote",
    )


def agreed(heard: Heard, price: Decimal, size: Decimal, unit: str, name: str = "", others: Collection[str] = ()) -> bool:
    """ "R$ 100,00 o quilo?" and she answers "exato" or "é o quilo"."""
    return _Item(name, others, (size, unit), price).agrees(heard.asked, heard.message)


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
    named: set[Decimal] = set()  # sizes that she told
    signal, almost = "", False
    for i, (asked, text) in enumerate(talk):
        place = item.place(i - at, asked, text)
        if not place:
            continue
        told, said = item.shelf_sizes(asked, text, place), item.signal(asked, text, place, i - at)
        if place == "aside" and not item.adds_the_lowest(
            asked, text
        ):  # it answers something else: it can only take back what she said
            told, said = set(), said if said == "closed" else ""
        if i > at and not (told or said) and item.takes_back(text):  # "na verdade não": what holds now is not known
            named, said = set(), "unclear"
        if said == "closed":
            almost = False
        if said == "almost":  # "sim, no açougue perto de casa": the same yes to the same question, twice, is a yes
            said, almost = "less" if almost else "unclear", True
        if told and said == "less":  # "pacotes de 150 a 300 g, por peso" has sizes; "pacote de 1 kg, ou por peso" leaves a doubt
            told, said = (told, "") if min(told) < size else (set(), "unclear")
        if (i == at and said == "less") or item.says_no(
            asked, text
        ):  # those sizes belong to another purchase, or she denies them
            named = {one for one in named if one >= size and said == "closed"}
        if said == "unclear":
            named = {one for one in named if one < size}
        if size == COUNTER and not (signal or said) and place not in ("after", "aside") and item.adds_something(text):
            said = "unclear"
        named, signal = told or named, said if told else said or signal
    if refusal := _unproven(sizes, named, unit, "ela não falou de", item.of_it):
        return refusal
    if sizes or signal == "less" or (not signal and not named and size == COUNTER):
        return None
    if named:
        return Refusal(f"ela falou de pacote de {_listed(named, unit)}{item.of_it}", f"envie pack_sizes {_ends(named)}")
    question = f"“{the_question(size, unit, name)}”"
    if signal == "closed":
        return Refusal(
            f"ela disse que não dá para comprar menos que o pacote{item.of_it}",
            f"se o pacote é de {qty(size, unit)}, guarde sem by_weight; se é de outro tamanho, envie pack_sizes; se não sabe, pergunte o tamanho; "
            f"se o tamanho varia, pergunte {question}",
        )
    return Refusal(
        f"ela ainda não disse se dá para comprar menos de {qty(size, unit)}{item.of_it}",
        f"se ela contou o tamanho do pacote, envie pack_sizes; se falou de pacote sem o tamanho, pergunte o tamanho; se não, pergunte só, com estas "
        f"palavras e um item por mensagem, {question}. Com o sim, repita esta chamada com o mesmo quote; com o não, ou se ela não sabe, guarde sem "
        "by_weight",
    )


def the_question(size: Decimal, unit: str, name: str = "") -> str:
    return f"Dá para comprar menos de {qty(size, unit)}{f' de {name}' if name else ''}?"


def way_out(talk: list[Exchange], at: int, size: Decimal, unit: str, name: str = "") -> str:
    """What to ask when the reader stops the purchase. After an answer to the question, the same question again settles nothing."""
    question = the_question(size, unit, name)
    if not any(norm(question) in norm(asked) for asked, _ in talk[at:]):
        return f"se não, pergunte só, com estas palavras, “{question}” e, com o sim, repita esta chamada"
    little = f"“Quanto você paga por {qty(LITTLE, unit)}{f' de {name}' if name else ''}?”"
    return (
        f"se não, pergunte o preço da quantidade que o prato usa, como em {little}, e guarde essa quantidade com o preço que ela disser, "
        "sem by_weight"
    )


def is_plain(
    talk: list[Exchange],
    at: int,
    size: Decimal,
    unit: str,
    sizes: Collection[Decimal] = (),
    name: str = "",
    others: Collection[str] = (),
    price: Decimal | None = None,
) -> bool:
    """Her newest message is a yes, and nothing more, to the exact question, and nothing that she said before is left for it to settle:
    "vem em pacote de 500 g" or "tem uma taxa", and then "sim", is not plain."""
    asked, text = talk[-1]
    questions = [words for words, question in _asked_sentences(asked) if question]
    text = _TAG.sub(" ", text)
    words = set(norm(_NO_PROBLEM.sub(" sim ", text)).split())
    if "?" in text or questions != [norm(the_question(size, unit, name))] or not words <= _PLAIN_YES or not words & _SURE:
        return False
    item = _Item(name, others, (size, unit), price)
    return not any(item.leaves_a_doubt(i - at, *turn, sizes) for i, turn in enumerate(talk[:-1]))


def about(
    talk: list[Exchange], at: int, size: Decimal, unit: str, name: str, others: Collection[str], price: Decimal
) -> set[int]:
    """The messages that the reader needs, however long the talk is."""
    item = _Item(name, others, (size, unit), price)
    return {
        i
        for i, turn in enumerate(talk)
        if (i >= at and item.place(i - at, *turn) in ("price", "told")) or item.leaves_a_doubt(i - at, *turn, ())
    }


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
        by_line = [
            {t.value for t in _read(text) if t.kind == "size" and t.base == unit} for text in around if item.is_about(text)
        ]
        near = set().union(*by_line)
        loose = any(_LOOSE_ON_PAGE.search(norm(text)) and (text == line or item.is_about(text)) for text in around)
        if not sizes and near:
            refusal = Refusal(
                f"a página vende pacote de {_listed(near, unit)}",
                f"envie pack_sizes {_ends(near)}" if len(near) > 1 and near in by_line else "guarde o pacote que a página vende",
            )
        elif not sizes and (not loose or _CLOSED.search(words) or _PACK.search(words) or re.search(rf"\b{_NO}\b", words)):
            refusal = Refusal(
                f"a página não diz se vende menos de {qty(size, unit)}",
                "guarde o pacote que a página vende, ou pergunte o preço para ela",
            )
        elif not (refusal := _unproven(sizes, near, unit, "a página não mostra", item.of_it)):
            return None
    return refusal


def separate(
    talk: Collection[Exchange],
    at: int,
    sizes: Collection[Decimal],
    unit: str,
    name: str = "",
    others: Collection[str] = (),
) -> bool:
    """Two packages of fixed sizes, and not "de 150 a 300 g". In doubt they are separate, which never costs less."""
    if len(set(sizes)) < 2:
        return False
    ends = (min(sizes), max(sizes))
    item = _Item(name, others, (COUNTER, unit), None)
    heard = [(asked, text) for i, (asked, text) in enumerate(talk) if item.place(i - at, asked, text)]
    texts = [text for _, text in heard] + [asked for asked, text in heard if _yes(text)]  # she may have only confirmed them
    for piece in (piece for text in texts for piece, _ in item.pieces(text)):
        tokens = _read(piece)
        for k in range(len(tokens) - 2):
            first, joint, last = tokens[k : k + 3]
            between = joint.text == "e" and k and tokens[k - 1].text == "entre"
            if (first.value, last.value) == ends and last.base in ("", unit) and (joint.text in ("a", "ate", "-") or between):
                return False
    return True


# --------------------------------------------------------------------- the rules


def _unproven(sizes: Collection[Decimal], named: set[Decimal], unit: str, denies: str, of_it: str) -> Refusal | None:
    fix = f"envie pack_sizes {_ends(named)}" if named else "envie só os tamanhos informados, ou nenhum"
    for one in sizes:
        if one < SMALLEST_SIZE:
            return Refusal(f"um pacote de {qty(one, unit)} não existe: pack_sizes é em gramas ou ml", "1 kg é 1000 e 150 g é 150")
        if one not in named:
            return Refusal(f"{denies} pacote de {qty(one, unit)}{of_it}", fix)
    return None


def _is_per(heard: Heard, item: _Item, later: Collection[Exchange]) -> bool:
    price, size = item.price, (item.size, item.unit)
    hers = [_read(m[1]) for m in _SENTENCES.finditer(_spelled(heard.message))]
    if any(price in _per(s, size) for s in hers):
        return True
    tokens = [t for s in hers for t in s]
    if _PACK.search(norm(heard.message)) or any(t.kind in ("size", "per") for t in tokens):
        return False
    if len([t for t in tokens if t.kind in ("price", "number")]) != 1:
        return False
    return item.asked_per(heard.asked) or any(_confirms(text, size) for _, text in later)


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
        self.mine_words = set(norm(name).split())
        self.name = re.compile(rf"\b{re.escape(norm(name))}\b") if norm(name) else None
        self.own = self.mine - _KINDS  # "queijo" alone may be another cheese
        self.of_it = f" de {name}" if name else ""

    # ---- which messages count

    def place(self, distance: int, asked: str, text: str) -> str:
        """ "price": the message with the price. "told": it answers about this item, or names it. "after": she adds something, and nothing
        else was asked. "aside": the agent had asked something else. Nothing: it is about another item."""
        if distance == 0:
            return "price"
        if _name_stems(text) & self.mine or self.says_per(text):
            return "told"
        sentences = _asked_sentences(asked)
        questions = [k for k, (_, question) in enumerate(sentences) if question]
        if distance < 0 and _PACK.search(norm(text)) and self._asked_by_name(sentences) and not _of_the_pantry(sentences):
            return "told"  # "onde você compra o parmesão?", and she tells the package before the price
        if not questions and sentences and self._asks_another_price(sentences[-1][0]):
            return ""
        ours = [k for k in questions if self._asks_of_it(sentences, k)]
        if any(_HOW_IT_IS_SOLD.search(sentences[k][0]) or self._asks_less(sentences[k][0]) for k in ours):
            return "told"
        if distance > 0 and self.adds_the_lowest(asked, text):
            return "aside"
        if distance < 0 or ours != questions:
            return ""
        return "aside" if questions or self._other_amount(text) else "after"

    def _asked_by_name(self, sentences: list[tuple[str, bool]]) -> bool:
        return any(question and _name_stems(words) & self.own for words, question in sentences)

    def _asks_another_price(self, words: str) -> bool:
        """ "Agora me diz o preço do bacon.", without a question mark."""
        another = self.of_another(words) or self._names_another(words)
        return bool(_ASKS_PRICE.search(words) and _TELL_ME.search(words)) and another and not _name_stems(words) & self.own

    def adds_the_lowest(self, asked: str, text: str) -> bool:
        """ "Ah, o mínimo é 500 g", when the agent had asked the price of something else: a price is not answered with a size."""
        questions = [words for words, question in _asked_sentences(asked) if question]
        if not questions or any(_HOW_IT_IS_SOLD.search(words) for words in questions) or _amounts(text) or self.of_another(text):
            return False
        return any(
            _LOWEST.search(norm(piece)) and any(t.base == self.unit for t in _told_sizes(piece))
            for piece, _ in self.pieces(text, True)
        )

    def leaves_a_doubt(self, distance: int, asked: str, text: str, sizes: Collection[Decimal]) -> bool:
        """She said something of this item that "dá para comprar menos?" does not settle. What is not known counts as a doubt, because it
        costs only the reader."""
        sentences = _asked_sentences(asked)
        pantry = _of_the_pantry(sentences)
        pieces = list(self.pieces(_TAG.sub(" ", _NO_NEED.sub(" ", _NO_PROBLEM.sub(" ", text)))))
        if distance < 0:
            if not (_name_stems(text) & self.own or self._asked_by_name(sentences)):
                return False
            return not pantry and any(self._is_about_the_shelf(piece, sizes, before=True) for piece, _ in pieces)
        place = self.place(distance, asked, text)
        if not place:
            return False
        if _yes(text) and any(  # "é pacote de 500 g?", and she answers "isso"
            question and _PACK.search(norm(piece)) and not _OFFERS.search(norm(piece)) and self._is_about_the_shelf(piece, sizes)
            for piece, question in self.pieces(asked)
        ):
            return True
        if place == "aside" and any(q for _, q in sentences) and not (_name_stems(asked) & self.own or _amounts(asked)):
            return any(self._is_about_the_shelf(piece, sizes) for piece, _ in pieces)  # the agent had asked about the stove
        return any(question or not self._is_known(piece, sizes, pantry) for piece, question in pieces)

    def _is_about_the_shelf(self, piece: str, sizes: Collection[Decimal], before: bool = False) -> bool:
        """``before`` the price, an amount without a package is one of a recipe."""
        words = self._bare(norm(piece))
        if _HERS.search(words):
            return False
        named = [t.value for t in _read(piece) if t.kind == "size" and t.base == self.unit]
        if _PACK.search(words) or (before and _LOWEST.search(words)):
            return not named or not all(_covers(sizes, one) for one in named)
        if before:
            return bool(_CLOSED.search(words))
        caught = _CATCH.search(_ONLY.sub(" ", words) + " ")
        return bool(caught or _CLOSED.search(words) or _LOWEST.search(words)) or not all(_covers(sizes, one) for one in named)

    def _is_known(self, piece: str, sizes: Collection[Decimal], pantry: bool) -> bool:
        words = self._bare(norm(piece))
        packed = _PACK.search(words)
        wanted = (pantry or _HERS.search(words) or _WISHES.search(words)) and not packed and "menos" not in words.split()
        caught = _CATCH.search((_ONLY.sub(" ", words) if wanted else words) + " ")
        if caught or _CLOSED.search(words) or _UNSURE.search(words) or (packed and not sizes):
            return False
        known = _FINE | _AFTER | _BEFORE | _YES_FILLER | _KNOWN_BESIDE | self.mine_words | (_KNOWN_OF_SIZES if sizes else set())
        tokens = _read(piece)
        for at, token in enumerate(tokens):
            if token.kind in ("price", "number"):
                counted = token.kind == "number" and (
                    pantry or _has_package(tokens[at + 1 : at + 2])
                )  # "compro 2 pacotes de 200 g"
                fine = token.value == self.price or counted
            elif token.kind == "per":
                fine = _is(token, (self.size, self.unit))
            elif token.kind == "size":
                fine = wanted or token.value == self.size or _covers(sizes, token.value)
            else:
                fine = token.text in known or not token.text.isalpha() or bool(_PACK.fullmatch(token.text))
            if not fine:
                return False
        return True

    def _asks_of_it(self, sentences: list[tuple[str, bool]], at: int, strict: bool = False) -> bool:
        """The question is about this item, by its own words or by the sentences before it. ``strict``: it has no word that is not known."""
        words = sentences[at][0]
        if self.of_another(words):
            return False
        if _name_stems(words) & self.own:
            return True
        if self._unknown(words) if strict else self._names_another(words):
            return False
        if self.mine and self.mine <= _name_stems(words):
            return True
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

    def agrees(self, asked: str, text: str) -> bool:
        """She says yes to a price that the agent wrote for this item. A question after it, on another matter, takes the yes."""
        if norm(text).startswith("nao") or not (_yes(text) or _confirms(text, (self.size, self.unit))):
            return False
        raw = [m[1] for m in _SENTENCES.finditer(asked) if norm(m[1])]
        sentences = _asked_sentences(asked)
        for k, sentence in enumerate(raw):
            tokens = _read(sentence)
            if self.price not in _per(tokens, (self.size, self.unit)) or any(t.text == "ou" for t in tokens):
                continue
            after = [words for words, question in sentences[k + 1 :] if question]
            if all(_IS_IT_RIGHT.search(words) for words in after) and (not self.mine or self._asks_of_it(sentences, k)):
                return True
        return False

    def is_of_a_package(self, text: str) -> bool:
        """The same amount is now the price of a package, or of another measure."""
        for piece, _ in self.pieces(text, True):
            tokens = _read(piece)
            amounts = {t.value for t in tokens if t.kind in ("price", "number")}
            its_own = not amounts and _ITS_OWN_PRICE.search(norm(piece))
            if its_own and any(_is(t, (self.size, self.unit)) for t in tokens):  # "esse preço é por quilo"
                continue
            if (self.price in amounts or its_own) and not self.says_per(piece):
                if _has_package(tokens) or any(t.kind in ("size", "per") for t in tokens):
                    return True
        return False

    def says_per(self, text: str) -> bool:
        return self.price in self._prices(text)

    def _prices(self, text: str) -> set[Decimal]:
        return {one for piece, _ in self.pieces(text, True) for one in _per(_read(piece), (self.size, self.unit))}

    def has_another_price(self, asked: str, text: str) -> bool:
        """ "É 120 o quilo", or "não é 100", when she speaks of this item."""
        if not self.place(1, asked, text):
            return False
        if self._prices(text) - {self.price}:
            return True
        for piece, _ in self.pieces(text, True):
            tokens = _read(piece)
            for at, token in enumerate(tokens):
                if token.kind in ("price", "number") and token.value == self.price and _is_denied(tokens[:at]):
                    return True
        return False

    def asked_per(self, asked: str) -> bool:
        """ "Quanto custa o quilo do parmesão?" and she answers only "100 reais"."""
        sentences = _asked_sentences(asked)
        about = [k for k, (words, question) in enumerate(sentences) if question and _ASKS_PRICE.search(words)]
        return _asked_per(asked, (self.size, self.unit)) and (not self.mine or all(self._asks_of_it(sentences, k) for k in about))

    def _bare(self, words: str) -> str:
        """Without the name of the item: "frango inteiro" says nothing of how it is sold."""
        return self.name.sub(" ", words) if self.name else words

    # ---- the sizes on the shelf

    def shelf_sizes(self, asked: str, text: str, place: str) -> set[Decimal]:
        sentences = _asked_sentences(asked)
        if _of_the_pantry(sentences) and not _SHOP.search(norm(text)):
            return set()
        size_asked = any(q and _ASKS_SIZE.search(w) and self._asks_of_it(sentences, k) for k, (w, q) in enumerate(sentences))
        how_asked = any(q and _HOW_IT_IS_SOLD.search(w) for w, q in sentences)
        found: set[Decimal] = set()
        for piece, _ in self.pieces(text, place == "after"):
            words = norm(piece)
            if _HERS.search(_TO_GET.sub(" ", words)) or _NOT_CLOSED.search(words) or (place == "after" and "comprei" in words):
                continue
            tokens = [] if _WISHES.search(_TO_GET.sub(" ", words)) else _told_sizes(piece)
            if self._priced_apart(piece):
                continue
            if self.price in _amounts(piece) and not _PACK.search(words):  # "1 kg é 100 reais" is the price of the kilo
                tokens = [t for t in tokens if t.value != self.size]
            if _PACK.search(words) or (_LOWEST if place == "after" else _ANYTHING if how_asked else _SOLD_AS).search(words):
                found |= {t.value for t in tokens if t.kind == "size" and t.base == self.unit}
            tokens = _read(piece)
            bare = {t.value for t in tokens if t.kind == "number" and t.value >= SMALLEST_SIZE}
            if (
                size_asked
                and not _ASKS_PRICE.search(norm(asked))
                and all(t.kind == "number" or t.text in _ONLY_SIZES for t in tokens)
            ):
                found |= bare
        if not found and _yes(text):
            for piece, question in self.pieces(asked, False):  # the sizes may be in what she confirmed
                words = norm(piece)
                if (
                    (question or place == "price")
                    and _PACK.search(words)
                    and not re.search(r"\bmenos\b", words)
                    and not _HERS.search(words)
                    and not _OFFERS.search(words)
                ):
                    found |= {t.value for t in _read(piece) if t.kind == "size" and t.base == self.unit}
        return found

    def _priced_apart(self, piece: str) -> bool:
        """ "O pacote de 150 g sai por 25 reais", when the kilo is 100: the package has its own price."""
        if self.price is None:
            return False
        tokens = _read(piece)
        fair = [self.price * t.value / self.size for t in tokens if t.kind == "size" and t.base == self.unit]
        if not fair:
            return False
        paid = {t.value for at, t in enumerate(tokens) if t.kind == "price" or (t.kind == "number" and _is_paid(tokens, at))}
        return any(not min(fair) <= one <= max(fair) for one in paid - {self.price})

    # ---- "less" or "closed"

    def signal(self, asked: str, text: str, place: str, distance: int) -> str:
        """ "less" when she can buy less, "closed" when she cannot, "unclear" when she says both, and nothing when she says neither."""
        if answer := self._answer(asked, text):
            return answer
        told = [self._bare(norm(p)) for p, question in self.pieces(text, place == "after") if not question]
        told = [words for words in told if not _UNSURE.search(words)]
        rest = [_NO_NEED.sub(" ", _NOT_CLOSED.sub(" ", _OF_THE_SHOP.sub(" ", words))) for words in told]
        closed = [words for words in rest if _CLOSED.search(words)]
        if place == "after":
            closed = [words for words in closed if _PACK.search(words) or _HOW_IT_IS_SOLD.search(words) or "embalad" in words]
        loose = distance <= 1 or place == "told"
        loose = loose and (any(_NOT_CLOSED.search(words) for words in told) or self._says_less(text))
        if closed:
            return "unclear" if loose else "closed"
        return "less" if loose and not self._catch(text) and not self._adds(text, _LOOSE_WORDS) else ""

    def adds_something(self, text: str) -> bool:
        """Beside "9,90 cada 100 g", anything that is not known to be harmless: "vem a peça toda", "leva pelo menos meio quilo"."""
        return self._catch(text) or self._adds(text, None)

    def _adds(self, text: str, start: re.Pattern | None) -> bool:
        """A clause that is not known, from ``start`` on, or after the price when there is no ``start``."""
        begun = False
        for piece, _ in self.pieces(text, False):
            words = norm(piece)
            if begun and set(_harmless(words).split()) - _FINE - {w for w in words.split() if not w.isalpha()} - self.mine_words:
                return True
            begun = begun or bool(start.search(words) if start else _amounts(piece))
        return False

    def takes_back(self, text: str) -> bool:
        return not self.of_another(text) and any(_TAKES_BACK.search(norm(piece)) for piece, _ in self.pieces(text, True))

    def _says_less(self, text: str) -> bool:
        for piece, question in self.pieces(text, True):
            words = norm(piece)
            if self.mine_words & {
                after for before, after in zip(words.split(), words.split()[1:], strict=False) if before == "menos"
            }:
                continue  # "pode comprar menos queijo" is what the agent should do
            if not question and not re.search(rf"\b{_NO}\b", words) and not _WISHES.search(words) and not _UNSURE.search(words):
                if _LESS.search(_CHEAPER.sub(" ", words)):
                    return True
        return False

    def _catch(self, text: str) -> bool:
        """Something beside "por peso" or "sim" takes it back: "sim, na feira", "por peso, mas a peça toda"."""
        for piece, _ in self.pieces(text, False):
            words = _SAME_PRICE.sub(" ", _NOT_CLOSED.sub(" ", norm(piece)))
            if _CATCH.search(words + " ") or _PACK.search(words) or self._other_amount(piece):
                return True
            if words == norm(piece) and ("menos" in words or not _HERS.search(words)) and not _WISHES.search(words):
                if any(t.base == self.unit for t in _told_sizes(piece)):  # "pesa na hora, cada um dá uns 800 g"
                    return True
        return False

    def _answer(self, asked: str, text: str) -> str:
        """A yes or a no counts only for one clear question about this item, and the last one that the agent asked."""
        sentences = _asked_sentences(asked)
        questions = [k for k, (_, question) in enumerate(sentences) if question]
        less = [k for k in questions if self._asks_less(self._bare(sentences[k][0]))]
        closed = [k for k in questions if _asks_closed(self._bare(sentences[k][0]))]
        if len(less) + len(closed) != 1 or (less or closed) != questions[-1:] or _UNSURE.search(norm(text)):
            return ""
        if not self._asks_of_it(sentences, questions[-1], strict=True):
            return ""
        text = _TAG.sub(" ", _NO_PROBLEM.sub(" sim ", text))
        if next(_pieces(text), ("", False))[1]:  # "eles vendem menos?"
            return ""
        if not closed:
            text = _NO_NEED.sub(" sim ", text)
        hers = [norm(piece) for piece, _ in self.pieces(text, False)]
        first = _UNDER.sub("menos", norm(next(_pieces(text), ("", False))[0]))
        words = set(first.split())
        no = bool(re.search(rf"\b{_NO}\b", first))
        if no and not closed and _YES_FIRST.search(first):  # "claro que sim, por que não"
            return "unclear"
        yes = not no and words <= _PLAIN_YES and bool(words & _SURE)
        if closed:
            return "closed" if yes else "less" if no and set(norm(text).split()) <= _PLAIN_NO else ""
        if any(_NOT_CLOSED.search(piece) for piece in hers):
            return "" if self._catch(text) else "less"
        if no or any(_CLOSED.search(piece) for piece in hers):
            return "closed" if no or not words & _SURE else "unclear"
        if self._catch(text) or not (words & _SURE or _CUTS.search(first)):
            return ""
        return "less" if (yes or _CUTS.search(first)) and not self._adds(text, _ANYTHING) else "almost"

    def says_no(self, asked: str, text: str) -> bool:
        """The answer to the question is no, and not only a sentence with a package in it."""
        first = norm(next(_pieces(text), ("", False))[0])
        return bool(re.search(rf"\b{_NO}\b", first)) and self._answer(asked, text) == "closed"

    def _asks_less(self, words: str) -> bool:
        if not _ASKS_LESS.search(words) or _TWISTED.search(words):
            return False
        if "menos" not in words.split():
            return True
        limit = [t for t in _read(words.split(" menos ", 1)[-1]) if t.kind in ("size", "per")]
        return bool(limit) and limit[0].base == self.unit and limit[0].value <= self.size

    # ---- the clauses that speak of this item

    def pieces(self, text: str, strict: bool = False) -> Iterator[tuple[str, bool]]:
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


def _covers(sizes: Collection[Decimal], one: Decimal) -> bool:
    return bool(sizes) and min(sizes) <= one <= max(sizes)


def _of_the_pantry(sentences: list[tuple[str, bool]]) -> bool:
    """ "Quanto de parmesão você tem?": the answer is not on the shelf."""
    questions = [words for words, question in sentences if question]
    return bool(questions) and bool(_PANTRY.search(questions[-1])) and not _AT_THE_SHOP.search(questions[-1])


def _is_denied(before: list[_Token]) -> bool:
    """ "Não é 100", and not "não vou gastar 100"."""
    for token in reversed(before):
        if token.text == "nao":
            return True
        if token.text not in _VERBS | {"mais", "r", "$", "sao", "os", "so"}:
            return False
    return False


def _is_paid(tokens: list[_Token], at: int) -> bool:
    """ "Sai por 25", and not "1 pacote" or "com 10 fatias"."""
    before = next((t.text for t in reversed(tokens[:at]) if t.text not in ("uns", "umas", "r", "$", "so")), "")
    return before in _VERBS | {"por", "a"} and not _has_package(tokens[at + 1 : at + 2])


def _harmless(words: str) -> str:
    """What is left of a clause without the parts that say she can buy less."""
    words = _UNDER.sub("menos", words)
    for pattern in (_NOT_CLOSED, _OF_THE_SHOP, _LESS, _CUTS):
        words = pattern.sub(" ", words)
    return words


def _asked_sentences(asked: str) -> list[tuple[str, bool]]:
    return [(norm(m[1]), "?" in m[2]) for m in _SENTENCES.finditer(asked) if norm(m[1])]


def _told_sizes(piece: str) -> list[_Token]:
    """The sizes that the clause says are on the shelf. "Não vende 150 g" denies one and "menos de 1 kg" goes under it, but "não vende menos
    de 500 g" tells the smallest."""
    words = re.sub(r"\bnum (?=\w)", "em um ", norm(piece)) if _PACK.search(norm(piece)) else norm(piece)
    denied = bool(re.search(rf"\b{_NO}\b", words))
    tokens, found = _read(piece), []
    for at, token in enumerate(tokens):
        before = [t.text for t in tokens[max(0, at - 5) : at]]
        while before and before[-1] in ("de", "do", "que", "a", "o"):
            before.pop()
        under = before[-1:] in (["menos"], ["menor"]) and before[-2:-1] not in (["pelo"], ["ao"])
        if token.kind == "size" and denied == under:
            found.append(token)
    return found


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
    """Words of the other items. In "queijo minas", "queijo" tells it apart from nothing, and it does when it is the whole name."""
    counted = [_name_stems(other) for other in others]
    return set().union(*(stems if len(stems) == 1 else stems - _KINDS for stems in counted)) - _name_stems(name)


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
