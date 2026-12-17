"""Units: everything becomes grams, millilitres or units.

Household measures are averages. A result that used one is marked as estimated, and the agent says so.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from .text import norm, parse_decimal, spaced

D = Decimal

METRIC = {
    "kg": ("g", D(1000)),
    "g": ("g", D(1)),
    "mg": ("g", D("0.001")),
    "l": ("ml", D(1000)),
    "ml": ("ml", D(1)),
    "un": ("un", D(1)),
    "duzia": ("un", D(12)),
}

MEASURE_ML = {
    "xicara": D(240),
    "copo": D(200),
    "colher de sopa": D(15),
    "colher de sobremesa": D(10),
    "colher de cha": D(5),
    "colher de cafe": D("2.5"),
    "pitada": D("0.4"),
    "fio": D(10),
}

# Grams per millilitre, by pantry key.
DENSITY = {
    "farinha de trigo": D("0.5"),
    "farinha de mandioca": D("0.625"),
    "acucar": D("0.75"),
    "arroz branco tipo 1": D("0.8"),
    "feijao carioquinha": D("0.8"),
    "feijao preto": D("0.8"),
    "polenta fuba": D("0.55"),
    "sal": D("1.2"),
    "queijo parmesao ralado": D("0.4"),
    "queijo mussarela": D("0.45"),
    "manteiga": D("0.95"),
    "leite ninho em po": D("0.5"),
    "canela em po": D("0.55"),
    "acafrao em po curcuma": D("0.6"),
    "caldo de carne tempero": D("0.6"),
    "amendoa fatiada": D("0.38"),
    "oleo de soja": D("0.92"),
    "azeite de oliva extra virgem": D("0.92"),
    "leite integral": D("1.03"),
    "aceto balsamico": D("1.06"),
}

# Grams per piece, by pantry key.
PIECE_G = {
    ("alho", "dente"): D(5),
    ("alho", "cabeca"): D(40),
    ("cebola", "un"): D(150),
    ("tomate", "un"): D(120),
    ("batata", "un"): D(170),
    ("peito de frango", "un"): D(300),
    ("couve", "folha"): D(30),
    ("couve", "maco"): D(200),
    ("salsinha cheiro verde", "maco"): D(50),
    ("salsinha cheiro verde", "ramo"): D(5),
    ("bacon", "fatia"): D(15),
    ("queijo mussarela", "fatia"): D(15),
    ("caldo de carne tempero", "tablete"): D(10),
}

_NAMES = [
    (r"kgs?|quilos?|kilos?|quilogramas?", "kg"),
    (r"g|gr|grs|gramas?", "g"),
    (r"mg", "mg"),
    (r"l|lts?|litros?", "l"),
    (r"mls?|mililitros?", "ml"),
    (r"u|un|uns|und|unid|unidades?|", "un"),
    (r"duzias?", "duzia"),
    (r"xicaras?( de)?( cha)?", "xicara"),
    (r"copos?( americanos?)?", "copo"),
    (r"colher(es)?( de)? sopa", "colher de sopa"),
    (r"colher(es)?( de)? sobremesa", "colher de sobremesa"),
    (r"colher(es)?( de)? cha", "colher de cha"),
    (r"colher(es)?( de)? cafe", "colher de cafe"),
    (r"pitadas?", "pitada"),
    (r"fios?", "fio"),
    (r"dentes?", "dente"),
    (r"cabecas?", "cabeca"),
    (r"folhas?", "folha"),
    (r"macos?", "maco"),
    (r"ramos?", "ramo"),
    (r"fatias?", "fatia"),
    (r"tabletes?|cubos?", "tablete"),
]


@dataclass(frozen=True)
class Converted:
    quantity: Decimal
    estimated: bool


def unit_name(unit: str) -> str | None:
    """Canonical name of a unit, or None when it is not known."""
    text = norm(unit)
    return next((name for pattern, name in _NAMES if re.fullmatch(pattern, text)), None)


def parse_pack(label: str) -> tuple[Decimal, str] | None:
    """Content of one package: ``balde 2kg`` is 2000 g and ``kg`` is 1000 g. A bare ``un`` is one unit."""
    sized = re.search(r"(\d+(?:[.,]\d+)?)\s*(kg|g|l|ml)\b", label or "", re.IGNORECASE)
    if sized:
        base, factor = METRIC[sized[2].lower()]
        return parse_decimal(sized[1]) * factor, base
    name = unit_name(label)
    if name in METRIC:
        base, factor = METRIC[name]
        return factor, base
    return None


def convert(quantity: Decimal, unit: str, base: str, key: str) -> Converted | None:
    """Convert a recipe quantity to the base unit of the pantry item ``key``. None means "ask, do not guess"."""
    name = unit_name(unit)
    density = DENSITY.get(key)
    if name in METRIC:
        measured, factor = METRIC[name]
        if measured == base:
            return Converted(quantity * factor, False)
        if {measured, base} == {"g", "ml"} and density:
            amount = quantity * factor
            return Converted(amount * density if base == "g" else amount / density, True)
    if name in MEASURE_ML:
        volume = quantity * MEASURE_ML[name]
        if base == "ml":
            return Converted(volume, True)
        if base == "g" and density:
            return Converted(volume * density, True)
    if base == "g" and (key, name) in PIECE_G:
        return Converted(quantity * PIECE_G[(key, name)], True)
    return None


def same_amount(line: str, written: set[Decimal], quantity: Decimal, unit: str) -> bool:
    """True when the recipe line has this quantity in this unit, or the same amount in another metric unit."""
    name = unit_name(unit)
    if name is None:
        return quantity in written
    words = spaced(line).split()
    spans = {" ".join(words[i : i + size]) for i in range(len(words)) for size in (1, 2, 3)}
    units = {"un"} | {u for u in map(unit_name, spans) if u}
    if name.startswith("colher") and not any(u.startswith("colher") for u in units) and {"colher", "colheres"} & set(words):
        return quantity in written  # she says only "2 colheres"
    wanted_unit, wanted = _measured(quantity, name)
    if "meio" in words or "meia" in words:
        written = written | {n + Decimal("0.5") for n in written} | {Decimal("0.5")}
    amounts = [_measured(n, u) for n in written for u in units]
    return any(u == wanted_unit and abs(n - wanted) <= wanted / 100 for u, n in amounts)


def _measured(quantity: Decimal, name: str) -> tuple[str, Decimal]:
    base, factor = METRIC.get(name, (name, Decimal(1)))
    return base, quantity * factor


def to_base(quantity: Decimal, unit: str) -> tuple[Converted, str] | None:
    """Base quantity and unit of something that is not in the pantry, so there is no density to use."""
    name = unit_name(unit)
    if name in METRIC:
        base, factor = METRIC[name]
        return Converted(quantity * factor, False), base
    if name in MEASURE_ML:
        return Converted(quantity * MEASURE_ML[name], True), "ml"
    return None
