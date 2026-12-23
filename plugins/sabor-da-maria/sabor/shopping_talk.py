"""What her words say about a purchase: whether she bought it, how many, and whether it is another one or the same.

Two readings. ``said`` checks what the model understood, so it takes any wording that points that way. ``plainly`` decides alone, with
nobody to check it, so one word it does not know is enough to leave the question to her.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Iterator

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
    r"\b(se|quando|caso|vou|vamos|queria|quero|ia|quase|talvez|acho que|(mes|semana|ano) passad[oa]|(ultima|outra) vez|antigamente|sempre"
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
    r"\b(comprou|(ficou|ficaram) com voce|compraram|trouxe|pegou|pagou|foi comprad[oa]|fez as compras|chegou a comprar)\b"
)
_HOW_MANY = re.compile(r"\bquant[oa]s?\b")
_NONE = re.compile(r"\b(nenhum|nenhuma|zero|0|nada)\b")
_EXCEPT = re.compile(r"\b(menos|exceto|fora|tirando|so nao|so faltou|so falta)\b(.*)")
_NOTHING_ELSE = re.compile(r"\b(mais nada|nada mais|so isso)\b")
_MORE = re.compile(r"\b(mais(?! (ou menos|que|do que|barat\w+|car[oa]s?|cedo|tarde|nada))|outr[oa]s?|de novo)\b")
_MORE_COUNT = re.compile(r"\b(?:mais (\w+)|(outr[oa])\b)")
_MORE_ASKED = re.compile(r"\b(alem d[oae]\w*|comprou mais)\b")
_TOTAL = re.compile(r"\b(no total|ao todo|no todo|tudo junto|somando)\b")
_MONEY = re.compile(r"\b(pag(uei|amos|ou)|gast\w+|reais|real|contos?|deu|custou)\b")
_CORRECTS = re.compile(
    r"\b(me enganei|errei|engano|na verdade|corrig\w+|quer dizer|falei errado|devolvi|devolvemos"
    r"|e nao (so )?(\d+|uma?|dois|duas|tres|quatro|cinco|seis))\b"
)
_AGAIN = re.compile(r"\bafinal\b")  # the agent asks once more about something that she had already told
_EACH = re.compile(r"\bcada\b")
_ONLY = re.compile(r"\b(so|somente|apenas)\b")
_NO = {"nao", "ainda nao", "nao ainda", "nada", "nada ainda", "ainda nao comprei", "nao senhora", "nao nao", "nenhum", "nenhuma"}
_YES = {"ja", "ja sim", "sim ja", "tudo", "sim tudo", "tudo sim", "ja tudo"}
_FILLER = set(
    "a ao aqui agora ai ainda as compra compras da de do e entao eu fiz feira hoje ja la lista mas mercado na nada nao no o oi ola ontem os"
    " pra para que sim so ta tem tudo tudinho todas todos viu voltei fui meu minha moca bom dia tarde noite cedo isso ne itens coisas"
    " me enganei desculpa olha acougue tambem mais outro outra mim verdade".split()
)
_PACKAGE = r"(?:pacot|pct|caix|lata|latinha|vidr|embalage|unidade|pote|sac[oh]|saquinh|garraf|bandej|sache|barr|tablet)\w*"
_WERE = re.compile(rf"\b(foi|foram|era|eram) (so |apenas |somente )?\w+ {_PACKAGE}")
_PACKAGES = re.compile(rf"\b(\w+)(?: d[oa]s)? {_PACKAGE}(?: d[eoa]s? (\w+))?")
_AMOUNT = re.compile(r"\b(\d+ ?(kg|g|ml|l)|\w+ (quilos?|gramas?|litros?)|mei[oa] (kg|quilo|litro))\b")
_PRICE = re.compile(r"\b(?:(?:paguei|pagamos|por|deu|gastei|custou) \d+(?: \d+)?|\d+(?: \d+)? (?:reais|real|contos?))\b")
_COUNTING = re.compile(
    rf"\d+(kg|g|ml|l)?|{_PACKAGE}|kg|g|ml|l|quilos?|gramas?|litros?|mei[oa]|reais|real|centavos|contos?|cada|por|em|um|uma"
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
    said_more = _pieces_with_more(heard, BOUGHT, name, others)
    if said_more:
        counts = {_more_count(words) for words in said_more} - {None}
        return not (_TOTAL.search(norm(heard.message)) and packs and counts and packs not in counts)
    return asked_for_more(heard) and not in_all(heard) and not corrects(heard)


def no_more(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """She bought nothing besides what she had told: "não comprei outro", or a no to "você comprou mais?"."""
    if _pieces_with_more(heard, NOT_BOUGHT, name, others):
        return True
    return asked_for_more(heard) and not corrects(heard)


def only_those(heard: proof.Heard) -> bool:
    """ "Você comprou mais?" "Não, comprei só 1": she repeats what she had told, and it is not another one."""
    asked, bought = _question(heard.asked), [w for w in _now(heard.message) if _verb(w) == BOUGHT]
    if not asked_for_more(heard) or _HOW_MANY.search(asked) or any(_MORE.search(w) for w in bought):
        return False
    return any(_ONLY.search(words) for words in bought)


def unclear_only(heard: proof.Heard) -> bool:
    """ "Além disso, quantas você comprou?" "Só 2": two more, or two in all."""
    asked, words = _question(heard.asked), norm(plain_speech(heard.message))
    return bool(asked_for_more(heard) and _HOW_MANY.search(asked) and _ONLY.search(words) and not _MORE.search(words))


def asked_for_more(heard: proof.Heard) -> bool:
    asked = _question(heard.asked)
    return bool(_ASKED.search(asked) and _MORE_ASKED.search(asked))


def in_all(heard: proof.Heard) -> bool:
    """She counts every package she bought: "no total comprei 3"."""
    asked = _question(heard.asked)
    said = any(_TOTAL.search(words) and not _MONEY.search(words) for words in _now(heard.message))
    return said or only_those(heard) or bool(_ASKED.search(asked) and _TOTAL.search(asked))


def paid_in_all(heard: proof.Heard) -> bool:
    return in_all(heard) or bool(_TOTAL.search(norm(heard.message)))


def corrects(heard: proof.Heard) -> bool:
    return bool(_CORRECTS.search(norm(plain_speech(heard.message)))) or asked_again(heard)


def asked_again(heard: proof.Heard) -> bool:
    asked = _question(heard.asked)
    return bool(_ASKED.search(asked) and _AGAIN.search(asked))


def for_each(heard: proof.Heard) -> bool:
    """The price she tells is of one package: "3 pacotes, 18 reais cada um"."""
    return any(_EACH.search(words) for words in _now(heard.message))


def only_pays(heard: proof.Heard) -> bool:
    """ "Paguei 6 reais no creme" gives the price of something, and does not say that it is a new purchase."""
    verbs = {match[1] for words in _now(heard.message) for match in _DID.finditer(words)}
    return bool(verbs) and verbs <= {"paguei", "pagamos"}


def denies_by_herself(heard: proof.Heard, name: str, others: Collection[str]) -> bool:
    """She says it in her own words, about any day. A "não" to a question answers only that question."""
    words = norm(plain_speech(heard.message))
    return _said(heard.message, "", name, others) == NOT_BOUGHT and not _TODAY.search(words)


def had_at_home(heard: proof.Heard) -> bool:
    return bool(re.search(r"\b(ja tinha|tinha (\w+ )*(em casa|aqui))\b", norm(plain_speech(heard.message))))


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
