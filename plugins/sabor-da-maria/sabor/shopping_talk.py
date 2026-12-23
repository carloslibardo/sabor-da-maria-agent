"""What her words say about a purchase: whether she bought it, how many, and whether it is another one or the same.

Two readings. ``said`` checks what the model understood, so it takes any wording that points that way. ``plainly`` and ``sure`` decide
alone, with nobody to check them, so one word that they do not know is enough to leave the question to her.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Iterator
from decimal import Decimal

from . import confirm, proof
from .text import norm, plain_speech

BOUGHT, NOT_BOUGHT = "comprou", "nao comprou"

_FAMILY = r"marido|esposo|esposa|mulher|filh[oa]s?|genro|nora|irma|irmao|mae|pai|net[oa]s?|menin[oa]s?|sobrinh[oa]|cunhad[oa]|vizinh[oa]|amig[oa]|gente|ele|ela|eles|elas"
_SHOPPED = r"(fiz|fizemos) (a|as) (compras?|feira)"
_DID = re.compile(
    r"\b(comprei|compramos|trouxe|trouxemos|peguei|pegamos|paguei|pagamos|(acabei|acabamos) (de comprar|comprando|trazendo)"
    r"|(consegui|deu pra) comprar|(levei|levamos)(?!.* (pra|para)\b)(?! \w+ (min|minutos?|horas?)\b)"
    r"|(gastei|gastamos)(?= [\d., ]+((reais|real|contos?) )?(n[oa]s?|com|em)\b)"
    rf"|(ta|esta|tao|estao|foi|foram|ja)( tudo| todos| todas)? comprad[oa]s?|{_SHOPPED}"
    rf"|({_FAMILY}) (\w+ )?(comprou|compraram|trouxe|trouxeram|pegou|pegaram|acabou comprando))\b"
)
_AT_HOME = r"(?!.*\b(em casa|aqui|armario|geladeira|freezer|despensa)\b)"
_DID_NOT = re.compile(
    rf"\b((({_FAMILY}) )?(nao|nem) (?!so )(\w+ )?(comprei|compramos|comprou|compraram|trouxe|trouxemos|trouxeram|peguei|pegamos|pegou"
    rf"|paguei|levei|fui|fomos|achei|encontrei|(ta|esta|tao|estao|foi|foram)( \w+)? comprad[oa]s?|{_SHOPPED})"
    rf"|nao (\w+ )?tinha\b{_AT_HOME}|(comprei|compramos|trouxe|peguei) (nada|nao(?! sei))"
    r"|nao (\w+ )?(consegui|conseguimos|cheguei a|pude|deu|deu tempo de)( pra| para)? comprar|nem deu tempo de comprar"
    r"|(acabei|acabamos) (nao comprando|sem comprar)"
    r"|devolvi|devolvemos|falt(a|ou) comprar|(?<!nao )(?<!nao me )esqueci (de (comprar|trazer|pegar)|d?[oa]s?))\b"
)
# "Se eu comprar", "vou comprar", "quase comprei", "da última vez paguei": not a purchase of this shopping.
_NOT_NOW = re.compile(
    r"\b(se|quando|caso|vou|vamos|queria|quero|ia|(?<!devolvi )quase|talvez|acho que|(mes|semana|ano) passad[oa]|(ultima|outra) vez|antigamente|sempre"
    r"|costumo)\b"
)
_LATER = re.compile(r"\b(compro|deixei|deixo|fica|ficou|acabou|tava|estava)\b")  # why something was not bought yet
# "Achei por 4,50" may be only the price of the shelf, so it is for the reader to say.
_MAYBE = re.compile(r"\b(achei|encontrei|consegui) (.+ )?por \d")
_UNSURE = re.compile(r"\b(nao (me )?(lembro|sei|tenho certeza)|sei la|acho|talvez)\b")
_TODAY = re.compile(r"\b(hoje|agora|desta vez|dessa vez)\b")
_HAVE = re.compile(r"\b(tenho|temos|sobrou|sobraram|ficou|ficaram|fiquei)\b")  # what is in the kitchen, and not what she bought
_GIVES_UP = re.compile(r"\b(desist\w+|cancel\w+|nao vou( mais)? fazer|tir[ae]\w*)\b")
_ASKED = re.compile(
    r"\b(comprou|(ficou|ficaram) com voce|voce nao ficou com|compraram|trouxe|pegou|pagou|foi comprad[oa]|fez as compras|chegou a comprar)\b"
)
_HOW_MANY = re.compile(r"\bquant[oa]s?\b")
_NONE = re.compile(r"\b(nenhum|nenhuma|zero|0|nada)\b")
_EXCEPT = re.compile(r"\b(menos|exceto|fora|tirando|sem|nada de|so nao|so faltou|so falta)\b(.*)")
# "Mais não" is written like "mas não", so it is read before the message is split.
_NO_MORE = re.compile(r"\bnao (\w+ )?(comprei|compramos|trouxe|trouxemos|peguei|pegamos) (mais (nao|nada)|nada mais)\b")
_NOTHING_ELSE = re.compile(r"\b(mais nada|nada mais|so isso)\b")
_MORE = re.compile(
    r"\b(mais(?! (ou menos|que|do que|barat\w+|car[oa]s?|cedo|tarde|nada))|outr[oa]s?(?! (mercad\w+|loja|lugar|dia|feira))|de novo)\b"
)
_MORE_COUNT = re.compile(r"\b(?:mais (\w+)|(outr[oa])\b)")
_MORE_OF = re.compile(
    r"\bmais (\w+) (?:pacot|pct|caix|lat|vidr|embalage|unidade|pote|sac|garraf|bandej|barr)\w* (?:d[eoa]s? )?(\w+)"
)
BESIDE_COOKED = "fora o que você já usou nos pratos que fez"
_MORE_ASKED = re.compile(r"\b(alem d[oae]\w*|comprou mais)\b")
_TOTAL = re.compile(r"\b(no total|ao todo|no todo|tudo junto|somando)\b")
_MONEY = re.compile(r"\b(pag(uei|amos|ou)|gast\w+|reais|real|contos?|deu|custou)\b")
_CORRECTS = re.compile(
    r"\b(me enganei|errei|engano|na verdade|corrig\w+|quer dizer|falei errado|devolvi|devolvemos"
    r"|e nao (so )?(\d+|uma?|dois|duas|tres|quatro|cinco|seis))\b"
)
_GAVE_BACK = re.compile(r"\b(devolvi|devolvemos)\b")
_RETURNED = re.compile(r"\b(devolv(i|emos|eu|eram)|troquei|trocamos)\b")  # "me devolveram 3 reais" tells it too
_KEPT = re.compile(r"\b(?:fiquei|ficamos|ficou|ficaram|sobrou|sobraram) (?:(?:so|apenas|somente|com|comigo|aqui) )*(\w+)")
_ONLY_NOW = re.compile(r"\b(hoje|agora|desta vez|dessa vez)\b(?! (tenho|sao|ficou|ficaram|fiquei))")
_AGAIN = re.compile(r"\bafinal\b")  # the agent asks once more about something that she had already told
_ONLY = re.compile(r"\b(so|somente|apenas)\b")
_NO = {"nao", "ainda nao", "nao ainda", "nada", "nada ainda", "ainda nao comprei", "nao senhora", "nao nao", "nenhum", "nenhuma"}
_YES = {"ja", "ja sim", "sim ja", "tudo", "sim tudo", "tudo sim", "ja tudo"}
_FILLER = set(
    "a ao aqui agora ai ainda as compra compras da de do e entao eu fiz feira hoje ja la lista mas mercado na nada nao no o oi ola ontem os"
    " pra para que sim so ta tem tudo tudinho todas todos viu voltei fui meu minha moca bom dia tarde noite cedo isso ne itens coisas"
    " me enganei desculpa olha acougue tambem mais outro outra mim verdade".split()
)
PACKAGE = r"(?:pacot|pct|caix|lata|latinha|vidr|embalage|unidade|pote|sac[oh]|saquinh|garraf|bandej|sache|barr|tablet)\w*"
_WERE = re.compile(rf"\b(foi|foram|era|eram) (so |apenas |somente )?\w+ {PACKAGE}")
_PACKAGES = re.compile(rf"(?<!\bcada )\b(\w+)(?: d[oa]s)? {PACKAGE}(?: d[eoa]s? (\w+))?")
_AMOUNT = re.compile(r"\b(\d+ ?(kg|g|ml|l)|\w+ (quilos?|gramas?|litros?)|mei[oa] (kg|quilo|litro))\b")
_PRICE = re.compile(r"\b(?:(?:paguei|pagamos|por|deu|gastei|custou) \d+(?: \d+)?|\d+(?: \d+)? (?:reais|real|contos?))\b")
# "18 reais cada", "a 18 o pacote", "cada pacote custou 18". In "1 kg cada por 57", the "cada" is of the size.
_SIZE_EACH = re.compile(
    r"\b(\d+ ?(kg|g|ml|l)|quilos?|gramas?|litros?) cada( uma?)?\b|\bcada( uma?)? (de|com|tem|pesa) \d+ ?(kg|g|ml|l)\b"
)
_EACH = re.compile(rf"\bcada\b|\b([oa]|por|n[oa]|pel[oa]) ({PACKAGE}|quilo|kilo|kg|litro)\b")
_AT_PRICE = re.compile(r"\ba (r )?\d|\d (?:(?:reais|real|contos?) )?(a|por) (peca|cabeca)\b")
_PAID = re.compile(
    r"\b(?:paguei|pagamos|por|deu|gastei|custou|custaram)\s+(?:R\$\s*)?(\d+(?:[.,]\d{1,2})?)(?![\d.,]*\s*(?:kg|g|ml|l|pacot|caix)\w*\b)"
    r"|R\$\s*(\d+(?:[.,]\d{1,2})?)|(\d+(?:[.,]\d{1,2})?|\w+)\s+(?:reais|real|contos?)\b",
    re.IGNORECASE,
)
_SAID = (
    rf"(?:\d+(?:[.,]\d{{1,2}})?|(?:{'|'.join(proof.NUMBER_WORDS)})(?:\s+e\s+(?:{'|'.join(proof.NUMBER_WORDS)}))*)(?![\w.,]*\d)\b"
)
# "Foi 65", "saiu por 65", "comprei o frango, 65": what it cost, without the currency. It may be a count too, so only the account can tell.
_BARE_PRICE = re.compile(
    rf"\b(?:foi|foram|saiu|sa[ií]ram|ficou|ficaram|total|tudo)\s+(?:(?:em|por|a|de|tudo|s[oó])\s+)*({_SAID})"
    rf"(?!\s*(?:h|horas?|min\w*|dias?|semanas?|vez(?:es)?|kg|g|ml|l|quilos?|gramas?|litros?|pe[çc]as?|por[çc]\w+|pessoas?|d[eoa]s?|{PACKAGE})\b)"
    rf"|(?<!\bdia )(?<!\b[àa]s )(?<!\bat[eé] )(?<!\b[dn]os )(?<!\bpra )(?<!\bpara )\b({_SAID})(?=\s*(?:$|(?:ao todo|tudo|cada|e|com|n[oa]s?|os|as|hoje|ontem)\b))",
    re.IGNORECASE,
)
_NOT_PAID = re.compile(
    r"\b(sobr\w+|troco|tenho|temos|falta\w*|tinha|resta\w*|custa|custam|(?<!com )(?<!com o )desconto|economiz\w+|mais (barat\w+|car[oa]))\b"
)
_PRICE_OF = re.compile(r"(?:(?:reais|real|contos?) )?(?:so )?(?:n[oa]s?|pel[oa]s?|d[eoa]s?|em)\b")  # "43 reais na costela"
_NEXT_ITEM = re.compile(rf"\s+e\s+(?=\w+\s+(?:d[oa]s\s+)?{PACKAGE})", re.IGNORECASE)
_BY_SIZE = re.compile(r"\b(cada|o|por|no|pelo) (quilo|kilo|kg|litro)\b")
_BESIDE = set(
    "casa tinha aquele aquela esse essa mesmo claro senhora preco perdao ah ih gente fiquei comigo sao foi foram era eram dos das nos nas pelo pela pelos pelas".split()
)
_NOT_ALL = re.compile(r"\bnao (\w+ )?(\w+ (tudo|todos|todas)|paguei|pagamos)\b")  # nor is what she still owes
_COUNTING = re.compile(
    rf"\d+(kg|g|ml|l)?|{PACKAGE}|kg|g|ml|l|quilos?|gramas?|litros?|mei[oa]|reais|real|centavos|contos?|cada|por|em|um|uma"
)


def said(heard: proof.Heard, name: str, others: Collection[str] = ()) -> str:
    """Did she buy it? ``BOUGHT``, ``NOT_BOUGHT``, or nothing when her words do not settle it. The last thing she said counts."""
    now_said = _said(heard.message, heard.asked, name, others)
    for text in heard.later:
        now_said = _said(text, "", name, others) or now_said
    return now_said


def plainly(heard: proof.Heard, name: str, others: Collection[str] = ()) -> str:
    """The same, only when every word about buying is understood. What she said before this message may be about another shopping."""
    found = ""
    for text in (heard.message, *heard.later):
        verdict = _plainly(text, name, others)
        if verdict is None:
            return ""
        found = verdict or found
    return found


def talks_of_buying(heard: proof.Heard) -> bool:
    words = norm(plain_speech(heard.message))
    return bool(
        _DID.search(words)
        or _DID_NOT.search(words)
        or _MAYBE.search(words)
        or corrects(heard)
        or _ASKED.search(_question(heard.asked))
    )


def answers(heard: proof.Heard, name: str, others: Iterable[str]) -> bool:
    """The agent had just asked whether she bought this."""
    asked = _question(heard.asked)
    return bool(_ASKED.search(asked)) and (_is_named(asked, name, others) or not _names(asked, others))


def speaks_of(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """This item, by its name or in answer to a question about it. "Não comprei nada" is about the list."""
    others = [o for o in others if norm(o) != norm(name)]
    return _is_named(norm(plain_speech(heard.message)), name, others) or answers(heard, name, others)


def about_today(heard: proof.Heard) -> bool:
    return bool(_TODAY.search(norm(plain_speech(heard.message))))


def more(heard: proof.Heard, name: str, others: Collection[str], packs: int | None = None) -> bool:
    """Another purchase, besides the ones she told about. "Não quero mais fazer, mas comprei 1" is not.

    ``packs`` is what the model understood. In "comprei mais 2, no total são 3" it says which of the two numbers is being saved.
    """
    if _pieces_with_more(heard, BOUGHT, name, others):
        return packs is None or packs != in_total(heard) or packs == one_more(heard, name, others)
    if adds_up(heard, packs):
        return False
    if asked_total(heard) and (_adds(heard) or only_now(heard)):
        return True  # "No total, quantas?" "Mais 2"
    return asked_for_more(heard, name, others) and not in_all(heard, name, others) and not corrects(heard)


def one_more(heard: proof.Heard, name: str, others: Collection[str]) -> int | None:
    """The 2 of "comprei mais 2"."""
    pieces = _pieces_with_more(heard, BOUGHT, name, others) or (_now(heard.message) if asked_total(heard) else [])
    counts = [_more_count(words) for words in pieces]
    return next((n for n in counts if n is not None), None)


def more_of(heard: proof.Heard, name: str) -> int | None:
    """The 1 of "mais 1 pote de manteiga", beside whatever she says of other items."""
    words = norm(plain_speech(heard.message))
    if _TOTAL.search(words) or _CORRECTS.search(words) or _HAVE.search(words) or asked_total(heard):
        return None
    found = {proof.number_word(count) for count, what in _MORE_OF.findall(words) if _stems(what) & _stems(name)}
    return found.pop() if len(found) == 1 else None


def only_now(heard: proof.Heard) -> bool:
    """The number is of today: "agora comprei 2". In "agora tenho 3" it is not."""
    return bool(_ONLY_NOW.search(norm(plain_speech(heard.message))))


def adds_up(heard: proof.Heard, packs: int | None) -> bool:
    """ "No total, quantas?" "3 da primeira vez e mais 2 agora": the total is the sum."""
    words = _PRICE.sub(" ", " ".join(_now(heard.message))).split()
    counts = [n for w in words if (n := proof.number_word(w)) is not None]
    asked = _question(heard.asked)
    how_many = asked_total(heard) or bool(_MORE_ASKED.search(asked) and _HOW_MANY.search(asked))
    return how_many and len(counts) > 1 and packs == sum(counts)


def says_total(heard: proof.Heard) -> bool:
    return bool(_TOTAL.search(norm(plain_speech(heard.message))))


def says_no(heard: proof.Heard) -> bool:
    return _negates(norm(plain_speech(heard.message)))


def tells_another(heard: proof.Heard) -> bool:
    """One more purchase, and not a new number for the one that she was asked about: "sim, e hoje comprei 2"."""
    words = norm(plain_speech(heard.message))
    if says_no(heard) or re.search(r"\bmas\b", words):
        return bool(re.search(r"\balem d", words))
    return _adds(heard) or (says_bought(heard) and not only_pays(heard))


def says_more_than_yes(heard: proof.Heard) -> bool:
    return bool(
        re.search(
            r"\b(e(?! (deu|paguei|pagamos|gastei|custou|foi|foram)\b)|tambem|outr[oa]s?|os dois|as duas|amb[oa]s)\b",
            norm(plain_speech(heard.message)),
        )
    )


def says_only(heard: proof.Heard) -> bool:
    return bool(_ONLY.search(norm(plain_speech(heard.message))))


def adds(heard: proof.Heard) -> bool:
    return _adds(heard)


def says_what_stayed(heard: proof.Heard) -> bool:
    return bool(re.search(r"\b(fiquei|ficou|ficaram|sobrou|sobraram)\b", norm(plain_speech(heard.message))))


def in_total(heard: proof.Heard) -> int | None:
    """The 3 of "no total são 3"."""
    for words in _now(heard.message):
        if _TOTAL.search(words):
            return next((n for w in _PRICE.sub(" ", words).split() if (n := proof.number_word(w)) is not None), None)
    return None


def stayed(heard: proof.Heard, paid: object = None) -> int | None:
    """Her answer to "no total, quantas?". What she gave back is not it: in "devolvi 1, fiquei com 2" it is 2."""
    if not asked_total(heard) or _adds(heard) or only_now(heard):
        return None
    words = " ".join(w for w in _now(heard.message) if _verb(w) != NOT_BOUGHT)
    if paid is not None:  # in "fiquei com 2, 40 reais" the 2 is not the reais of 40 cents
        words = re.sub(rf"\b(paguei |por )?{re.escape(norm(str(paid)))} (reais|real)\b", " ", words)
    return next((n for w in _PRICE.sub(" ", words).split() if (n := proof.number_word(w)) is not None and n != paid), None)


def stayed_weight(heard: proof.Heard) -> bool:
    """The same answer for what is sold by weight: "fiquei com 800 g"."""
    pieces = [w for w in _now(heard.message) if _verb(w) != NOT_BOUGHT]
    return asked_total(heard) and not (_adds(heard) or only_now(heard)) and any(_AMOUNT.search(w) for w in pieces)


def none_left(heard: proof.Heard) -> bool:
    return bool(re.search(r"\b(nenhuma?|zero|0)\b", norm(heard.message)))


def gives_back(heard: proof.Heard) -> bool:
    return bool(_GAVE_BACK.search(norm(plain_speech(heard.message))))


def returned(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """A package or its money went back to the shop, and she names nothing else that it could be."""
    words = norm(plain_speech(heard.message))
    return bool(_RETURNED.search(words)) and not _names(words, [o for o in others if not _stems(o) & _stems(name)])


def kept(heard: proof.Heard) -> int | None:
    """The 2 of "devolvi 1, então fiquei com 2"."""
    counts = {proof.number_word(word) for word in _KEPT.findall(norm(plain_speech(heard.message)))}
    return counts.pop() if len(counts) == 1 else None


def gives_another_back(heard: proof.Heard) -> bool:
    return gives_back(heard) and _adds(heard)


def not_these(heard: proof.Heard, name: str, others: Collection[str]) -> set[int]:
    """The numbers of what she did not buy or gave back: the 1 of "devolvi um frango"."""
    others = [o for o in others if not _stems(o) & _stems(name)]
    pieces = [w for w in _now(heard.message) if _verb(w) == NOT_BOUGHT and (_is_named(w, name, others) or not _names(w, others))]
    return _counts(pieces)


def only_some(heard: proof.Heard, name: str, others: Collection[str]) -> set[int]:
    """ "Você já comprou 3?" "Não, só um": how many she did buy. The short answer has no verb of its own."""
    asked, words = _question(heard.asked), norm(plain_speech(heard.message))
    if (
        not answers(heard, name, [o for o in others if norm(o) != norm(name)])
        or _TOTAL.search(asked)
        or _MORE_ASKED.search(asked)
    ):
        return set()
    if _UNSURE.search(words) or any(_verb(w) == NOT_BOUGHT for w in _now(heard.message)):
        return set()
    return _counts(_now(heard.message)) - {0} if _ONLY.search(words) or says_no(heard) else set()


def _counts(pieces: list[str]) -> set[int]:
    words = " ".join(_AMOUNT.sub(" ", _PRICE.sub(" ", w)) for w in pieces).split()
    return {value for w in words if (value := proof.number_word(w)) is not None}


def named(text: str, name: str, others: Collection[str]) -> bool:
    return _is_named(norm(text), name, [o for o in others if norm(o) != norm(name)])


def unknown_beside(words: str, known: Collection[str]) -> bool:
    return _unknown(" ".join(w for w in words.split() if w not in known), counts=True)


def no_more(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """She bought nothing besides what she had told: "não comprei outro", or a no to "você comprou mais?"."""
    if nothing_more(heard) or (_pieces_with_more(heard, NOT_BOUGHT, name, others) and not gives_back(heard)):
        return True
    return asked_for_more(heard, name, others) and not corrects(heard)


def nothing_more(heard: proof.Heard) -> bool:
    return bool(_NO_MORE.search(norm(heard.message)))


def says_not_bought(heard: proof.Heard) -> bool:
    return any(_verb(words) == NOT_BOUGHT for words in _now(heard.message))


def says_bought(heard: proof.Heard) -> bool:
    return any(_verb(words) == BOUGHT for words in _now(heard.message))


def only_those(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """ "Você comprou mais?" "Não, comprei só 1": she repeats what she had told, and it is not another one."""
    asked, bought = _question(heard.asked), [w for w in _now(heard.message) if _verb(w) == BOUGHT]
    if not asked_for_more(heard, name, others) or _HOW_MANY.search(asked) or any(_MORE.search(w) for w in bought):
        return False
    return any(_ONLY.search(words) for words in bought) and not norm(heard.message).startswith("sim")


def unclear_only(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """ "Além disso, quantas você comprou?" "Só 2": two more, or two in all."""
    asked, words = _question(heard.asked), norm(plain_speech(heard.message))
    return bool(
        asked_for_more(heard, name, others) and _HOW_MANY.search(asked) and _ONLY.search(words) and not _MORE.search(words)
    )


def sure(heard: proof.Heard, name: str, others: Collection[str], known_too: Collection[str] = ()) -> bool:
    """Every word about the purchase is understood, and there is one thing that it can be about.

    A purchase of the account changes only then. The list is of what is known to be safe, because she has too many ways to say the rest.
    """
    others = [o for o in others if not _stems(o) & _stems(name)]
    sentences: dict[int, list[str]] = {}
    for clause in proof.clauses(heard.message):
        sentences.setdefault(clause.sentence, []).append(clause.words)
    marked, elsewhere = False, False
    for words in (" ".join(clauses) for clauses in sentences.values()):
        plain = _TODAY.sub(" ", _without_verb(words))
        for marker in (_CORRECTS, _TOTAL, _MORE, _ONLY):
            plain, found = marker.subn(" ", plain)
            marked = marked or bool(found)
        elsewhere = elsewhere or _names(words, others)
        about = plain != words or _names(words, [name, *others]) or any(proof.number_word(w) is not None for w in words.split())
        named = _stems(name).union(*(_stems(o) for o in others))
        rest = " ".join(w for w in plain.split() if w not in _BESIDE and w not in known_too and not _stems(w) & named)
        if about and (_unknown(rest, counts=True) or _NOT_ALL.search(words)):
            return False
    return not (marked and elsewhere)


def corrects_another(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """ "Devolvi o camarão. Comprei 2 caixinhas de creme": it does not say that the first creme is gone."""
    words = norm(plain_speech(heard.message))
    return bool(_CORRECTS.search(words)) and _names(words, [o for o in others if not _stems(o) & _stems(name)])


def asked_for_more(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    return bool(_MORE_ASKED.search(_question(heard.asked))) and answers(heard, name, [o for o in others if norm(o) != norm(name)])


def asked_total(heard: proof.Heard) -> bool:
    asked = _question(heard.asked)
    return bool(_ASKED.search(asked) and _TOTAL.search(asked))


def asked_what_stayed(heard: proof.Heard) -> bool:
    return asked_total(heard) and bool(re.search(r"\bfic(ou|aram) com voce\b", _question(heard.asked)))


def beside_the_cooked(heard: proof.Heard) -> bool:
    """The agent asked for the total without what the cooked dishes used."""
    return asked_total(heard) and norm(BESIDE_COOKED) in _question(heard.asked)


def in_all(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """She counts every package she bought: "no total comprei 3"."""
    said = any(_TOTAL.search(words) and not _MONEY.search(words) for words in _now(heard.message))
    return said or only_those(heard, name, others) or (asked_total(heard) and not (_adds(heard) or only_now(heard)))


def paid_in_all(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    return in_all(heard, name, others) or bool(_TOTAL.search(norm(heard.message)))


def corrects(heard: proof.Heard) -> bool:
    return bool(_CORRECTS.search(norm(plain_speech(heard.message)))) or asked_again(heard)


def asked_again(heard: proof.Heard) -> bool:
    asked = _question(heard.asked)
    return bool(_ASKED.search(asked) and _AGAIN.search(asked))


def each_price(heard: proof.Heard, name: str, others: Collection[str]) -> list[tuple[Decimal, bool]]:
    """The prices she may be telling of one package, or of one kilo (then the second value is true)."""
    others = [o for o in others if not _stems(o) & _stems(name)]
    found = []
    for part in (part for clause in proof.clauses(heard.message) for part in _NEXT_ITEM.split(clause.raw)):
        text = _SIZE_EACH.sub(" ", norm(part))
        if _EACH.search(text) and (_is_named(text, name, others) or not _names(text, others)):
            found += [(price, bool(_BY_SIZE.search(text))) for price in proof.prices(part)]
    return found


def maybe_each(heard: proof.Heard, name: str, others: Collection[str]) -> set[Decimal]:
    """ "2 pacotes a 25 reais", "25 o frango": most likely the price of each one, and she is asked when it was saved as the total."""
    others, found = [o for o in others if not _stems(o) & _stems(name)], set()
    for part in (part for clause in proof.clauses(heard.message) for part in _NEXT_ITEM.split(clause.raw)):
        text = norm(part)
        named = any(_stems(w) & _stems(name) for w in re.findall(r"\d (?:(?:reais|real|contos?) )?[oa] (\w+)", text))
        if (_AT_PRICE.search(text) or named) and not _names(text, others):
            found |= proof.prices(part)
    return found


def told_prices(heard: proof.Heard, name: str, others: Collection[str]) -> set[Decimal]:
    """Money that she says this cost, also when the model left it out. A price goes with the last thing that she named before it."""
    return _numbers_of(heard, name, others, _PAID)


def bare_prices(heard: proof.Heard, name: str, others: Collection[str]) -> set[Decimal]:
    """Numbers without the currency that stand where a price does: "comprei o frango, foi 65"."""
    return _numbers_of(heard, name, others, _BARE_PRICE)


def _numbers_of(heard: proof.Heard, name: str, others: Collection[str], pattern: re.Pattern) -> set[Decimal]:
    others, found, owner = [o for o in others if not _stems(o) & _stems(name)], set(), ""
    for part in (part for clause in proof.clauses(heard.message) for part in _NEXT_ITEM.split(clause.raw)):
        text = norm(part)
        if not (_NOT_PAID.search(text) or _NOT_NOW.search(text)):
            for match in pattern.finditer(part):
                before, after = _whose(part[: match.start()], name, others), part[match.end() :]
                next_to = _whose(after, name, others)[:1]
                if not before and not _PRICE_OF.match(norm(after)) and owner:
                    next_to = [owner]  # "Comprei o frango, paguei 43 e peguei 3 de costela"
                near = before[-1:] or next_to
                word = next(g for g in match.groups() if g)
                value = Decimal(word.replace(",", ".")) if word[0].isdigit() else _spelled(word)
                if value and (near[0] if near else owner) != "other":
                    found.add(Decimal(value))
        owner = (_whose(part, name, others) or [owner])[-1]
    return found


def _spelled(words: str) -> int | None:
    """ "Sessenta e cinco" is 65."""
    parts = [proof.number_word(w) for w in norm(words).split() if w != "e"]
    return None if None in parts else sum(parts)


def prices_by_name(heard: proof.Heard, name: str, others: Collection[str]) -> set[Decimal]:
    """The 22 of "9,50 no creme e 22 no requeijão"."""
    said = re.findall(r"(\d+(?:[.,]\d{1,2})?)\s+(?:reais\s+)?n[oa]s?\s+(\w+)", heard.message, re.IGNORECASE)
    return {Decimal(value.replace(",", ".")) for value, what in said if _whose(what, name, others) == ["mine"]}


def _whose(text: str, name: str, others: Collection[str]) -> list[str]:
    """The things that a piece of the message names, in order: this item, or another one."""
    marks = ["mine" if _stems(w) & _stems(name) else "other" if _names(w, others) else "" for w in norm(text).split()]
    return [m for m in marks if m]


def pieces_of(heard: proof.Heard, name: str) -> int | None:
    """The 2 of "comprei 2 frangos". They may be packages, or the 3 potatoes of one package."""
    for words in _brought(heard.message):
        for count, what in re.findall(r"\b(\w+) (?=(\w+))", words):
            if (value := proof.number_word(count)) is not None and _stems(what) & _stems(name):
                return value
    return None


def only_pays(heard: proof.Heard) -> bool:
    """ "Paguei 6 reais no creme" gives the price of something, and does not say that it is a new purchase."""
    verbs = {match[1] for words in _now(heard.message) for match in _DID.finditer(words)}
    return bool(verbs) and verbs <= {"paguei", "pagamos"}


def denies_by_herself(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """She says it in her own words, about any day. A "não" to a question answers only that question."""
    words = norm(plain_speech(heard.message))
    return _said(heard.message, "", name, others) == NOT_BOUGHT and not _TODAY.search(words)


def had_at_home(heard: proof.Heard) -> bool:
    words = norm(plain_speech(heard.message))
    return bool(re.search(r"(?<!nao )\b(ja tinha(?! acabado)|tinha (\w+ )*(em casa|aqui))\b", words))


def packages(heard: proof.Heard, name: str, others: Iterable[str], paid: object = None) -> int | None:
    """How many packages of this she says that she bought. A number that is money, as ``paid`` is, does not count them."""
    text = " ".join(_brought(heard.message))
    alone = not _names(text, [o for o in others if not _stems(o) & _stems(name)])
    for count, what in _PACKAGES.findall(text):
        value = proof.number_word(count)
        if value is not None and (_stems(what) & _stems(name) or (alone and (not what or not _is_product(what)))):
            return value
    if alone and _HOW_MANY.search(_question(heard.asked)):
        text = _PRICE.sub(" ", text)
        return next((v for w in text.split() if (v := proof.number_word(w)) is not None and v != paid), None)
    return None


def weighs(heard: proof.Heard, name: str, others: Iterable[str]) -> bool:
    """She says how much of it came home, in kilos or litres."""
    alone = not _names(norm(heard.message), [o for o in others if not _stems(o) & _stems(name)])
    return any(_AMOUNT.search(words) and (alone or _is_named(words, name, others)) for words in _brought(heard.message))


# ------------------------------------------------------------------- inside a message


def _said(message: str, asked: str, name: str, others: Collection[str]) -> str:
    asked = _question(asked)
    others = [o for o in others if norm(o) != norm(name)]
    elsewhere = bool(_ASKED.search(asked)) and _names(asked, others) and not _is_named(asked, name, others)
    about = bool(_ASKED.search(asked)) and not elsewhere
    found, verb, sentence, last = "", "", -1, False  # ``last``: this item was the last thing that the sentence named
    clauses = proof.clauses(message)
    fixes = bool(_CORRECTS.search(norm(plain_speech(message))))
    for clause, words in _pieces(clauses):
        if clause.sentence != sentence:
            sentence, verb, last = clause.sentence, "", False
        own = _verb(words) or (BOUGHT if fixes and _WERE.search(words) else "")  # "Na verdade foram 2 pacotes"
        named = _is_named(words, name, others)
        repeats = bool(own) and last and not _unknown(_without_verb(words), counts=True)  # "Não comprei 3, comprei 2"
        last = named or (last and not _names(words, others))
        if clause.question or _NOT_NOW.search(words):
            verb = ""
            continue
        verb = own or verb
        left_out = _EXCEPT.search(words)
        if left_out and not (own == NOT_BOUGHT and left_out[1] == "so nao"):  # "só não achei" has its own verb
            if left_out[1].startswith("so falt") and _is_named(left_out[2], name, others):
                found = NOT_BOUGHT
                continue
            if verb and _is_named(left_out[2], name, others):
                found = NOT_BOUGHT if verb == BOUGHT else BOUGHT
                continue
            words = words[: left_out.start()]
            named = _is_named(words, name, others)
        if named:
            if not own and verb == NOT_BOUGHT and _ONLY.search(words):
                found = BOUGHT  # "Não achei a batata, só o creme"
            elif own or (verb and not _negates(words) and (verb == NOT_BOUGHT or _only_lists(words, name, others))):
                found = verb
            elif not verb and about and not _negates(words):
                found = BOUGHT  # "Já comprou o creme e a manteiga?" "Só o creme"
        elif repeats:
            found = own
        elif own and not elsewhere and not _NOTHING_ELSE.search(words) and not _unknown(_without_verb(words), counts=about):
            found = own
    return found or (_answer(message, clauses, asked, others) if about else "")


def _answer(message: str, clauses: list, asked: str, others: Collection[str]) -> str:
    """A short reply to "você já comprou?", with whatever she adds after the yes or the no."""
    if not clauses:
        return ""
    words, first = " ".join(c.words for c in clauses), clauses[0].words
    if _names(words, others):
        return NOT_BOUGHT if _ONLY.search(words) and not any(_verb(c.words) for c in clauses) else ""
    if _UNSURE.search(words) or any(c.question for c in clauses):
        return ""
    verbs = {_verb(c.words) for c in clauses if not _NOT_NOW.search(c.words)}
    if first in _NO or (_HOW_MANY.search(asked) and _NONE.search(words)):
        return "" if BOUGHT in verbs else NOT_BOUGHT
    if _NOT_NOW.search(words) or NOT_BOUGHT in verbs or _negates(words):
        return ""
    counted = _HOW_MANY.search(asked) and proof.numbers(message)
    return BOUGHT if first in _YES or confirm.only_yes(clauses[0].raw) or counted else ""


def _plainly(message: str, name: str, others: Collection[str]) -> str | None:
    """Nothing when the message does not speak of buying it, and None when it may, in words that are not all understood."""
    found = ""
    for clause, words in _pieces(proof.clauses(message)):
        own, near = _verb(words), bool(_stems(words) & _stems(name))
        if not own and (_GIVES_UP.search(words) or _HAVE.search(words)):
            continue
        if clause.question or _NOT_NOW.search(words):
            if own and near:
                return None
            continue
        if _EXCEPT.search(words) or _NOTHING_ELSE.search(words) or (near and not own):
            return None
        if not own:
            continue
        rest = _without_verb(words)
        if near:
            known = _stems(name).union(*(_stems(o) for o in others))
            rest = " ".join(w for w in rest.split() if not _stems(w) & known)
            if not _stems(name) <= _stems(words) or _unknown(rest, counts=True):
                return None
        elif _unknown(rest):
            continue
        if found and found != own:
            return None
        found = own
    return found


def listed(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """She names it in the list that follows "comprei". In "comprei o creme e vi o camarão a 30 reais" the list ends at "vi"."""
    known = _stems(name).union(*(_stems(o) for o in others))
    for words in _now(heard.message):
        list_of = []
        for word in _without_verb(_EXCEPT.sub(" ", words)).split():
            if not _stems(word) & known and _unknown(word, counts=True):
                break
            list_of.append(word)
        if _is_named(" ".join(list_of), name, [o for o in others if norm(o) != norm(name)]):
            return True
    return False


def _now(message: str) -> list[str]:
    """The pieces of the message that speak of this shopping."""
    return [words for clause, words in _pieces(proof.clauses(message)) if not (clause.question or _NOT_NOW.search(words))]


def _brought(message: str) -> list[str]:
    """Without what she has at home, and without what she did not buy when she also says what she did."""
    found = [words for words in _now(message) if _verb(words) or not _HAVE.search(words)]
    bought = [words for words in found if _verb(words) != NOT_BOUGHT]
    return bought if any(_verb(words) for words in bought) else found


def _pieces_with_more(heard: proof.Heard, verb: str, name: str, others: Collection[str]) -> list[str]:
    others = [o for o in others if norm(o) != norm(name)]
    pieces = [words for words in _now(heard.message) if _verb(words) == verb and _MORE.search(words)]
    return [words for words in pieces if _is_named(words, name, others) or not _names(words, others)]


def _adds(heard: proof.Heard) -> bool:
    return bool(_MORE.search(norm(plain_speech(heard.message))))


def _more_count(words: str) -> int | None:
    found = _MORE_COUNT.search(words)
    return None if not found else 1 if found[2] else proof.number_word(found[1])


def _only_lists(words: str, name: str, others: Collection[str]) -> bool:
    """One verb covers a list of things. "Comprei o creme, o camarão tava caro" is not a list."""
    known = _stems(name).union(*(_stems(o) for o in others))
    return not _unknown(" ".join(w for w in words.split() if not _stems(w) & known), counts=True)


def _pieces(clauses: list) -> Iterator[tuple]:
    """ "Comprei o frango e não achei o creme" says two things, one for each verb."""
    for clause in clauses:
        start = 0
        for joint in re.finditer(r" (?:(?:e|mas) |(?=so nao ))", clause.words):
            before, after = clause.words[start : joint.start()], clause.words[joint.end() :]
            if (_verb(before) or _GIVES_UP.search(before)) and (_verb(after) or _GIVES_UP.search(after) or _LATER.search(after)):
                yield clause, before
                start = joint.end()
        yield clause, clause.words[start:]


def _verb(words: str) -> str:
    return NOT_BOUGHT if _DID_NOT.search(words) else BOUGHT if _DID.search(words) else ""


def _without_verb(words: str) -> str:
    return _DID.sub(" ", _DID_NOT.sub(" ", words))


def _unknown(words: str, counts: bool = False) -> bool:
    """Something here is not a filler, so the sentence may be about another thing. With ``counts``, numbers and packages are known too."""
    return any(w not in _FILLER and not (counts and (_COUNTING.fullmatch(w) or proof.number_word(w))) for w in words.split())


def _is_product(word: str) -> bool:
    return word not in _FILLER and not _COUNTING.fullmatch(word)


def _negates(words: str) -> bool:
    return bool(re.search(r"\b(nao|nem|sem|falta|faltou)\b", words))


def _question(asked: str) -> str:
    """The last question of the agent, which is the one that a short answer replies to. A question about the past is not about this."""
    questions = [match[1] for match in proof.sentences(asked) if "?" in match[2]]
    words = norm(questions[-1]) if questions else ""
    return "" if re.search(r"\b(ultima|outra) vez\b", words) else words


def _stems(text: str) -> set[str]:
    return {w[:5].rstrip("s") for w in norm(text).split() if len(w) > 2 and w not in ("com", "sem", "dos", "das")}


def _is_named(words: str, name: str, others: Iterable[str]) -> bool:
    """She names it, and not another thing that shares a word with it: "leite" is not "creme de leite" when both are on the list."""
    here = _stems(words)
    mine = here & _stems(name)
    return bool(mine) and not any(
        mine < (here & _stems(o)) or (mine == here & _stems(o) and _stems(o) < _stems(name)) for o in others
    )


def _names(words: str, items: Iterable[str]) -> bool:
    return any(_stems(words) & _stems(item) for item in items)
