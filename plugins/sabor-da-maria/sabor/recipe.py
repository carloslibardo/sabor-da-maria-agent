"""What the model registered, compared with the page it came from or with what she told about her own recipe."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import replace
from decimal import Decimal

from .checks import SaborError, positive
from .ledger import Need
from .pantry import Pantry, clean_name, is_seasoning
from .proof import figures, join_numbers, numbers
from .text import contains, norm
from .units import convert, same_amount, to_base, unit_name

_PREPARATION = re.compile(
    r"\b(modo de (preparo|preparacao|fazer)|como (fazer|preparar|se faz)|preparo|preparacao|passo a passo|etapas|instrucoes)\b"
)
_PREPARATION_CHARS = 5000
_METHOD = re.compile(
    r"(?:\d+ )?(?:o )?(preparo|preparacao|passo a passo|etapas|como (fazer|preparar|se faz))\b"
)  # "Preparo e dicas" is the method
_NEVER_METHOD = re.compile(r"\b(perguntas|duvidas|comentarios?|acompanhamentos?)\b")
_STEPS = re.compile(r"\b(modo de (preparo|preparacao|fazer)|passo a passo)\b")
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_ONLY_A_LINK = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])?[ \t]*(?:\[[^\]]*\]\([^)]*\)[ \t.,;]*)+$", re.MULTILINE)  # or only links
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_ADDRESS = re.compile(r"https?://\S+")
_TITLE = re.compile(r"\s*(?:#+ .*|\*\*[^*]+\*\*:?\s*)$")
_ANOTHER_SUBJECT = re.compile(
    r"\b(nutriciona\w+|receitas? (parecid|relacionad|semelhante)\w*|(mais|outras) receitas|(veja|leia|confira) (tambem|mais)"
    r"|pode gostar|relacionad\w+|comentarios?|avali\w+|perguntas|duvidas|dicas?|variac\w+|acompanhamentos?"
    r"|(como|o que) (acompanhar|servir|armazenar|conservar|congelar))\b"
)
# a nutrition table may hold the yield of this recipe, another recipe or a comment never does
_OTHER_RECIPE = re.compile(
    r"\b((veja|leia|confira) (tambem|mais)|receitas? (parecid|relacionad|semelhante)\w*|(mais|outras) receitas|pode gostar"
    r"|relacionad\w+|comentarios?|avaliac\w+)\b"
)
_HALF = re.compile(r"\bmei[oa]\b")
_RANGE = r"(\d+)(?: (?:a|ou|e|ate) (\d+))?"  # two numbers side by side are not a range
_YIELD = re.compile(
    rf"\b{_RANGE} (?:porcoes|pessoas(?!(?: ja)? (?:salvaram|avaliaram|curtiram|favoritaram|gostaram|fizeram))|marmitas|pratos)\b"
    rf"|\b(?:rende|rendimento|serve|porcoes)(?: (?:de|ate|cerca|aproximadamente|em|media|para))* {_RANGE}\b(?! (?:g|kg|ml|l|min|minutos|h)\b)"
)
_DURATION = re.compile(r"\b(\d+) ?(?:h|horas?)(?:(?: e)? ?(\d+|meia)(?: ?(?:min|minutos?))?)?\b|\b(\d+) ?(?:min|minutos?)\b")
_ABOUT_HER = re.compile(
    r"\b(?:n[aã]o (?:tenho|temos|tem|uso)\b|(?:tenho|temos) (?:s[oó] )?\d+ ?(?:min|h))[^,.;!?\n]*", re.IGNORECASE
)
# P4: "2 caixinhas (200 g cada)" is 400 g, and "1 kg e 200 g" is 1200 g
_AMOUNT = r"\d+(?:[.,]\d+)?"
_PACKS = re.compile(
    rf"(?<![\d.,/])(\d+)\s*(?:caixinhas?|caixas?|latas?|pacotes?|potes?|sach[eê]s?|envelopes?|garrafas?|vidros?)"
    rf"\s*(?:\(\s*|de\s+)({_AMOUNT})\s*(kg|g|ml|l)\b",
    re.IGNORECASE,
)
_A_RANGE_BEFORE = re.compile(r"\d\s*(?:a|ou|até|-|–)\s*$")
_COMPOUND = re.compile(rf"({_AMOUNT})\s*(?:kg|quilos?)\s+e\s+(\d+)\s*(?:g|gramas?)\b", re.IGNORECASE)
_INGREDIENTS = re.compile(r"ingredientes( (para|da|do|de) .{0,30})?")
_NOT_AN_INGREDIENT = re.compile(
    r"\b(rende|rendimento|porcoes|porcao|tempo|minutos|opcional|kcal|calorias)\b|\bagua\b(?! de coco| com gas)"
)
_WATER = re.compile(r"agua( (fervente|fervida|quente|morna|fria|filtrada|mineral|potavel))*")
_WAITING = re.compile(r"geladeira|marin|descans|gelar|congel|freezer|de molho|demolh")


def ingredient(raw: dict, pantry: Pantry, source: str, her_own: bool, changed_by_her: bool, buys: bool = False) -> dict:
    """``source`` is the text that must hold this line: the page, or everything she wrote when the recipe is hers."""
    name = raw["name"].strip()
    chosen = raw.get("pantry_item")
    match = pantry.match(name)
    if chosen and not pantry.get(chosen):
        raise SaborError(f"“{chosen}” não é um item da despensa", "copie o nome exato de pantry_view, ou deixe pantry_item vazio")
    key = norm(chosen) if chosen else item_key(name, pantry)
    to_taste = bool(raw.get("to_taste")) and raw.get("quantity") is None
    if to_taste and not is_seasoning(name):
        raise SaborError(f"“{name}” precisa de quantidade", "só água, sal e temperos podem ficar a gosto")
    if not to_taste and raw.get("quantity") is None:
        raise SaborError(f"falta a quantidade de “{name}”", "copie da receita, ou marque to_taste se for tempero")
    quantity = None if to_taste else positive(raw["quantity"], f"quantidade de {name}")
    line, unit = raw.get("source_text", ""), raw.get("unit", "")
    if her_own:
        told = to_taste or _same(source, quantity, unit)
        note = "" if told else "ela não disse esta quantidade"
    else:
        note = _difference(line, name, quantity, unit, source)
    converted = bool(raw.get("estimated")) and (her_own or _on_page(source, line))
    return {
        "name": name,
        "key": key,
        "quantity": None if quantity is None else str(quantity),
        "unit": unit,
        "to_taste": to_taste,
        "estimated": bool(raw.get("estimated")),
        "substitution": pantry.get(chosen).name if chosen and (not match.item or match.item.key != key) else "",
        "similar": [] if key in pantry.items else match.candidates,
        "buys": buys,
        "note": note,
        "blocks": bool(note) and not changed_by_her and not converted,
    }


def item_key(name: str, pantry: Pantry) -> str:
    found = pantry.match(name).item
    return found.key if found else clean_name(name)


def _difference(line: str, name: str, quantity: Decimal | None, unit: str, page_text: str) -> str:
    """Difference between what the model registered and what the page says. Empty when they agree."""
    if not line or not _on_page(page_text, line):
        return "não achei esta linha na página"
    line = _apart(line, name)
    written = numbers(line)
    if quantity is None:
        return ""
    if not written and not _HALF.search(norm(line)):
        return f"a página não diz a quantidade em “{line.strip()}”"
    added_up = _added_up(line) if unit_name(unit) in ("g", "kg", "mg", "ml", "l") else line
    return "" if _same(added_up, quantity, unit) else f"a página diz “{line.strip()}”"


def _on_page(page_text: str, line: str) -> bool:
    return contains(page_text, line) or any(_glued(of_page, line) for of_page in page_text.splitlines())


def _glued(of_page: str, line: str) -> bool:
    """True when this line of the page is, or starts with, ``line`` once the spaces are out: "3dentesalhopicados".

    Some recipe pages put amount, unit, name and note in separate boxes, and the text of the page joins them without a space.
    The space between two digits stays, so "1,5" is never "15".
    """
    whole, start = _squeezed(of_page), _squeezed(line)
    if not start or not whole.startswith(start) or _cuts_a_word(of_page, line):
        return False
    rest, last = whole[len(start) :], norm(line).split()[-1]
    return not rest or (len(last) >= 4 and not (last[-1].isdigit() and rest[0].isdigit()))  # "5 g" is not "5garrafas"


def _cuts_a_word(of_page: str, line: str) -> bool:
    """ "300 g pimenta" is not "300 g pimentão". Only a page that lost spaces before that point may go on without one after it."""
    page, asked = (re.sub(r"(?<=\d)(?=[a-z])", " ", norm(text)) for text in (of_page, line))
    end = next(i for i in range(1, len(page) + 1) if len(_squeezed(page[:i])) >= len(_squeezed(line)))
    inside = page[end - 1 : end + 1].isalpha() and len(page) > end
    return inside and page[:end].count(" ") >= asked.count(" ")


def _squeezed(text: str) -> str:
    return re.sub(r"(?<!\d) | (?!\d)", "", norm(text))


def _apart(line: str, name: str) -> str:
    """The line with a space before each word of the ingredient, so that "500gcarne" shows its amount and its unit."""
    line = unicodedata.normalize("NFC", line)
    plain = "".join(unicodedata.normalize("NFKD", char)[0].lower()[0] for char in line)  # one letter for each, same places
    words = {word for word in norm(name).split() if len(word) >= 3}
    cuts = {at.start() for word in words for at in re.finditer(rf"(?<=[a-z0-9]){word}", plain)}
    return "".join(f" {char}" if place in cuts else char for place, char in enumerate(line))


def _added_up(line: str) -> str:
    """The line with several packages, or kilos and grams, written as the one amount they make."""

    def packs(found: re.Match) -> str:
        if int(found[1]) < 2 or _A_RANGE_BEFORE.search(found.string[: found.start()]):
            return found[0]
        total = int(found[1]) * Decimal(found[2].replace(",", "."))
        return f"{format(total, 'f').replace('.', ',')} {found[3]}"

    def grams(found: re.Match) -> str:
        return f"{int(Decimal(found[1].replace(',', '.')) * 1000) + int(found[2])} g"

    return _COMPOUND.sub(grams, _PACKS.sub(packs, line))


def left_out(page_text: str, ingredients: list[dict]) -> list[str]:
    """Lines of the ingredient list of the page that no registered line covers.

    Only a list with a clear start and a method after it is read: anywhere else a number says nothing about an ingredient.
    """
    lines, inside, ended = [], False, False
    for line in _own_words(page_text).splitlines():
        plain = norm(line)
        if _INGREDIENTS.fullmatch(plain):
            inside = True
        elif inside and len(plain) < 40 and _PREPARATION.search(plain):
            ended = True
            break
        elif inside and not _NOT_AN_INGREDIENT.search(plain):
            item = line.strip().lstrip("-*+•▢ ").strip()
            # it is quoted back to the model, so only what is short and starts with its amount
            if len(item) <= 80 and re.match(r"[\d½¼¾⅓⅔⅛]", item):
                lines.append(item)
    if not ended:
        return []
    sent = [i.get("source_text", "") for i in ingredients]
    # a line that came reworded or changed is still covered by the name of the ingredient
    names = [clean_name(i["name"]) for i in ingredients if not _on_page(page_text, i.get("source_text", ""))]
    return [
        line
        for line in lines
        if not any(_on_page(line, s) or _on_page(s, line) for s in sent if norm(s))
        and not any(contains(clean_name(line), n) for n in names)
    ]


def _same(text: str, quantity: Decimal, unit: str) -> bool:
    """The amount is in the text. Without a unit, "1 kg de batata" is not one potato."""
    if unit_name(unit) == "un":
        measured = {f.value for f in figures(text) if _is_measure(f.unit)}
        counted = {f.value for f in figures(text) if not _is_measure(f.unit)}
        if quantity in measured - counted:
            return False
    return same_amount(text, numbers(text), quantity, unit)


def _is_measure(word: str) -> bool:
    return word.startswith("colher") or (bool(word) and unit_name(word) not in (None, "un"))


def yield_difference(page_text: str, portions: int) -> str:
    """Empty when the page agrees with the portions. They divide every cost, so a page that does not tell them is a question."""
    found = []
    page = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", _own_words(page_text, _OTHER_RECIPE.search))  # "1.234" is one number
    page = re.sub(r"(?<=\d)[ \t]*[-–—/][ \t]*(?=\d)", " a ", page)
    matches = list(_YIELD.finditer(_in_digits(norm(page))))
    # where the page says what it yields, another "para 12 pessoas" is about something else
    labelled = any(m[3] for m in matches)
    for match in matches:
        if labelled and match[1] and match[0].endswith("pessoas"):
            continue
        ends = [int(g) for g in match.groups() if g]
        found.append((ends[0], ends[-1]) if ends[0] <= ends[-1] else (ends[-1], ends[-1]))
    if not found:
        return "a página não diz quantas porções rende"
    if any(low <= portions <= high for low, high in found):
        return ""
    low, high = found[0]
    return f"a página diz {low if low == high else f'{low} a {high}'} porções, e aqui está {portions}"


def _in_digits(words: str) -> str:
    """ "Rende seis porções" as "rende 6 porções"."""
    plain = re.sub(r"\bum(a?) (?!porcao|pessoa)", r"um\1_ ", words)  # "rende uma travessa" is not a number of portions
    return " ".join(str(w) for w in join_numbers(plain.split())).replace("_ ", " ")


def longest_step(page_text: str, hers: str = "") -> int:
    """Minutes of the longest step that keeps her at the stove. Waiting in the fridge does not count."""
    plain, longest = re.sub(r"\bmeia hora\b", "30 min", preparation(page_text, hers)), 0
    plain = re.sub(r"\be mei[ao]\b", "e meia_", plain)  # "meia" alone is also how a phone number says six
    plain = " ".join(str(w) for w in join_numbers(plain.split())).replace("meia_", "meia")  # "duas horas"
    for match in _DURATION.finditer(plain):
        if not _WAITING.search(plain[max(0, match.start() - 30) : match.end() + 14]):
            hours, extra, minutes = (30 if g == "meia" else int(g or 0) for g in match.groups())
            longest = max(longest, hours * 60 + extra, minutes)
    return longest


def preparation(page_text: str, hers: str = "") -> str:
    """Only the preparation part of a page. Menus, links and other recipes would raise false requirements.

    ``hers`` is the message in which she told her own recipe. All of it is the method, except what she says about herself.
    """
    if hers:
        return norm(_ABOUT_HER.sub(" ", hers))
    plain = norm(_own_words(page_text))
    start = _PREPARATION.search(plain)
    return plain[start.start() : start.start() + _PREPARATION_CHARS] if start else ""


def _is_elsewhere(title: str) -> bool:
    """ "Modo de preparo e dicas" is the method. "Veja também: modo de preparo do pudim" is not."""
    other = _ANOTHER_SUBJECT.search(title)
    if steps := _STEPS.search(title):
        return bool(other) and other.start() < steps.start()
    return bool(_NEVER_METHOD.search(title)) or (bool(other) and not _METHOD.match(title))


def _own_words(page_text: str, is_elsewhere=None) -> str:
    """The page without link addresses, lines that are only a link, and the sections that are not the method.

    Tips, questions and other recipes name equipment this dish does not need. A section ends at the next title, so a "veja também"
    in the middle of the page does not hide the steps after it.
    """
    for pattern, kept in ((_IMAGE, ""), (_ONLY_A_LINK, ""), (_LINK, r"\1"), (_ADDRESS, "")):
        page_text = pattern.sub(kept, page_text)
    lines, elsewhere = [], False
    for line in page_text.splitlines():
        if _TITLE.match(line):
            title = norm(line)
            elsewhere = bool((is_elsewhere or _is_elsewhere)(title))
        if not elsewhere:
            lines.append(line)
    return "\n".join(lines)


def amount_told(raw: dict, *texts: str) -> bool:
    """The new amount of a change is in what she wrote, in what the agent proposed, or is the one of the page."""
    if raw.get("quantity") is None:
        return True
    quantity = positive(raw["quantity"], f"quantidade de {raw['name']}")
    her_words, proposed, page = texts
    her_words = re.sub(r"\buma?(?= (?:boa|[oó]tima|ideia|coisa)\b)", " ", her_words)  # "uma boa ideia" is not 1
    told = next((text for text in (her_words, proposed) if figures(text)), "")  # a plain "sim" accepts the amount of the question
    return not told or any(_same(text, quantity, raw.get("unit", "")) for text in (told, page))


def not_told(names: list[str], her_words: str) -> list[str]:
    """Ingredients of her own recipe that she never mentioned."""
    said = {w.rstrip("s") for w in norm(her_words).split()}
    return [n for n in names if not is_seasoning(n) and not {w.rstrip("s") for w in clean_name(n).split() if len(w) > 2} & said]


def needs(dish: dict, pantry: Pantry, at_home: set[str]) -> list[Need]:
    needed = [_need(i, pantry, dish["batches"], at_home) for i in dish["ingredients"] if not _WATER.fullmatch(i["key"])]
    short, own = dish.get("short", {}), {k: Decimal(v) for k, v in dish.get("own", {}).items()}
    found = []
    for need in needed:
        mine = own.get(need.key, Decimal(0)) if need.quantity is None else min(own.get(need.key, Decimal(0)), need.quantity)
        if mine:
            own[need.key] -= mine
        found.append(replace(need, short=Decimal(short.get(need.key, 0)), own=mine))
    return found


def _need(raw: dict, pantry: Pantry, batches: int, at_home: set[str]) -> Need:
    key, name, item = raw["key"], raw["name"], pantry.items.get(raw["key"])
    if key in at_home:
        return Need(key, name, None, "un", to_taste=True, at_home=True)
    if raw["to_taste"]:
        return Need(key, name, None, item.unit if item else "un", to_taste=True)
    quantity = Decimal(raw["quantity"]) * batches
    if item:
        converted, unit = convert(quantity, raw["unit"], item.unit, key), item.unit
    else:
        converted, unit = to_base(quantity, raw["unit"]) or (None, "")
    if converted is None:
        return Need(key, name, None, unit, problem="pack_size" if item and item.pack_unknown else "unit")
    return Need(key, name, converted.quantity, unit, estimated=converted.estimated or raw["estimated"])
