"""What the model registered, compared with the page it came from or with what she told about her own recipe."""

from __future__ import annotations

import re
from decimal import Decimal

from .checks import SaborError, positive
from .ledger import Need
from .pantry import Pantry, clean_name, is_seasoning
from .proof import figures, join_numbers, numbers
from .text import contains, norm
from .units import convert, same_amount, to_base, unit_name

_PREPARATION = re.compile(r"\b(modo de preparo|modo de fazer|como fazer|como preparar|preparo|instrucoes)\b")
_PREPARATION_CHARS = 5000
_METHOD = re.compile(r"(?:\d+ )?(?:o )?(preparo|como (fazer|preparar))\b")  # "Preparo e dicas" is the method
_NEVER_METHOD = re.compile(r"\b(perguntas|duvidas|comentarios?|acompanhamentos?)\b")
_STEPS = re.compile(r"\bmodo de (preparo|fazer)\b")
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
_HALF = re.compile(r"\bmei[oa]\b")
_RANGE = r"(\d+)(?: (?:a|ou|e|ate))?(?: (\d+))?"
_YIELD = re.compile(
    rf"\b{_RANGE} (?:porcoes|pessoas|marmitas|pratos)\b"
    rf"|\b(?:rende|rendimento|serve|porcoes)(?: (?:de|ate|cerca|aproximadamente|em|media|para))* {_RANGE}\b(?! (?:g|kg|ml|l|min|minutos|h)\b)"
)
_DURATION = re.compile(r"\b(\d+) ?(?:h|horas?)(?:(?: e)? (\d+)(?: ?(?:min|minutos?))?)?\b|\b(\d+) ?(?:min|minutos?)\b")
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
        note = _difference(line, quantity, unit, source)
    converted = bool(raw.get("estimated")) and (her_own or contains(source, line))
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


def _difference(line: str, quantity: Decimal | None, unit: str, page_text: str) -> str:
    """Difference between what the model registered and what the page says. Empty when they agree."""
    if not line or not contains(page_text, line):
        return "não achei esta linha na página"
    written = numbers(line)
    if quantity is None:
        return ""
    if not written and not _HALF.search(norm(line)):
        return f"a página não diz a quantidade em “{line.strip()}”"
    return "" if _same(line, quantity, unit) else f"a página diz “{line.strip()}”"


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
    for match in _YIELD.finditer(_in_digits(norm(page_text))):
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


def longest_step(page_text: str) -> int:
    """Minutes of the longest step that keeps her at the stove. Waiting in the fridge does not count."""
    plain, longest = preparation(page_text), 0
    for match in _DURATION.finditer(plain):
        if not _WAITING.search(plain[max(0, match.start() - 30) : match.end() + 14]):
            hours, extra, minutes = (int(g or 0) for g in match.groups())
            longest = max(longest, hours * 60 + extra, minutes)
    return longest


def preparation(page_text: str) -> str:
    """Only the preparation part of a page. Menus, links and other recipes would raise false requirements."""
    plain = norm(_own_words(page_text))
    start = _PREPARATION.search(plain)
    return plain[start.start() : start.start() + _PREPARATION_CHARS] if start else ""


def _is_elsewhere(title: str) -> bool:
    """ "Modo de preparo e dicas" is the method. "Veja também: modo de preparo do pudim" is not."""
    other = _ANOTHER_SUBJECT.search(title)
    if steps := _STEPS.search(title):
        return bool(other) and other.start() < steps.start()
    return bool(_NEVER_METHOD.search(title)) or (bool(other) and not _METHOD.match(title))


def _own_words(page_text: str) -> str:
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
            elsewhere = _is_elsewhere(title)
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
    return [_need(i, pantry, dish["batches"], at_home) for i in dish["ingredients"] if i["key"] != "agua"]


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
