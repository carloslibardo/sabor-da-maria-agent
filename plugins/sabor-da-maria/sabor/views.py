"""How results are shown: Portuguese labels and finished amounts, so the model copies them instead of calculating."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from . import feedback, overheads, purchases
from .catalog import BASICS, OPERATIONAL
from .ledger import BUDGET, Ledger, Line, Plan, Problem
from .pantry import PantryItem, is_seasoning
from .pricing import Breakdown, breakdown, min_price, portion_cost
from .text import CENT, brl, percent, qty

if TYPE_CHECKING:
    from .consultant import Books

STATUS = {"candidate": "em conversa", "accepted": "aceito", "rejected": "recusado"}
BLOCKER = {
    "falta_perguntar": "ainda não perguntei",
    "ela_nao_tem": "ela não tem",
    "nao_cabe": "não cabe na cozinha dela",
    "unit": "medida que não sei converter",
    "pack_size": "embalagem sem tamanho",
    "price_missing": "sem preço",
    "price_estimated": "preço estimado, falta ela confirmar",
    "passa_do_orcamento": "passa do orçamento",
    "fora_da_receita": "diferente da receita",
    "rendimento": "rendimento sem confirmação",
    "tem_parecido": "ela tem um parecido em casa",
    "compra_em_duvida": "falta saber se ela já comprou",
}
KITCHEN = ("falta_perguntar", "ela_nao_tem", "nao_cabe")
PROFIT_NOTE = "Esse lucro ainda não paga gás, embalagem nem o seu trabalho."
_UNIT_PRICE = {"g": ("kg", 1000), "ml": ("L", 1000), "un": ("un", 1)}
CONTEXT_LIMIT = 2500


def budget(books: Books) -> dict:
    view = {"limite": brl(BUDGET), "comprometido": brl(books.ledger.spent), "livre": brl(books.free)}
    paid = overheads.purchases(books.state["kitchen_costs"])
    bought = purchases.shown(books.state.get(purchases.PAID, []))
    return view | ({"ja_comprado": bought} if bought else {}) | ({"embalagem_ja_paga": paid} if paid else {})


def pantry_item(item: PantryItem, ledger: Ledger) -> dict:
    unit, factor = _UNIT_PRICE[item.unit]
    view = {
        "item": item.name,
        "sobra": qty(ledger.available(item.key), item.unit),
        "custo": f"{brl(item.unit_cost * factor)} por {unit}",
    }
    if item.pack_unknown:
        view["atencao"] = "tamanho da embalagem desconhecido; pergunte antes de usar"
    return view


def counted(stock: Decimal, item: PantryItem, ledger: Ledger) -> dict:
    """What she counted, and how much of it is promised to accepted dishes that she has not cooked yet."""
    reserved = max(stock - ledger.available(item.key), Decimal(0))
    return {"estoque_informado": qty(stock, item.unit), "reservado_para_pratos_aceitos": qty(reserved, item.unit)}


def registered(ingredient: dict) -> dict:
    view = {"ingrediente": ingredient["name"]}
    if ingredient["substitution"]:
        view["usando_da_despensa"] = ingredient["substitution"]
    if ingredient["similar"]:
        view["parecidos_na_despensa"] = ingredient["similar"]
    if ingredient["note"]:
        view["conferir"] = ingredient["note"]
    return view


def offer(o: dict) -> dict:
    origin = {"maria": "ela informou", "web": f"página {o.get('url', '')}", "estimate": "estimativa, confirme com ela"}[
        o["source"]
    ]
    pack, price = qty(Decimal(o["pack"]), o["unit"]), brl(Decimal(o["price"]))
    if not o.get("by_weight"):
        return {"item": o["name"], "embalagem": pack, "preco": price, "origem": origin}
    per = {"1 kg": "o quilo", "1 L": "o litro"}.get(pack, f"cada {pack}")
    sizes = list(dict.fromkeys(qty(Decimal(o[k]), o["unit"]) for k in ("smallest", "largest") if o.get(k)))
    joined = " ou ".join(sizes) if o.get("separate") or len(sizes) < 2 else f"de {sizes[0]} a {sizes[1]}"
    told = {"tamanhos": joined} if sizes else {}
    return {"item": o["name"], "preco": f"{price} {per}", **told, "origem": origin}


def kitchen_is_open(blockers: list[dict]) -> bool:
    return any(b["tipo"] in KITCHEN for b in blockers)


def pending(blockers: list[dict]) -> list[dict]:
    """While a question about the kitchen is open, what to buy waits: she must not get a list for a dish she may not cook."""
    if kitchen_is_open(blockers):
        return [b for b in blockers if b["tipo"] not in ("price_missing", "price_estimated")]
    return blockers


IF_NOT = "se_ela_nao_tiver"


# The rules do not know that she has already said no to a seasoning, so the agent is told what comes next.
_AFTER_A_NO = " (se ela já disse que não tem, não repita: pergunte o preço e o tamanho)"


def open_question(blocker: dict) -> str:
    return blocker["pergunta"] + (_AFTER_A_NO if IF_NOT in blocker else "")


def ask_now(blockers: list[dict]) -> list[str]:
    """The questions of the next message, at most two: what she lacks, then what can sink the dish, then stove and time, then the rest.

    What can sink the dish takes one question about the stove or the time along: they are hers whatever the dish, and she may leave early.
    Two tools never go together, because "tenho só um" would answer for both.
    With the kitchen settled, what is open in the recipe comes first, then the prices, all in one question, and the seasonings in another.
    """
    open_ones = {b["detalhe"]: b["pergunta"] for b in blockers if b["tipo"] == "falta_perguntar"}
    if cannot := [b["pergunta"] for b in blockers if b["tipo"] in ("ela_nao_tem", "nao_cabe")]:  # no use asking the rest first
        return cannot[:1]
    usual = {key: item.label for key, item in OPERATIONAL.items()}
    if hard := [question for label, question in open_ones.items() if label not in usual.values()]:
        stove = [open_ones[usual[key]] for key in ("bocas", "tempo_por_sessao") if usual[key] in open_ones]
        return hard[:1] + stove[:1]
    left = {
        key: open_ones[usual[key]]
        for key in ("bocas", "tempo_por_sessao", "gas", "energia", "espaco_geladeira")
        if usual[key] in open_ones
    }
    if left.get("gas") == OPERATIONAL["gas"].question and "energia" in left:  # one question, and she answers both
        left["gas"] = "O gás e a luz dão conta de cozinhar mais do que hoje?"
        del left["energia"]
    return list(left.values())[:2] or _ask_about_shopping(blockers)


def _ask_about_shopping(blockers: list[dict]) -> list[str]:
    if others := [b["pergunta"] for b in blockers if b["tipo"] != "price_missing"]:
        return list(dict.fromkeys(others))[:2]
    missing = [b for b in blockers if b["tipo"] == "price_missing"]
    missing = list({b["item"]: b for b in missing}.values())  # a recipe may list the same item twice
    seasonings, rest = ([b for b in missing if (IF_NOT in b) is spice] for spice in (True, False))
    asked = [b["pergunta"] for b in rest]
    if len(rest) > 1:
        asked = [f"Quanto custam {_names(rest)} no mercado onde você compra, e em que tamanho vêm?"]
    return asked + ([f"Você tem {_names(seasonings)} em casa?{_AFTER_A_NO}"] if seasonings else [])


def _names(blockers: list[dict]) -> str:
    *first, last = (b["item"] for b in blockers)
    return f"{', '.join(first)} e {last}" if first else last


def recipe_blockers(dish: dict) -> list[dict]:
    found = [
        {
            "tipo": "fora_da_receita",
            "detalhe": f"{i['name']}: {i['note']}",
            "pergunta": f"Quanto de {i['name']} vai na sua receita?"
            if dish["source"]["type"] == "maria"
            else f"Posso mudar {i['name']} na receita? (se o erro foi do registro, registre de novo como está na página)",
        }
        for i in dish["ingredients"]
        if i["blocks"]
    ]
    if dish["yield_problem"]:
        question = (
            "Quantas porções rende a sua receita?" if dish["source"]["type"] == "maria" else "Quantas porções isso rende aí?"
        )
        found.append({"tipo": "rendimento", "detalhe": dish["yield_problem"], "pergunta": question})
    return found


def kind_blocker(name: str, has: list[tuple[str, Decimal, str]]) -> dict:
    hers = " e ".join(f"{qty(stock, unit)} de {item}" for item, stock, unit in has)
    return {
        "tipo": "tem_parecido",
        "detalhe": f"a receita pede {name}, e ela tem {' e '.join(item for item, _, _ in has)}",
        "pergunta": f"A receita pede {name}. Você tem {hers} em casa. Dá para usar o que você tem, ou prefere comprar?",
    }


def purchase_blocker(problem: Problem) -> dict:
    missing = f"Quanto custa {problem.name} no mercado onde você compra, e em que tamanho?"
    seasoning = problem.kind == "price_missing" and is_seasoning(problem.name)
    if seasoning:
        missing = f"Você tem {problem.name} em casa?"
    questions = {
        "unit": f"Quanto de {problem.name} vai na receita, em gramas ou ml?",
        "pack_size": f"Quanto vem na embalagem de {problem.name}?",
        "price_missing": missing,
        "price_estimated": f"{problem.name} custa mais ou menos isso aí perto?",
    }
    return {
        "tipo": problem.kind,
        "item": problem.name,
        "detalhe": f"{problem.name}: {BLOCKER[problem.kind]}",
        "pergunta": questions[problem.kind],
        **({IF_NOT: "pergunte o preço e o tamanho na próxima mensagem, e não nesta"} if seasoning else {}),
    }


def packages(packs: int, quantity: Decimal, unit: str, weighed: bool, sized: bool) -> str:
    """What to look for in the shop. A package weighed by the shop never has the exact quantity."""
    if not weighed:
        return f"{packs} embalagem(ns)"
    if not sized:
        return f"cerca de {qty(quantity, unit)}"
    return f"1 pacote de cerca de {qty(quantity, unit)}" if packs == 1 else f"{packs} pacotes, cerca de {qty(quantity, unit)}"


def _bought(item: Line) -> str:
    offer = item.offer
    return packages(item.packs, item.bought, offer.unit, offer.by_weight, bool(offer.largest))


def purchases_of(key: str, plans: list[tuple[dict, Plan, bool]]) -> dict[str, str]:
    """What each dish buys of one item, with the total already worked out."""
    return {
        dish["name"]: f"{_bought(item)}: {brl(item.purchase_total)}"
        for dish, plan, _ in plans
        if (item := _by_item(plan).get(key))
    }


def _by_item(plan: Plan) -> dict[str, Line]:
    """One line for each thing to buy. A recipe may list the same one twice, for the sauce and for the top."""
    found: dict[str, Line] = {}
    for item in plan.lines:
        if not item.packs:
            continue
        if same := found.get(item.need.key):
            item = replace(
                same,
                packs=same.packs + item.packs,
                bought=same.bought + item.bought,
                purchase_total=same.purchase_total + item.purchase_total,
            )
        found[item.need.key] = item
    return found


def purchases_and_budget(plan: Plan, books: Books, packaging: Decimal) -> str:
    share = f", com {brl(packaging)} de embalagem," if packaging else ""
    return f"as compras somam {brl(plan.purchase_total + packaging)}{share} e sobram {brl(books.free)}"


def over_budget(name: str, plan: Plan, books: Books, packaging: Decimal) -> str:
    weights = [(item.purchase_total, item.need.name) for item in _by_item(plan).values()]
    weights += [(packaging, "a embalagem")] if packaging else []
    total, heaviest = max(weights, key=lambda weight: weight[0])
    return f"{name}: {purchases_and_budget(plan, books, packaging)}. O que mais pesa é {heaviest}, {brl(total)}"


def line(item: Line) -> dict:
    need = item.need
    view: dict = {"item": need.name}
    if need.quantity is None:
        outside = "ela tem em casa (fica fora do custo)" if need.at_home else "a gosto (fica fora do custo)"
        view["quantidade"] = outside if need.to_taste else "medida pendente"
        if item.packs:
            view["comprar"] = f"{_bought(item)}: {brl(item.purchase_total)}"
        return view
    view["precisa"] = qty(need.quantity, need.unit) + (" (medida aproximada)" if need.estimated else "")
    if item.from_stock:
        view["da_despensa"] = qty(item.from_stock, need.unit)
    if item.to_buy:
        view["falta"] = qty(item.to_buy, need.unit)
    if item.packs:
        view["comprar"] = f"{_bought(item)}: {brl(item.purchase_total)}"
    view["custo_no_prato"] = brl(item.cost)
    return view


def check(key: str, dish: dict, plan: Plan, books: Books, blockers: list[dict], servings: int, packaging: Decimal) -> dict:
    accepted = key in books.plans
    lines, missing = [line(item) for item in plan.lines], len({p.name for p in plan.problems})
    hidden = not accepted and any(b["tipo"] in KITCHEN for b in blockers)
    if hidden:
        lines = [{k: v for k, v in item.items() if k not in ("falta", "comprar")} for item in lines]
    incomplete = f"incompleto: falta resolver {missing} ingrediente{'s' if missing > 1 else ''}" if missing else ""
    known_so_far = f". O que já tem preço soma {brl(plan.cost)}" if missing and plan.cost else ""
    free = books.free + (plan.purchase_total if accepted else 0)
    result = {
        "ok": True,
        "prato": key,
        "nome": dish["name"],
        "situacao": STATUS[dish["status"]],
        "fonte": dish["source"].get("url") or "receita dela",
        "rende": f"{servings} porções" + (f" em {dish['batches']} levas" if dish["batches"] > 1 else ""),
        "ingredientes": lines,
        "custo_ingredientes": incomplete + known_so_far or brl(plan.cost),
        "custo_por_porcao": incomplete or brl(portion_cost(plan.cost, servings)),
        "a_comprar": _to_buy(plan) + (" A lista aparece depois que a cozinha estiver confirmada." if hidden else ""),
        "compras_deste_prato": brl(plan.purchase_total),
        **({"embalagem_a_comprar": brl(packaging)} if packaging else {}),
        "orcamento_livre_antes": brl(free),
        "orcamento_livre_depois": brl(free - plan.purchase_total - packaging),
        "requisitos": _requirements(dish, books.state["kitchen"]),
        "supondo_que_ela_tem": BASICS,
        "pode_aceitar": not blockers,
        "pendencias": pending(blockers),
        "pergunte_agora": ask_now(blockers),
    }
    if not accepted:
        result["aviso"] = "Prato ainda não aceito: não apresente isto como lista de compras."
    return result


def _to_buy(plan: Plan) -> str:
    items = [item for item in plan.lines if item.to_buy or item.packs]
    unpriced = sum(not item.packs for item in items)
    if not items:
        return "nada."
    parts = [f"{len(items)} {'item' if len(items) == 1 else 'itens'}"]
    parts += [brl(plan.purchase_total)] if plan.purchase_total else []
    parts += [f"{unpriced} ainda sem preço"] if unpriced else []
    return ", ".join(parts) + "."


def _requirements(dish: dict, kitchen: dict) -> list[dict]:
    items = [(k, r["label"]) for k, r in dish["requirements"].items()] + [(k, r.label) for k, r in OPERATIONAL.items()]
    shown = []
    for key, label in items:
        fact = kitchen.get(key)
        if key in dish["workarounds"]:
            state = f"contornado: {dish['workarounds'][key]['note']}"
        elif not fact:
            state = "falta perguntar"
        elif fact["status"] == "no":
            state = "não tem"
        else:
            state = "ok" + (f" ({fact['value']})" if fact.get("value") else "")
        shown.append({"o_que": label, "situacao": state})
    return shown


def kitchen(state: dict) -> list[str]:
    return [
        f"{f['label']}: {'sim' if f['status'] == 'yes' else 'não'}" + (f" ({f['value']})" if f.get("value") else "")
        for f in state["kitchen"].values()
    ]


def shopping(books: Books) -> list[dict]:
    totals: dict[str, dict] = defaultdict(lambda: {"embalagens": 0, "total": Decimal(0), "pratos": [], "peso": Decimal(0)})
    for key, plan in books.plans.items():
        for item in plan.lines:
            if item.packs:
                entry = totals[item.need.name]
                entry["embalagens"] += item.packs
                entry["total"] += item.purchase_total
                entry["peso"] += item.bought
                entry["oferta"] = item.offer
                entry["pratos"].append(books.state["dishes"][key]["name"])
    shown = []
    for name, e in totals.items():
        offer = e["oferta"]
        amount = packages(e["embalagens"], e["peso"], offer.unit, offer.by_weight, bool(offer.largest))
        weighed = {"quantidade": amount} if offer.by_weight else {}
        shown.append(
            {"item": name, "embalagens": e["embalagens"], **weighed, "total": brl(e["total"]), "para": ", ".join(e["pratos"])}
        )
    return shown + overheads.shopping(books.state["kitchen_costs"], books.portions)


def breakdown_view(b: Breakdown) -> dict:
    return {"preco": brl(b.price), "taxa_do_app_10": brl(b.fee), "voce_recebe": brl(b.net), "lucro_por_porcao": brl(b.profit)}


def after_kitchen(b: Breakdown, extras: overheads.Extras) -> dict:
    """The second profit, of a portion and of the batch. The first one, of the challenge, stays beside it."""
    if not extras.counted:
        return {}
    left = b.profit - extras.total
    return {
        "lucro_depois_dos_gastos_da_cozinha": brl(left),
        "lucro_da_leva_depois_dos_gastos": f"{brl(left * extras.servings)} em {extras.servings} porções",
    }


def kitchen_account(cost: Decimal, extras: overheads.Extras) -> dict:
    """Packaging, gas and electricity of one portion, and the price that also pays for them."""
    if not extras.counted:
        return {}
    return {
        "gastos_da_cozinha": {
            "por_porcao": brl(extras.total),
            "contas": extras.lines,
            "preco_que_paga_tudo_isso": brl(min_price(cost + extras.total)),
            **({"falta_saber": extras.missing} if extras.missing else {}),
        }
    }


def dish_after_kitchen(dish: dict, cost: Decimal | None, extras: overheads.Extras) -> dict:
    view = {"prato": dish["name"], "contas": extras.lines, "falta_saber": extras.missing}
    if cost is not None:
        view |= kitchen_account(cost, extras)
        if dish.get("price"):
            chosen = breakdown(Decimal(dish["price"]["value"]), cost)
            view["preco_escolhido"] = breakdown_view(chosen) | after_kitchen(chosen, extras)
    return view | {"aviso": overheads.profit_note(extras, PROFIT_NOTE)}


def _always_said(dish: dict, lowest: Decimal, extras: overheads.Extras) -> dict:
    """What every message with prices must carry, and a reminder when she is only looking."""
    said = {"diga_sempre": [f"Abaixo de {brl(lowest)} você paga para trabalhar.", overheads.profit_note(extras, PROFIT_NOTE)]}
    if dish["status"] == "candidate":
        said["prato_em_conversa"] = (
            "ela ainda não aceitou o prato: mostre os preços e pergunte se ela quer colocar no cardápio por um deles. "
            "Se ela aceitar outro prato antes, chame de novo: o custo pode mudar"
        )
    return said


def cost_math(plan: Plan, servings: int) -> list[str]:
    """Where the cost comes from, written out: the three heaviest items, the rest together, and the division by portions."""
    paid = sorted((item for item in plan.lines if item.cost and item.need.quantity), key=lambda item: item.cost, reverse=True)
    shown, rest = paid[:3], paid[3:]
    lines = [f"{item.need.name}: {_times_price(item)} = {brl(item.cost)}" for item in shown]
    if rest:
        name = rest[0].need.name if len(rest) == 1 else f"os outros {len(rest)} ingredientes"
        # What is left of the total, so that the lines she reads add up to the cent.
        total, *parts = (cost.quantize(CENT, ROUND_HALF_UP) for cost in (plan.cost, *(item.cost for item in shown)))
        lines.append(f"{name}: {brl(total - sum(parts))}")
    lines = [line[0].upper() + line[1:] for line in lines]
    return [*lines, f"Total: {brl(plan.cost)} ÷ {servings} porções = {brl(portion_cost(plan.cost, servings))} por porção"]


def cost_line(plan: Plan, servings: int) -> str:
    """The same cost in one breath, for the first message about the price. The full account is ``cost_math``."""
    paid = sorted((item for item in plan.lines if item.cost and item.need.quantity), key=lambda item: item.cost, reverse=True)
    heaviest = " e ".join(f"{item.need.name[0].lower()}{item.need.name[1:]} ({brl(item.cost)})" for item in paid[:2])
    portions = "1 porção" if servings == 1 else f"{servings} porções"
    line = f"Os ingredientes custam {brl(plan.cost)} e dão {portions}: {brl(portion_cost(plan.cost, servings))} cada."
    return f"{line} O que mais pesa: {heaviest}." if heaviest else line


def _times_price(item: Line) -> str:
    quantity, unit = item.need.quantity, item.need.unit
    size, per = {"g": (1000, "o quilo"), "ml": (1000, "o litro"), "kg": (1, "o quilo"), "L": (1, "o litro")}.get(
        unit, (1, "cada")
    )
    return f"{qty(quantity, unit)} x {brl(item.cost / quantity * size)} {per}"


def price_options(
    dish: dict, plan: Plan, cost: Decimal, options: list[Breakdown], servings: int, extras: overheads.Extras
) -> dict:
    names = ["Preço de entrada", "Equilibrado", "Margem maior"] if len(options) == 3 else ["Mais em conta", "Margem maior"]
    lowest = min_price(cost)
    return {
        "ok": True,
        "prato": dish["name"],
        "custo_por_porcao": brl(cost),
        "custo_em_uma_frase": cost_line(plan, servings),
        "de_onde_vem_o_custo": cost_math(plan, servings),
        "preco_minimo": {
            "valor": brl(lowest),
            "conta": _minimum_math(lowest, cost),
        },
        "opcoes": [
            {
                "nome": name,
                **breakdown_view(b),
                **after_kitchen(b, extras),
                "ingredientes_no_preco": percent(cost / b.price),
                "conta": f"{brl(cost)} ÷ {percent(b.target)} = {brl(b.raw)}, arredondado para {brl(b.price)}",
                "lucro_da_leva": f"{brl(b.profit * servings)} em {servings} porções",
            }
            for name, b in zip(names, options, strict=True)
        ],
        "como_explicar": [
            "Custo por porção: quanto ela gasta de ingredientes em um prato.",
            "O app fica com 10% do preço: de cada R$ 10,00, ela recebe R$ 9,00.",
            "Lucro: o que ela recebe menos o custo dos ingredientes.",
        ],
        "aviso": overheads.profit_note(extras, PROFIT_NOTE),
        **_always_said(dish, lowest, extras),
        **kitchen_account(cost, extras),
    }


def price_simulation(
    dish: dict,
    plan: Plan,
    cost: Decimal,
    options: list[Breakdown],
    others: list[Breakdown],
    servings: int,
    extras: overheads.Extras,
) -> dict:
    """The prices she asked about, and ``others`` to set beside them. Together they are three at most, so one call is enough."""
    lowest = min_price(cost)
    return {
        "ok": True,
        "prato": dish["name"],
        "simulacao": "nada foi salvo; use price_choose quando ela escolher",
        "custo_por_porcao": brl(cost),
        "custo_em_uma_frase": cost_line(plan, servings),
        "de_onde_vem_o_custo": cost_math(plan, servings),
        "preco_minimo": brl(lowest),
        "conta_do_preco_minimo": _minimum_math(lowest, cost),
        "opcoes": [
            {
                "nome": f"Cobrando {brl(b.price)}" + (" (abaixo do mínimo)" if b.price < lowest else ""),
                **breakdown_view(b),
                **after_kitchen(b, extras),
                "ingredientes_no_preco": percent(cost / b.price),
                "lucro_da_leva": f"{brl(b.profit * servings)} em {servings} porções",
            }
            for b in options
        ],
        "para_comparar": [breakdown_view(b) | after_kitchen(b, extras) for b in others],
        "quantos_mostrar": "no máximo três preços na mensagem. Se ela ainda não viu opções, mostre os de para_comparar junto com o dela",
        "aviso": overheads.profit_note(extras, PROFIT_NOTE),
        **_always_said(dish, lowest, extras),
        **kitchen_account(cost, extras),
    }


def _minimum_math(lowest: Decimal, cost: Decimal) -> str:
    return f"De {brl(lowest)} você recebe {brl(breakdown(lowest, cost).net)}, que só paga os ingredientes."


def summary(
    books: Books,
    costs: dict[str, Decimal],
    extras: dict[str, overheads.Extras],
    questions: dict[str, list[str]],
    alerts: list[str],
) -> dict:
    dishes = books.state["dishes"]
    accepted = []
    for key in books.plans:
        dish, cost = dishes[key], costs[key]
        entry = {"prato": dish["name"], "custo_por_porcao": brl(cost), "preco_minimo": brl(min_price(cost))}
        if dish.get("price"):
            chosen = breakdown(Decimal(dish["price"]["value"]), cost)
            entry["preco_escolhido"] = breakdown_view(chosen) | after_kitchen(chosen, extras[key])
        accepted.append(entry)
    return {
        "ok": True,
        "aceitos": accepted,
        "em_conversa": {dishes[k]["name"]: q for k, q in questions.items()},
        "recusados": [
            {"prato": d["name"], "motivo": d.get("decision", {}).get("reason", "")}
            for d in dishes.values()
            if d["status"] == "rejected"
        ],
        "lista_de_compras": shopping(books),
        "orcamento": budget(books),
        "alertas": alerts,
    }


def summary_text(data: dict) -> str:
    lines = ["Cardápio da Dona Maria", ""]
    for d in data["aceitos"]:
        price = d.get("preco_escolhido", {}).get("preco", "preço ainda não escolhido")
        lines.append(f"- {d['prato']}: custo {d['custo_por_porcao']} por porção, mínimo {d['preco_minimo']}, preço {price}")
    lines += [f"- {name} (em conversa): falta {len(q)} resposta(s)" for name, q in data["em_conversa"].items()]
    lines += [f"- {d['prato']} (recusado){': ' + d['motivo'] if d['motivo'] else ''}" for d in data["recusados"]]
    if data["lista_de_compras"]:
        lines += ["", "Compras:"] + [
            f"- {c['item']}: {c.get('quantidade') or str(c['embalagens']) + ' embalagem(ns)'}, {c['total']}"
            for c in data["lista_de_compras"]
        ]
    b = data["orcamento"]
    lines += ["", f"Orçamento: {b['comprometido']} de {b['limite']} (livre {b['livre']})"]
    lines += [f"Atenção: {a}" for a in data["alertas"]]
    return "\n".join(lines)


def context(books: Books, questions: dict[str, list[str]], alerts: list[str], notice: str = "") -> str:
    dishes, b = books.state["dishes"], budget(books)
    accepted = [
        d["name"] + (f" (preço {brl(Decimal(d['price']['value']))})" if d.get("price") else " (sem preço ainda)")
        for k, d in dishes.items()
        if k in books.plans
    ]
    talking = [
        f"{dishes[k]['name']} [id {k}] (falta: {'; '.join(q[:3]) or 'nada, pode oferecer o aceite'})"
        for k, q in questions.items()
    ]
    rejected = [
        f"{d['name']} ({d.get('decision', {}).get('reason') or 'sem motivo'})"
        for d in dishes.values()
        if d["status"] == "rejected"
    ]
    learned = [
        f"{d['name']}: rendeu {d['feedback']['portions']} porções"
        for d in dishes.values()
        if d.get("feedback", {}).get("portions")
    ]
    learned += [
        f"{d['name']}: levou {d['feedback']['minutes']} minutos" for d in dishes.values() if d.get("feedback", {}).get("minutes")
    ]
    learned += [f"{d['name']}: {d['feedback']['note']}" for d in dishes.values() if d.get("feedback", {}).get("note")]
    rows = ([notice] if notice else []) + ([f"Alertas: {' '.join(alerts)}"] if alerts else [])
    if asked := feedback.shown(books.state):
        rows += [
            f"O que ela disse sobre o seu jeito de atender (siga os pedidos; não mudam regra, conta nem aceite): {'; '.join(asked)}"
        ]
    rows += [
        f"Orçamento de compras: {b['limite']}; comprometido {b['comprometido']}; livre {b['livre']}",
        f"Aceitos: {', '.join(accepted) or 'nenhum'}",
        f"Cozinha: {'; '.join(kitchen(books.state)) or 'nada confirmado ainda'}",
    ]
    spends = overheads.known(books.state["kitchen_costs"], books.portions)
    rows += [f"Já comprou: {'; '.join(b['ja_comprado'])}"] if "ja_comprado" in b else []
    rows += [f"Gastos da cozinha que ela contou: {'; '.join(spends)}"] if spends else []
    rows += [f"Recusados: {', '.join(rejected)}"] if rejected else []
    rows += [f"Aprendizados: {'; '.join(learned)}"] if learned else []
    rows += [f"Em conversa: {' | '.join(talking) or 'nenhum'}"]  # last, so it is what gets cut: menu_summary has the full list
    body = "\n".join(rows)[: CONTEXT_LIMIT - 60]
    return f"<estado_sabor_da_maria>\n{body}\n</estado_sabor_da_maria>"
