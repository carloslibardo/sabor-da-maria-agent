"""What the kitchen spends beyond the ingredients: packaging, gas and electricity.

This is a second calculation. The ingredient cost, the minimum price and the profit of the challenge never change because of it.
Packaging is exact: what she pays for the pack, divided by the units. Gas and electricity are estimates: the price is hers, and the use
comes from the average figures below, at full power, so the estimate errs towards spending more.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, Decimal

from . import catalog, proof
from .checks import SaborError, positive, whole
from .text import CENT, brl, norm

PACKAGING, GAS, ENERGY = "embalagem", "gas", "energia"
KINDS = (PACKAGING, GAS, ENERGY)
LABOUR = "o seu trabalho"

# 1 kg of cooking gas holds about 12.8 kWh (46 MJ). A common burner has 1.65 to 3.0 kW and a domestic oven 1.75 to 2.4 kW.
KWH_PER_KG = Decimal("12.8")
BURNER_KW, GAS_OVEN_KW = Decimal("2.0"), Decimal("2.1")
CYLINDER_KG = Decimal(13)
# Average power in watts. Eletrobras table, published by Unesp. The air fryer is not there: middle of the 1000 to 1800 W on sale.
# The hand mixer is not there either, and uses the figure of the blender.
WATTS = {
    "air_fryer": 1400,
    "batedeira": 120,
    "liquidificador": 300,
    "micro_ondas": 1200,
    "mixer": 300,
    "processador": 420,
}
ELECTRIC_OVEN_W = 1500
FUELS = ("gas", "eletrico")

# Outside these limits the number is almost certainly something else, such as the bill in place of the price of one kWh.
_GAS_PER_KG = (Decimal(4), Decimal(25))
_PER_KWH = (Decimal("0.30"), Decimal("2.50"))
_ABOUT = {
    PACKAGING: r"embala\w*|marmit\w*|potes?|sacol\w*|bandej\w*|tampas?|quentinha\w*|isopor|copos?|talher\w*|lacres?"
    r"|caixas? de (?:papelao|isopor|pizza|entrega)",
    GAS: r"gas|botij\w*",
    ENERGY: r"energia|luz|kwh|kilowatt\w*|quilowatt\w*|tarifa",
}
_OVEN = {"gas": r"gas", "eletrico": r"eletric\w*|tomada|luz|energia"}
_NAME = {PACKAGING: "embalagem", GAS: "gás", ENERGY: "luz"}
_ASK = {
    PACKAGING: "Quanto você paga no pacote de embalagem, e quantas vêm?",
    GAS: "Quanto você pagou no último botijão de gás?",
    ENERGY: "Na conta de luz, qual foi o valor e quantos kWh deu?",
}


@dataclass
class Extras:
    """The kitchen costs of one portion that are known, and what is still missing to know the others."""

    lines: list[str] = field(default_factory=list)
    total: Decimal = Decimal(0)
    counted: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)

    def add(self, kind: str, name: str, cost: Decimal, math: str) -> None:
        """Each part is rounded up, so that rounding never hides a loss."""
        part = cost.quantize(CENT, ROUND_CEILING)
        self.total += part
        self.lines.append(f"{name}: {math} = {brl(part)} por porção")
        if kind not in self.counted:
            self.counted.append(kind)


# ------------------------------------------------------------------ what she said


def price(heard: proof.Heard, raw: dict) -> tuple[str, dict]:
    """One price she told, checked against her words. Returns the kind and what to save."""
    kind = raw["kind"]
    if kind not in KINDS:
        raise SaborError(f"não conheço o gasto “{kind}”", f"use {', '.join(KINDS)}")
    if not _speaks_of(heard, _ABOUT[kind]):
        raise SaborError(f"essas palavras não falam de {_NAME[kind]}", "copie a frase em que ela falou desse preço")
    paid = positive(raw["price"], f"preço de {_NAME[kind]}")
    _refuse(proof.said_price(heard, paid))
    if kind == PACKAGING:
        units = whole(raw.get("quantity"), "unidades no pacote")
        _refuse(proof.said_number(heard, units))
        name = str(raw.get("name") or "").strip() or "embalagem"
        return kind, {"name": name, "price": str(paid), "units": units, "she_buys": bool(raw.get("she_buys"))}
    if kind == GAS:
        kilos = positive(raw["quantity"], "quilos do botijão") if raw.get("quantity") else CYLINDER_KG
        if kilos != CYLINDER_KG:
            _refuse(proof.said_quantity(heard, kilos, "kg"))
        _within(paid / kilos, _GAS_PER_KG, f"{brl(paid)} por {_plain(kilos)} kg de gás", "o preço do botijão e o tamanho dele")
        return kind, {"price": str(paid), "kg": str(kilos)}
    used = positive(raw["quantity"], "kWh") if raw.get("quantity") else Decimal(1)
    if used != 1:
        _refuse(proof.said_quantity(heard, used, "kWh"))
    _within(paid / used, _PER_KWH, f"{brl(paid / used)} por kWh", "o valor da conta e quantos kWh ela traz")
    return kind, {"price": str(paid), "kwh": str(used)}


def oven_fuel(heard: proof.Heard, fuel: str) -> str:
    if fuel not in FUELS:
        raise SaborError(f"forno “{fuel}” não serve", f"use {' ou '.join(FUELS)}")
    other = next(f for f in FUELS if f != fuel)
    if not _speaks_of(heard, _OVEN[fuel]) or re.search(rf"\bnao (?:\w+ ){{0,3}}(?:{_OVEN[fuel]})\b", norm(heard.message)):
        raise SaborError(f"ela não disse que o forno é {fuel}", "pergunte: o seu forno é a gás ou elétrico?")
    if re.search(rf"\b(?:{_OVEN[other]})\b", norm(heard.message)) and not re.search(
        rf"\b(?:{_OVEN[fuel]})\b", norm(heard.message)
    ):
        raise SaborError(f"ela disse que o forno é {other}", f"use {other}")
    return fuel


def cooking(dish: dict, burner_minutes: object, oven_minutes: object = 0, appliances: list[dict] | None = None) -> dict:
    """How long one batch keeps the fire and the appliances on. It comes from the recipe, so it cannot pass the time of the recipe."""
    limit, burners = dish["minutes"], dish["burners"]
    fire, oven = whole(burner_minutes, "minutos de fogo", zero=True), whole(oven_minutes or 0, "minutos de forno", zero=True)
    if fire > limit * burners:
        raise SaborError(
            f"{fire} minutos de fogo não cabem em {burners} boca(s) por {limit} minutos",
            "some os minutos de cada boca acesa, como estão na receita",
        )
    if oven > limit:
        raise SaborError(f"{oven} minutos de forno passam dos {limit} minutos da receita", "use o tempo de forno da receita")
    used = {}
    for item in appliances or []:
        key = catalog.resolve(item["name"]).key
        if key not in WATTS:
            known = ", ".join(sorted(name.replace("_", " ") for name in WATTS))
            raise SaborError(
                f"não sei quanto gasta: {item['name']}", f"só conto {known}; o forno vai em oven_minutes, e o resto fica de fora"
            )
        minutes = whole(item["minutes"], f"minutos de {item['name']}")
        if minutes > limit:
            raise SaborError(f"{item['name']} por {minutes} minutos passa do tempo da receita", "use o tempo da receita")
        used[key] = minutes
    return {"burner_minutes": fire, "oven_minutes": oven, "appliances": used, "of": [limit, burners]}


def still_fits(before: dict, dish: dict) -> dict:
    """The fire and oven times survive a new registration of the same recipe while its time and burners are the same."""
    known = before.get("cooking")
    return known if known and known["of"] == [dish["minutes"], dish["burners"]] else {}


# -------------------------------------------------------------------- the account


def packs(pack: dict, portions: int) -> int:
    """Packs for what is on the menu. The first one is reserved as soon as she says she will buy it."""
    return max(1, -(-portions // pack["units"]))


def to_pay(costs: dict, portions: int) -> Decimal:
    """Packaging she still has to buy. It comes out of the same money as the ingredients."""
    bought = (p for p in costs.get(PACKAGING, {}).values() if p["she_buys"])
    return sum((packs(p, portions) * Decimal(p["price"]) for p in bought), Decimal(0))


def shopping(costs: dict, portions: int) -> list[dict]:
    return [
        {"item": p["name"], "embalagens": n, "total": brl(n * Decimal(p["price"])), "para": "todos os pratos"}
        for p in costs.get(PACKAGING, {}).values()
        if p["she_buys"] and (n := packs(p, portions))
    ]


def of_portion(costs: dict, dish: dict, servings: int) -> Extras:
    """Only what she told is counted. The rest is listed as missing, never guessed."""
    extras, use = Extras(), dish.get("cooking")
    for pack in costs.get(PACKAGING, {}).values():
        extras.add(
            PACKAGING,
            _capital(pack["name"]),
            Decimal(pack["price"]) / pack["units"],
            f"{brl(Decimal(pack['price']))} ÷ {pack['units']}",
        )
    if not costs.get(PACKAGING):
        extras.missing.append(_ASK[PACKAGING])
    gas, energy, fuel = costs.get(GAS), costs.get(ENERGY), (costs.get("oven") or {}).get("fuel")
    if not gas:
        extras.missing.append(_ASK[GAS])
    if not energy:
        extras.missing.append(_ASK[ENERGY])
    if not use:
        if gas or energy:
            extras.missing.append("minutos de fogo e de forno desta receita (envie em kitchen_costs, no campo use)")
        return extras
    if use["oven_minutes"] and not fuel and (gas or energy):
        extras.missing.append("O seu forno é a gás ou elétrico?")
        return extras
    share = Decimal(dish["batches"]) / servings
    if gas:
        fire, oven = Decimal(use["burner_minutes"]) / 60, Decimal(use["oven_minutes"] if fuel == "gas" else 0) / 60
        kilos = (fire * BURNER_KW + oven * GAS_OVEN_KW) / KWH_PER_KG * share
        spent = " e ".join(_clock(m) + w for m, w in ((use["burner_minutes"], " de fogo"), (int(oven * 60), " de forno")) if m)
        if kilos:
            per_kilo = Decimal(gas["price"]) / Decimal(gas["kg"])
            math = f"{spent}, uns {_plain((kilos * 1000).quantize(Decimal(1)))} g por porção x {brl(per_kilo)} o quilo"
            extras.add(GAS, "Gás, estimativa", kilos * per_kilo, math)
    if energy:
        watts = [(m, WATTS[k]) for k, m in use["appliances"].items()]
        watts += [(use["oven_minutes"], ELECTRIC_OVEN_W)] if fuel == "eletrico" and use["oven_minutes"] else []
        kwh = sum((Decimal(m) / 60 * w / 1000 for m, w in watts), Decimal(0)) * share
        if kwh:
            per_kwh = Decimal(energy["price"]) / Decimal(energy["kwh"])
            math = f"uns {_plain(kwh.quantize(Decimal('0.001')))} kWh por porção x {brl(per_kwh)}"
            extras.add(ENERGY, "Luz, estimativa", kwh * per_kwh, math)
    return extras


def profit_note(extras: Extras, usual: str) -> str:
    """Which costs the second profit already pays, and which ones still come out of it. Her work always does."""
    if not extras.counted:
        return usual
    paid = _and([_NAME[k] for k in extras.counted])
    left = [_NAME[k] for k in KINDS if k not in extras.counted]
    return f"O lucro depois dos gastos da cozinha já desconta {paid}. Ainda não paga {_and([*left, LABOUR], ' nem ')}."


def known(costs: dict) -> list[str]:
    """What she already told, in one line each, so that it is not asked again in another conversation."""
    rows = [
        f"{p['name']} {brl(Decimal(p['price']))} com {p['units']}" + (" (ainda vai comprar)" if p["she_buys"] else "")
        for p in costs.get(PACKAGING, {}).values()
    ]
    if gas := costs.get(GAS):
        rows.append(f"botijão de {_plain(Decimal(gas['kg']))} kg {brl(Decimal(gas['price']))}")
    if energy := costs.get(ENERGY):
        rows.append(f"luz {brl(Decimal(energy['price']) / Decimal(energy['kwh']))} por kWh")
    if oven := costs.get("oven"):
        rows.append(f"forno {'a gás' if oven['fuel'] == 'gas' else 'elétrico'}")
    return rows


# ------------------------------------------------------------------------ helpers


def _speaks_of(heard: proof.Heard, words: str) -> bool:
    """Her message names it, or it answers a question that does."""
    return any(re.search(rf"\b(?:{words})\b", norm(text)) for text in (heard.message, heard.asked))


def _refuse(refusal: proof.Refusal | None) -> None:
    if refusal:
        raise SaborError(refusal.problem, refusal.fix)


def _within(value: Decimal, limits: tuple[Decimal, Decimal], shown: str, what: str) -> None:
    if not limits[0] <= value <= limits[1]:
        raise SaborError(f"{shown} está fora do comum", f"confira com ela {what}")


def _clock(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    return f"{hours}h{rest:02d}" if hours and rest else f"{hours}h" if hours else f"{rest} min"


def _plain(value: Decimal) -> str:
    return format(value.normalize(), "f").replace(".", ",")


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _and(names: list[str], last: str = " e ") -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])}{last}{names[-1]}"
