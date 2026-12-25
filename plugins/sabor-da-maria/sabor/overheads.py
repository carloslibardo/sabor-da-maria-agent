"""What the kitchen spends beyond the ingredients: packaging, gas and electricity.

This is a second calculation. The ingredient cost, the minimum price and the profit of the challenge never change because of it.
Packaging is exact: what she pays for the pack, divided by the units. Gas and electricity are estimates: the price is hers, and the use
comes from the average figures below, at full power, so the estimate errs towards spending more.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, Decimal

from . import catalog, confirm, proof
from .checks import SaborError, positive, whole
from .store import now
from .text import CENT, brl, norm

PACKAGING, GAS, ENERGY = "embalagem", "gas", "energia"
FUELS = ("gas", "eletrico")
_OVEN = {"gas": "forno: a gás", "eletrico": "forno: elétrico"}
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
    ENERGY: "Na conta de luz, qual foi o valor e quantos kWh deu (o consumo do mês, um número que vem escrito na conta)?",
}


@dataclass
class Extras:
    """The kitchen costs of one portion that are known, and what is still missing to know the others."""

    servings: int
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


# ---------------------------------------------------------------- what changes, one line each


# How she gets the packaging. Only the first two take money of the budget.
TO_BUY, BOUGHT, HAD = "to_buy", "bought", "had"
STATUS = (TO_BUY, BOUGHT, HAD)
COUNT = "compras_contadas"  # how many purchases were ever saved, so that an id is never used again
PAID = "embalagem_paga"  # what she paid with the money of the shopping: one row for each purchase, at the price of that day
_MONEY = "com o dinheiro das compras"
# "dois centos", "meio milheiro", "mil e duzentas"
_LOTS = re.compile(r"(?:(\w+) )?\b(mil|milheiros?|centos?|centenas?)\b(?: e ((?:\w+ e )*\w+))?")
_FEMININE = re.compile(r"\b(\w+ent)as\b")
# What only the questions of this module say. The agent may open a summary of its own with the same words.
_OF_COSTS = re.compile(r"\bja tem destino\b|\bbotijao de [\d ]+kg por r\b|\bluz conta de r\b|\bpor kwh\b")


def her_numbers(text: str) -> set[Decimal]:
    """Every number she said, with dozens, hundreds, thousands and cents. It only stops a number that nobody said."""
    found: set[Decimal] = set()
    for line in text.splitlines():
        words = _FEMININE.sub(r"\1os", norm(line))
        values = proof.prices(line) | proof.prices(words)
        found |= values | set(proof.dozens(line)) | set(_lots(words))
        if "centavo" in words:
            found |= {v / 100 for v in values if v < 100}
    return found


def _lots(words: str) -> Iterator[Decimal]:
    for many, lot, more in _LOTS.findall(words):
        times = Decimal("0.5") if many in ("meio", "meia") else Decimal(proof.number_word(many) or 1)
        whole_lots = times * (1000 if lot.startswith("mil") else 100)
        yield whole_lots
        yield from (whole_lots + n for n in proof.numbers(more))


def is_ours(question: str) -> bool:
    """The agent had just asked her to confirm these costs."""
    asked = norm(question)
    ours = _OF_COSTS.search(asked) or any(asked.endswith(norm(confirm.question([line]))) for line in _OVEN.values())
    return bool(ours) and confirm.is_question(question)


def answered(heard: proof.Heard) -> bool:
    """She said yes to a question about these costs, so that yes is no answer to anything else. What she said beside it may be."""
    return is_ours(heard.asked) and (confirm.only_yes(heard.message) or confirm.only_yes(heard.quote))


def save(costs: dict, raw: dict, hers: set[Decimal], portions: int) -> list[str]:
    """Put one price in ``costs`` and return what she has to confirm, one line for each effect."""
    kind = raw["kind"]
    if kind not in KINDS:
        raise SaborError(f"não conheço o gasto “{kind}”", f"use {', '.join(KINDS)}")
    price, many = positive(raw["price"], f"preço de {_NAME[kind]}"), whole(raw.get("packs") or 1, "pacotes")
    paid = price / many if raw.get("total") else price
    before = costs[PACKAGING].get(norm(raw.get("name") or _NAME[kind]), {}) if kind == PACKAGING else costs.get(kind) or {}
    if kind == PACKAGING and before and price not in hers and paid.quantize(CENT) == Decimal(before["price"]).quantize(CENT):
        paid = Decimal(before["price"])  # one pack of "3 por 50" is shown to her as 16.67, and its price is a little less
    told = price in hers if raw.get("total") else any(paid * n in hers for n in (2, 3, many))
    _hers(paid, hers | ({paid} if told else set()), before, brl(price), "o preço")
    if kind == PACKAGING:
        return _save_pack(costs, raw, paid, many, hers, portions)
    if kind == GAS:
        kilos = positive(raw.get("quantity") or CYLINDER_KG, "quilos do botijão")
        _hers(kilos, hers | {CYLINDER_KG}, before, f"{_plain(kilos)} kg", "o tamanho do botijão")
        _within(paid / kilos, _GAS_PER_KG, f"{brl(paid)} por {_plain(kilos)} kg de gás", "o preço do botijão e o tamanho dele")
        costs[GAS] = {"price": str(paid), "kg": str(kilos)}
        return [f"gás: botijão de {_plain(kilos)} kg por {brl(paid)}"]
    used = positive(raw.get("quantity") or 1, "kWh")
    _hers(used, hers | {Decimal(1)}, before, f"{_plain(used)} kWh", "quantos kWh deu na conta")
    _within(paid / used, _PER_KWH, f"{brl(paid / used)} por kWh", "o valor da conta e quantos kWh ela traz")
    costs[ENERGY] = {"price": str(paid), "kwh": str(used)}
    return [f"luz: conta de {brl(paid)} com {_plain(used)} kWh" if used != 1 else f"luz: {_rate(paid)} por kWh"]


def _save_pack(costs: dict, raw: dict, paid: Decimal, many: int, hers: set[Decimal], portions: int) -> list[str]:
    """``bought`` adds a purchase, ``to_buy`` sets the plan, ``had`` clears it. Without a status the money stays as it was."""
    name, status = str(raw.get("name") or _NAME[PACKAGING]).strip(), raw.get("status")
    if status not in (None, *STATUS):
        raise SaborError(f"status “{status}” não serve", f"use {', '.join(STATUS)}")
    key, units = norm(name), whole(raw.get("quantity") or 1, "unidades no pacote")
    before = costs[PACKAGING].get(key, {})
    if not before and not status:
        raise SaborError(
            f"não sei de onde vem {name}", "pergunte se ela já tem, se já comprou com o dinheiro das compras ou se vai comprar"
        )
    told = {Decimal(1)} | ({Decimal(units)} if units * many in hers else set())  # "2 pacotes, 100 marmitas ao todo"
    _hers(Decimal(units), hers | told, before, f"{units} em um pacote", "quantas vêm no pacote")
    waiting = bool(before) and _to_buy(costs, key, portions) > 0
    plan = many if status == TO_BUY else 0 if status == HAD or before.get("units") != units else before["plan"]
    if status == BOUGHT:
        off = min(plan, many)
        plan -= off
        costs[COUNT] = costs.get(COUNT, 0) + 1
        row = {"id": f"c{costs[COUNT]}", "pack": key, "name": name, "units": units, "packs": many, "price": str(paid)}
        costs[PAID].append(row | {"off_plan": off, "at": now()})
    if status == HAD:  # she gave up what was left to buy, so no correction brings it back
        for row in costs[PAID]:
            row["off_plan"] = 0 if row["pack"] == key else row["off_plan"]
    enough = status == HAD or before.get("enough", False)
    costs[PACKAGING][key] = {"name": name, "price": str(paid), "units": units, "plan": plan, "enough": enough}
    if raw.get("total") and many > 1:
        line = f"{name}: {many} pacotes com {units} por {brl(many * paid)}"
    else:
        line = f"{name}: pacote com {units} por {brl(paid)}" if units > 1 else f"{name}: {brl(paid)} cada"
    if status == BOUGHT:
        line += f". Você comprou {many} {_MONEY}: {brl(many * paid)}"
    elif status == HAD:
        line += ". Você já tem, e não sai do dinheiro das compras"
    elif not status and not waiting and not _to_buy(costs, key, portions):
        line += ". Só muda o preço da porção, e não o dinheiro das compras"
    return [line]


def still_to_buy(old: dict, costs: dict, portions: int) -> list[str]:
    """One line for each packaging whose packs to buy changed, from the first state to the last one of the call."""
    lines, before, after = [], old.get(PACKAGING, {}), costs[PACKAGING]
    for key in {**before, **after}:
        was = _to_buy(old, key, portions) if key in before else 0
        left = _to_buy(costs, key, portions) if key in after else 0
        same_size = was and left and before[key]["units"] == after[key]["units"]
        if was and not same_size:
            lines.append(f"sai da lista de compras: {_of_pack(was, before[key])}")
        if left and not (same_size and was == left and before[key]["price"] == after[key]["price"]):
            more = f", e antes {'era' if was == 1 else 'eram'} {was}" if same_size and was != left else ""
            lines.append(f"falta comprar {_MONEY}: {_of_pack(left, after[key])}{more}")
    return lines


def undo(costs: dict, purchase: str) -> str:
    """A purchase that did not happen, or that was told wrong, leaves the budget. The packs it took off the plan go back to it."""
    row = next((r for r in costs[PAID] if r["id"] == purchase), None)
    if not row:
        raise SaborError(f"não achei a compra “{purchase}”", f"compras guardadas: {'; '.join(purchases(costs)) or 'nenhuma'}")
    costs[PAID].remove(row)
    pack = costs[PACKAGING].get(row["pack"])
    if pack and pack["units"] == row["units"]:
        pack["plan"] += row["off_plan"]
    return f"apago a compra de {_bought(row)}, porque ela não aconteceu"


def drop_pack(costs: dict, name: str) -> str:
    """The packaging leaves the portion, and its plan with it. What she paid for it stays spent."""
    saved, key = costs[PACKAGING], norm(name)
    if key not in saved:
        names = ", ".join(p["name"] for p in saved.values()) or "nenhuma"
        raise SaborError(f"não guardei a embalagem “{name}”", f"guardadas: {names}")
    return f"{saved.pop(key)['name']}: você não usa mais, e não entra na conta de cada porção"


def set_oven(costs: dict, fuel: str) -> str:
    if fuel not in FUELS:
        raise SaborError(f"forno “{fuel}” não serve", f"use {' ou '.join(FUELS)}")
    costs["oven"] = {"fuel": fuel}
    return _OVEN[fuel]


def together(costs: dict) -> list[str]:
    """Two packagings in use go in each portion. She reads it, so that a box counted twice is seen."""
    names = [p["name"] for p in in_use(costs)]
    return [f"em cada porção entram juntas: {_and(names)}"] if len(names) > 1 else []


def _hers(value: Decimal, said: set[Decimal], before: dict, shown: str, what: str) -> None:
    """A number that nobody said is never suggested to her. What was already saved had her yes."""
    known_before = {Decimal(str(before[k])) for k in ("price", "units", "kg", "kwh") if k in before}
    if value not in said | known_before:
        raise SaborError(
            f"ela não disse {shown}", f"pergunte {what}. De vários pacotes, envie o preço de um e o número deles em packs"
        )


# --------------------------------------------------------------------- the time of the recipe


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
    return list(costs.get(PACKAGING, {}).values())


def _to_buy(costs: dict, key: str, portions: int) -> int:
    """Packs she still has to pay for: those she plans, or those the menu asks for beyond the ones she paid, of any size.

    When she said that she has enough at home, only her plan counts.
    """
    pack = costs[PACKAGING][key]
    paid = sum(r["packs"] * r["units"] for r in costs.get(PAID, []) if r["pack"] == key)
    if pack["enough"] or not (paid or pack["plan"]):
        return pack["plan"]
    return max(pack["plan"], -(-max(0, portions - paid) // pack["units"]))


def hold(costs: dict, before: int, after: int) -> bool:
    """The menu shrank. Packs that were on the list may be bought already, so they stay there until she says something about them."""
    held = False
    for key, pack in costs.get(PACKAGING, {}).items():
        was = _to_buy(costs, key, before)
        if was > _to_buy(costs, key, after):
            pack["plan"], held = was, True
    return held


def to_pay(costs: dict, portions: int) -> Decimal:
    """Packaging bought with the same money as the ingredients, already paid or not. 3 packs for 100.00 are 100.00, and not 99.99."""
    rows = [(r["packs"], r["price"]) for r in costs.get(PAID, [])]
    rows += [(_to_buy(costs, k, portions), p["price"]) for k, p in costs.get(PACKAGING, {}).items()]
    return sum(((many * Decimal(price)).quantize(CENT) for many, price in rows), Decimal(0))


def shopping(costs: dict, portions: int) -> list[dict]:
    return [
        {"item": p["name"], "embalagens": n, "total": brl(n * Decimal(p["price"])), "para": "todos os pratos"}
        for k, p in costs.get(PACKAGING, {}).items()
        if (n := _to_buy(costs, k, portions))
    ]


def purchases(costs: dict) -> list[str]:
    """Each purchase inside the budget, with the id that ``undo`` takes."""
    return [f"{r['id']}: {_bought(r)}" for r in costs.get(PAID, [])]


def _bought(row: dict) -> str:
    return _packs(row["packs"], row["name"], row["units"], row["price"])


def _of_pack(many: int, pack: dict) -> str:
    return _packs(many, pack["name"], pack["units"], pack["price"])


def _packs(many: int, name: str, units: int, price: str) -> str:
    what = f"{many} x {name}" + (f" com {units}" if units > 1 else "")
    return f"{what} a {brl(Decimal(price))}, total {brl(many * Decimal(price))}"


def of_portion(costs: dict, dish: dict, servings: int) -> Extras:
    """Only what she told is counted. The rest is listed as missing, never guessed."""
    extras, use = Extras(servings), dish.get("cooking")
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
            math = f"uns {_plain(kwh.quantize(Decimal('0.001')))} kWh por porção x {_rate(per_kwh)}"
            extras.add(ENERGY, "Luz, estimativa", kwh * per_kwh, math)
    return extras


def profit_note(extras: Extras, usual: str) -> str:
    """Which costs the second profit already pays, and which ones still come out of it. Her work always does."""
    if not extras.counted:
        return usual
    paid = _and([_NAME[k] for k in extras.counted])
    left = [_NAME[k] for k in KINDS if k not in extras.counted]
    return f"O lucro depois dos gastos da cozinha já desconta {paid}. Ainda não paga {_and([*left, LABOUR], ' nem ')}."


def known(costs: dict, portions: int) -> list[str]:
    """What she already told, in one line each, so that it is not asked again in another conversation."""
    rows = [
        f"{p['name']} {brl(Decimal(p['price']))} com {p['units']}"
        + (f" (falta comprar {left})" if (left := _to_buy(costs, key, portions)) else "")
        for key, p in costs.get(PACKAGING, {}).items()
    ]
    rows += [f"compra já paga {row}" for row in purchases(costs)]
    if gas := costs.get(GAS):
        rows.append(f"botijão de {_plain(Decimal(gas['kg']))} kg {brl(Decimal(gas['price']))}")
    if energy := costs.get(ENERGY):
        rows.append(f"luz {_rate(Decimal(energy['price']) / Decimal(energy['kwh']))} por kWh")
    if oven := costs.get("oven"):
        rows.append(_OVEN[oven["fuel"]])
    return rows


# ------------------------------------------------------------------------ helpers


def _within(value: Decimal, limits: tuple[Decimal, Decimal], shown: str, what: str) -> None:
    if not limits[0] <= value <= limits[1]:
        raise SaborError(f"{shown} está fora do comum", f"confira com ela {what}")


def _clock(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    return f"{hours}h{rest:02d}" if hours and rest else f"{hours}h" if hours else f"{rest} min"


def _rate(value: Decimal) -> str:
    """The price of one kWh has three decimals on many bills."""
    value = value.quantize(Decimal("0.001"))
    return brl(value) if value == value.quantize(CENT) else f"R$ {_plain(value)}"


def _plain(value: Decimal) -> str:
    return format(value.normalize(), "f").replace(".", ",")


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _and(names: list[str], last: str = " e ") -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])}{last}{names[-1]}"
