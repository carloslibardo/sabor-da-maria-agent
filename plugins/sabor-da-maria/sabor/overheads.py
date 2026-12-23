"""What the kitchen spends beyond the ingredients: packaging, gas and electricity.

This is a second calculation. The ingredient cost, the minimum price and the profit of the challenge never change because of it.
Packaging is exact: what she pays for the pack, divided by the units. Gas and electricity are estimates: the price is hers, and the use
comes from the average figures below, at full power, so the estimate errs towards spending more.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_CEILING, Decimal

from . import catalog, proof, said_costs
from .checks import SaborError, positive, whole
from .said_costs import ENERGY, FUELS, GAS, PACKAGING
from .text import CENT, brl, norm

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

# Outside these limits the number is almost certainly something else, such as the bill in place of the price of one kWh.
_GAS_PER_KG = (Decimal(4), Decimal(25))
_PER_KWH = (Decimal("0.30"), Decimal("2.50"))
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
    """One price she told, checked against her words about that cost alone. Returns the kind and what to save."""
    kind = raw["kind"]
    if kind not in KINDS:
        raise SaborError(f"não conheço o gasto “{kind}”", f"use {', '.join(KINDS)}")
    own, nothing = said_costs.about(heard, kind)
    if nothing == "other":
        raise SaborError(f"essas palavras não falam de {_NAME[kind]}", "copie a frase em que ela falou desse preço")
    if nothing:
        raise SaborError(f"ela não contou quanto paga de {_NAME[kind]}", "pergunta, suposição e preço de outra pessoa não valem")
    paid = positive(raw["price"], f"preço de {_NAME[kind]}")
    if refusal := proof.said_price(own, paid):
        fix = (
            "peça para ela conferir. Sem o valor, deixe este gasto de fora e diga isso"
            if "certeza" in refusal.problem
            else refusal.fix
        )
        raise SaborError(refusal.problem, fix)
    if kind == PACKAGING:
        units = whole(raw.get("quantity"), "unidades no pacote")
        if not (units == 1 and said_costs.each(own.message)):
            _refuse(proof.said_number(own, units))
        if said_costs.swapped(own.message, paid, units):
            raise SaborError(
                f"{brl(paid)} e {units} parecem trocados", "price é o que ela paga no pacote, quantity é quantas vêm"
            )
        name = str(raw.get("name") or "").strip() or said_costs.packaging_name(own.message) or "embalagem"
        return kind, {"name": name, "price": str(paid), "units": units}
    if kind == GAS:
        kilos = _kilos(own, raw.get("quantity"))
        _within(paid / kilos, _GAS_PER_KG, f"{brl(paid)} por {_plain(kilos)} kg de gás", "o preço do botijão e o tamanho dele")
        return kind, {"price": str(paid), "kg": str(kilos)}
    used = positive(raw["quantity"], "kWh") if raw.get("quantity") else Decimal(1)
    if used != 1:
        _refuse(proof.said_quantity(own, used, "kWh"))
    _within(paid / used, _PER_KWH, f"{brl(paid / used)} por kWh", "o valor da conta e quantos kWh ela traz")
    return kind, {"price": str(paid), "kwh": str(used)}


def _kilos(own: proof.Heard, sent: object) -> Decimal:
    """The usual cylinder has 13 kg. That is only the answer while she names no other size."""
    named = said_costs.cylinder(own.message)
    if not sent:
        if len(named) > 1:
            raise SaborError("ela falou de mais de um tamanho de botijão", "pergunte qual ela usa e envie em quantity")
        return next(iter(named), CYLINDER_KG)
    kilos = positive(sent, "quilos do botijão")
    if named and kilos not in named:
        raise SaborError(f"ela disse botijão de {_plain(min(named))} kg", "envie em quantity o tamanho que ela falou")
    if kilos != CYLINDER_KG:
        _refuse(proof.said_quantity(own, kilos, "kg"))
    return kilos


def oven_fuel(heard: proof.Heard, fuel: str) -> str:
    if fuel not in FUELS:
        raise SaborError(f"forno “{fuel}” não serve", f"use {' ou '.join(FUELS)}")
    found, nothing = said_costs.oven_fuels(heard)
    if nothing:
        raise SaborError("ela disse que não tem forno", "confira a cozinha dela com kitchen_confirm antes desta conta")
    if len(found) > 1:
        raise SaborError("ela falou de um forno a gás e de um elétrico", "pergunte em qual deles ela faz este prato")
    if fuel not in found:
        if found:
            raise SaborError(f"ela disse que o forno é {next(iter(found))}", f"use {next(iter(found))}")
        raise SaborError(f"ela não disse que o forno é {fuel}", "pergunte: o seu forno é a gás ou elétrico?")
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


def in_use(costs: dict) -> list[dict]:
    return [p for p in costs.get(PACKAGING, {}).values() if not p.get("dropped")]


def keep_pack(saved: dict, pack: dict, she_buys: bool | None, had_it: bool, portions: int) -> str:
    """Save a pack. Once it takes money of the budget, only her words that she did not buy it give the money back.

    Returns the name it replaces. Two names of the same thing would count twice in every portion.
    """
    key = norm(pack["name"])
    if key not in saved or saved[key].get("dropped"):
        same = [k for k, p in saved.items() if not p.get("dropped") and said_costs.main_word(k) == said_costs.main_word(key)]
        old = same[0] if same else ""
    else:
        old = key
    before = saved.pop(old, {}) if old else {}
    planned, paid = bool(before.get("she_buys")), before.get("paid", 0)
    if she_buys is None:
        she_buys = planned
    elif not she_buys and had_it:
        paid = 0
    elif not she_buys and planned:
        paid = _bought(before, portions)
    if key in saved:  # the money of the one she dropped stays spent
        saved[f"{key} ({len(saved)})"] = saved.pop(key)
    saved[key] = pack | {"she_buys": she_buys, "paid": paid}
    return before.get("name", "") if old != key else ""


def drop_pack(heard: proof.Heard, saved: dict, name: str) -> None:
    key = next((k for k, p in saved.items() if not p.get("dropped") and norm(name) == k), "")
    if not key:
        names = ", ".join(p["name"] for p in saved.values() if not p.get("dropped")) or "nenhuma"
        raise SaborError(f"não guardei a embalagem “{name}”", f"guardadas: {names}")
    if not said_costs.stopped(heard, name):
        raise SaborError(f"ela não disse que deixou de usar {name}", "pergunte se é para tirar da conta")
    if saved[key].get("paid"):
        saved[key] = saved[key] | {"dropped": True, "she_buys": False}
    else:
        del saved[key]


def packs(pack: dict, portions: int) -> int:
    """Packs for what is on the menu. The first one is reserved as soon as she says she will buy it."""
    return max(1, -(-portions // pack["units"]))


def _bought(pack: dict, portions: int) -> int:
    """Packs that come out of the budget: those she paid for, and those the menu still asks for."""
    paid = pack.get("paid", 0)
    if pack.get("dropped") or not (paid or pack["she_buys"]):
        return paid
    return max(packs(pack, portions), paid + bool(pack["she_buys"]))


def to_pay(costs: dict, portions: int) -> Decimal:
    """Packaging bought with the same money as the ingredients, already paid or not."""
    return sum((_bought(p, portions) * Decimal(p["price"]) for p in costs.get(PACKAGING, {}).values()), Decimal(0))


def shopping(costs: dict, portions: int) -> list[dict]:
    return [
        {"item": p["name"], "embalagens": n, "total": brl(n * Decimal(p["price"])), "para": "todos os pratos"}
        for p in in_use(costs)
        if (n := _bought(p, portions) - p.get("paid", 0))
    ]


def of_portion(costs: dict, dish: dict, servings: int) -> Extras:
    """Only what she told is counted. The rest is listed as missing, never guessed."""
    extras, use = Extras(), dish.get("cooking")
    for pack in in_use(costs):
        extras.add(
            PACKAGING,
            _capital(pack["name"]),
            Decimal(pack["price"]) / pack["units"],
            f"{brl(Decimal(pack['price']))} ÷ {pack['units']}",
        )
    if not in_use(costs):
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
        f"{p['name']} {brl(Decimal(p['price']))} com {p['units']}"
        + (" (ainda vai comprar)" if p["she_buys"] else " (já comprada com o dinheiro das compras)" if p.get("paid") else "")
        for p in in_use(costs)
    ]
    if gas := costs.get(GAS):
        rows.append(f"botijão de {_plain(Decimal(gas['kg']))} kg {brl(Decimal(gas['price']))}")
    if energy := costs.get(ENERGY):
        rows.append(f"luz {brl(Decimal(energy['price']) / Decimal(energy['kwh']))} por kWh")
    if oven := costs.get("oven"):
        rows.append(f"forno {'a gás' if oven['fuel'] == 'gas' else 'elétrico'}")
    return rows


# ------------------------------------------------------------------------ helpers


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
