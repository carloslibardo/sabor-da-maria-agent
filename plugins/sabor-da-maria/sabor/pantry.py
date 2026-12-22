"""The pantry: stock and unit cost from both tabs, and the match between recipe names and pantry items."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .text import CENT, norm, parse_decimal
from .units import parse_pack
from .xlsx import read_sheets

# Everyday names for the items of the spreadsheet. A name that is not here is never matched silently.
ALIASES = {
    "Arroz branco tipo 1": ["arroz", "arroz branco", "arroz agulhinha"],
    "Feijão carioquinha": ["feijao carioca"],
    "Peito de frango": ["file de frango", "file de peito de frango"],
    "Carne moída (patinho)": ["carne moida", "patinho moido", "patinho"],
    "Carne de panela (acém)": ["acem", "carne de panela"],
    "Miolo de alcatra": ["alcatra"],
    "Macarrão espaguete": ["espaguete", "spaghetti"],
    "Polenta (fubá)": ["fuba", "polenta"],
    "Batata": ["batata inglesa"],
    "Queijo mussarela": ["mussarela", "mucarela", "mozarela", "queijo mucarela", "queijo mozarela"],
    "Queijo parmesão ralado": ["parmesao", "queijo parmesao"],
    "Óleo de soja": ["oleo", "oleo vegetal"],
    "Sal": ["sal refinado"],
    "Açúcar": ["acucar refinado"],
    "Leite integral": ["leite"],
    "Couve": ["couve manteiga"],
    "Salsinha (cheiro-verde)": ["salsinha", "salsa", "cheiro verde"],
    "Caldo de carne (tempero)": ["caldo de carne", "caldo de carne em po"],
    "Açafrão em pó (cúrcuma)": ["acafrao", "curcuma", "acafrao da terra", "acafrao em po"],
    "Amêndoa fatiada": ["amendoa", "amendoa laminada"],
    "Leite ninho em pó": ["leite ninho", "leite em po"],
    "Azeite de oliva extra virgem": ["azeite", "azeite de oliva", "azeite extra virgem"],
    "Aceto balsâmico": ["aceto", "vinagre balsamico"],
    "Canela em pó": ["canela"],
    "Adoçante líquido": ["adocante"],
}

_SEASONING = re.compile(
    r"\b(agua|sal|pimenta|cheiro verde|salsinha|salsa|cebolinha|coentro|oregano|louro|manjericao|temperos?|ervas?|noz moscada|cominho"
    r"|colorau|paprica|acafrao|curcuma|canela|alecrim|tomilho)\b"
)
_PHRASES = re.compile(
    r"\b(sem sal|a gosto|em (cubos|rodelas|tiras|fatias|pedacos|lascas|temperatura ambiente)|(para|pra) (untar|polvilhar|fritar|finalizar)"
    r"|(dentes?|cabecas?|folhas?|macos?|ramos?|fatias?) de|bem|finamente)\b"
)
_PREPARED = re.compile(
    r"\b(picad|ralad|fatiad|cortad|amassad|batid|derretid|desfiad|descascad|espremid|triturad|lavad|madur|fresc|gelad|pequen|grand|medi)"
    r"(inh)?(o|a|os|as|e|es)\b"
)
_WEAK = {"de", "da", "do", "em", "e", "com", "para", "tipo", "1", "po", "branco", "extra", "creme"}
_WEAK_IN_A_KIND = _WEAK - {"creme"}  # "creme de leite" is not a kind of milk


@dataclass(frozen=True)
class PantryItem:
    name: str
    key: str
    unit: str
    stock: Decimal
    bought: Decimal
    paid: Decimal
    pack_unknown: bool = False

    @property
    def unit_cost(self) -> Decimal:
        return self.paid / self.bought


@dataclass(frozen=True)
class Match:
    item: PantryItem | None = None
    candidates: list[str] = field(default_factory=list)


@dataclass
class Pantry:
    items: dict[str, PantryItem]
    warnings: list[str]

    def __post_init__(self) -> None:
        self._index = {form: key for key in self.items for form in (clean_name(key), _singular(key))}
        for name, aliases in ALIASES.items():
            if norm(name) in self.items:
                self._index.update({_singular(alias): norm(name) for alias in aliases})

    def get(self, name: str) -> PantryItem | None:
        return self.items.get(norm(name))

    def match(self, name: str) -> Match:
        """Exact name or known alias gives the item. Anything else gives candidates for the model to choose from."""
        wanted = clean_name(name)
        key = self._index.get(wanted)
        if key:
            return Match(item=self.items[key])
        words = set(wanted.split()) - _WEAK
        scores: dict[str, int] = {}
        for alias, target in self._index.items():
            common = len(words & set(alias.split()))
            if common:
                scores[target] = max(scores.get(target, 0), common)
        ranked = sorted(scores, key=lambda k: -scores[k])
        return Match(candidates=[self.items[k].name for k in ranked[:4]])

    def kinds(self, name: str) -> list[PantryItem]:
        """Items that are a kind of what a recipe names plainly: ``frango`` finds ``Peito de frango``. Never another product."""
        plain = clean_name(name)
        wanted = set(plain.split()) - _WEAK_IN_A_KIND
        if not wanted or plain in self._index:
            return []
        found = {target for alias, target in self._index.items() if wanted < set(alias.split()) - _WEAK_IN_A_KIND}
        return [item for key, item in self.items.items() if key in found and not is_seasoning(item.name)]

    def corrected(self, updates: dict[str, dict]) -> Pantry:
        """Pantry with the pack sizes she told (``pack`` and ``unit``). Counted stock is applied by the ledger, in time order."""
        items = dict(self.items)
        for key, update in updates.items():
            item = items.get(key)
            if item and update.get("pack"):
                size = Decimal(update["pack"])
                items[key] = replace(
                    item, unit=update["unit"], stock=item.stock * size, bought=item.bought * size, pack_unknown=False
                )
        pending = [
            w
            for w in self.warnings
            if not any(w.startswith(items[k].name) and updates[k].get("pack") for k in updates if k in items)
        ]
        return Pantry(items, pending)


def is_seasoning(name: str) -> bool:
    return bool(_SEASONING.search(norm(name)))


def clean_name(name: str) -> str:
    """Recipe name without preparation words, in the singular: ``cebolas médias picadas`` becomes ``cebola``."""
    text = _PREPARED.sub(" ", _PHRASES.sub(" ", norm(name)))
    return _singular(text) or norm(name)


def _singular(text: str) -> str:
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in text.split())


def load_pantry(path: Path) -> Pantry:
    sheets = {norm(name): rows for name, rows in read_sheets(path).items()}
    if "despensa" not in sheets or "precos" not in sheets:
        raise ValueError("a planilha precisa das abas Despensa e Precos")
    warnings: list[str] = []
    stock = _index_rows(sheets["despensa"], 3, "Despensa", warnings)
    prices = _index_rows(sheets["precos"], 4, "Precos", warnings)
    items = {}
    for key, (name, quantity, unit) in stock.items():
        if key not in prices:
            warnings.append(f"{name}: sem preço na aba Precos, então não entra nas contas")
            continue
        item = _build(key, name, (quantity, unit), prices[key][1:], warnings)
        if item:
            items[key] = item
    warnings.extend(f"{prices[k][0]}: está em Precos mas não na Despensa" for k in prices if k not in stock)
    return Pantry(items, warnings)


def _index_rows(rows: list[list[str]], width: int, tab: str, warnings: list[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for row in rows[1:]:
        cells = (row + [""] * width)[:width]
        key = norm(cells[0])
        if not key:
            continue
        if key in found:
            warnings.append(f"{cells[0]}: aparece mais de uma vez na aba {tab}; usei a primeira linha")
            continue
        found[key] = cells
    return found


def _build(key: str, name: str, stock: tuple[str, str], price: list[str], warnings: list[str]) -> PantryItem | None:
    try:
        in_stock, bought, paid = (parse_decimal(v) for v in (stock[0], price[0], price[2]))
        if in_stock < 0 or bought <= 0 or paid < 0:
            raise ValueError
    except ValueError:
        warnings.append(f"{name}: quantidade inválida na planilha, então não entra nas contas")
        return None
    stock_pack, price_pack = parse_pack(stock[1]), parse_pack(price[1])
    if not stock_pack or not price_pack or stock_pack[1] != price_pack[1]:
        warnings.append(f"{name}: unidades diferentes entre as abas ({stock[1]} e {price[1]}), então não entra nas contas")
        return None
    unit = stock_pack[1]
    item = PantryItem(
        name=name,
        key=key,
        unit=unit,
        stock=in_stock * stock_pack[0],
        bought=bought * price_pack[0],
        paid=paid.quantize(CENT, ROUND_HALF_UP),
        pack_unknown=unit == "un" and key not in ("ovo", "ovos"),
    )
    if item.stock > item.bought:
        warnings.append(f"{name}: estoque maior que a quantidade comprada; usei o estoque informado")
    if item.pack_unknown:
        warnings.append(f"{name}: a planilha não diz o tamanho da embalagem; pergunte antes de usar em gramas")
    return item
