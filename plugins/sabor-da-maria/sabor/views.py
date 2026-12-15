"""How results are shown: Portuguese labels and finished amounts, so the model copies them instead of calculating."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import TYPE_CHECKING

from .catalog import BASICS, OPERATIONAL
from .ledger import BUDGET, Ledger, Line, Plan, Problem
from .pantry import PantryItem
from .pricing import Breakdown, breakdown, min_price, portion_cost
from .text import brl, percent, qty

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
}
PROFIT_NOTE = "Esse lucro ainda não paga gás, embalagem nem o seu trabalho."
_UNIT_PRICE = {"g": ("kg", 1000), "ml": ("L", 1000), "un": ("un", 1)}
CONTEXT_LIMIT = 2500


def budget(books: Books) -> dict:
    return {"limite": brl(BUDGET), "comprometido": brl(books.ledger.spent), "livre": brl(books.free)}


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
    return {
        "item": o["name"],
        "embalagem": qty(Decimal(o["pack"]), o["unit"]),
        "preco": brl(Decimal(o["price"])),
        "origem": origin,
    }


def purchase_blocker(problem: Problem, offers: dict) -> dict:
    questions = {
        "unit": f"Quanto de {problem.name} vai na receita, em gramas ou ml?",
        "pack_size": f"Quanto vem na embalagem de {problem.name}?",
        "price_missing": f"Quanto custa {problem.name} no mercado onde você compra, e em que tamanho?",
        "price_estimated": f"{problem.name} custa mais ou menos isso aí perto?",
    }
    return {"tipo": problem.kind, "detalhe": f"{problem.name}: {BLOCKER[problem.kind]}", "pergunta": questions[problem.kind]}


def line(item: Line) -> dict:
    need = item.need
    view: dict = {"item": need.name}
    if need.quantity is None:
        view["quantidade"] = "a gosto (fica fora do custo)" if need.to_taste else "medida pendente"
        if item.packs:
            view["comprar"] = f"{item.packs} embalagem(ns): {brl(item.purchase_total)}"
        return view
    view["precisa"] = qty(need.quantity, need.unit) + (" (medida aproximada)" if need.estimated else "")
    if item.from_stock:
        view["da_despensa"] = qty(item.from_stock, need.unit)
    if item.to_buy:
        view["falta"] = qty(item.to_buy, need.unit)
    if item.packs:
        view["comprar"] = f"{item.packs} embalagem(ns): {brl(item.purchase_total)}"
    view["custo_no_prato"] = brl(item.cost)
    return view


def check(key: str, dish: dict, plan: Plan, books: Books, blockers: list[dict], servings: int) -> dict:
    accepted = key in books.plans
    free = books.free + (plan.purchase_total if accepted else 0)
    result = {
        "ok": True,
        "prato": key,
        "nome": dish["name"],
        "situacao": STATUS[dish["status"]],
        "fonte": dish["source"].get("url") or "receita dela",
        "rende": f"{servings} porções" + (f" em {dish['batches']} levas" if dish["batches"] > 1 else ""),
        "ingredientes": [line(item) for item in plan.lines],
        "custo_ingredientes": brl(plan.cost),
        "custo_por_porcao": brl(portion_cost(plan.cost, servings)) if plan.cost else "falta resolver ingredientes",
        "compras_deste_prato": brl(plan.purchase_total),
        "orcamento_livre_antes": brl(free),
        "orcamento_livre_depois": brl(free - plan.purchase_total),
        "requisitos": _requirements(dish, books.state["kitchen"]),
        "supondo_que_ela_tem": BASICS,
        "pode_aceitar": not blockers,
        "pendencias": blockers,
    }
    if not accepted:
        result["aviso"] = "Prato ainda não aceito: não apresente isto como lista de compras."
    return result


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
    totals: dict[str, dict] = defaultdict(lambda: {"embalagens": 0, "total": Decimal(0), "pratos": []})
    for key, plan in books.plans.items():
        for item in plan.lines:
            if item.packs:
                entry = totals[item.need.name]
                entry["embalagens"] += item.packs
                entry["total"] += item.purchase_total
                entry["pratos"].append(books.state["dishes"][key]["name"])
    return [
        {"item": n, "embalagens": e["embalagens"], "total": brl(e["total"]), "para": ", ".join(e["pratos"])}
        for n, e in totals.items()
    ]


def breakdown_view(b: Breakdown) -> dict:
    return {"preco": brl(b.price), "taxa_do_app_10": brl(b.fee), "voce_recebe": brl(b.net), "lucro_por_porcao": brl(b.profit)}


def price_options(dish: dict, cost: Decimal, options: list[Breakdown], servings: int) -> dict:
    names = ["Preço de entrada", "Equilibrado", "Margem maior"] if len(options) == 3 else ["Mais em conta", "Margem maior"]
    lowest = min_price(cost)
    return {
        "ok": True,
        "prato": dish["name"],
        "custo_por_porcao": brl(cost),
        "preco_minimo": {"valor": brl(lowest), "conta": f"{brl(cost)} ÷ 0,90 = {brl(lowest)} (abaixo disso, ela perde dinheiro)"},
        "opcoes": [
            {
                "nome": name,
                **breakdown_view(b),
                "ingredientes_no_preco": percent(cost / b.price),
                "conta": f"{brl(cost)} ÷ {percent(b.target)} = {brl(b.raw)}, arredondado para {brl(b.price)}",
                "lucro_da_leva": f"{brl(b.profit * servings)} em {servings} porções",
            }
            for name, b in zip(names, options, strict=True)
        ],
        "como_explicar": [
            "Custo por porção: quanto ela gasta de ingredientes em um prato.",
            "O app fica com 10% do preço; ela recebe os outros 90%.",
            "Lucro: o que ela recebe menos o custo dos ingredientes.",
        ],
        "aviso": PROFIT_NOTE,
    }


def summary(books: Books, costs: dict[str, Decimal], questions: dict[str, list[str]], alerts: list[str]) -> dict:
    dishes = books.state["dishes"]
    accepted = []
    for key in books.plans:
        dish, cost = dishes[key], costs[key]
        entry = {"prato": dish["name"], "custo_por_porcao": brl(cost), "preco_minimo": brl(min_price(cost))}
        if dish.get("price"):
            entry["preco_escolhido"] = breakdown_view(breakdown(Decimal(dish["price"]["value"]), cost))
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
            f"- {c['item']}: {c['embalagens']} embalagem(ns), {c['total']}" for c in data["lista_de_compras"]
        ]
    b = data["orcamento"]
    lines += ["", f"Orçamento: {b['comprometido']} de {b['limite']} (livre {b['livre']})"]
    lines += [f"Atenção: {a}" for a in data["alertas"]]
    return "\n".join(lines)


def context(books: Books, questions: dict[str, list[str]], alerts: list[str]) -> str:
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
    learned += [f"{d['name']}: {d['feedback']['note']}" for d in dishes.values() if d.get("feedback", {}).get("note")]
    rows = [
        f"Orçamento de compras: {b['limite']}; comprometido {b['comprometido']}; livre {b['livre']}",
        f"Aceitos: {', '.join(accepted) or 'nenhum'}",
        f"Em conversa: {' | '.join(talking) or 'nenhum'}",
        f"Cozinha: {'; '.join(kitchen(books.state)) or 'nada confirmado ainda'}",
    ]
    rows += [f"Recusados: {', '.join(rejected)}"] if rejected else []
    rows += [f"Aprendizados: {'; '.join(learned)}"] if learned else []
    rows += [f"Alertas: {' '.join(alerts)}"] if alerts else []
    body = "\n".join(rows)[: CONTEXT_LIMIT - 60]
    return f"<estado_sabor_da_maria>\n{body}\n</estado_sabor_da_maria>"
